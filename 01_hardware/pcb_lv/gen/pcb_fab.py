# -*- coding: utf-8 -*-
"""
PCB 出图工具：自动布线 + Gerber/钻孔 + 渲染 + DRC/连通性自检 + BOM

设计数据见 board.py。使用方法：
    python pcb_fab.py            # 布线 + 自检 + 生成全部文件
"""
import os
import math
import heapq
import csv
import sys

import board as B

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
GERBER_DIR = os.path.join(OUT, 'gerber')
RENDER_DIR = os.path.join(OUT, 'render')
DOC_DIR = os.path.join(OUT, 'doc')

GRID = B.GRID
BW, BH = B.BOARD['w'], B.BOARD['h']
NX = int(round(BW / GRID)) + 1
NY = int(round(BH / GRID)) + 1
NCEL = NX * NY

def cell(x, y):
    return int(round(x / GRID)), int(round(y / GRID))

def xy(i, j):
    return i * GRID, j * GRID

def idx(i, j):
    return j * NX + i


# ------------------------------------------------------------------ 基础数据
PADS = B.all_pads()          # (ref, name, x, y, pad, net)
MANUAL = getattr(B, 'MANUAL_ROUTES', {})
POUR_NETS = set(getattr(B, 'POUR_NETS', {'GND'}))
NET_NAMES = [n for n in B.NETS if n not in POUR_NETS and n not in MANUAL]

def track_w(net):
    return B.NET_CLASS.get(net, {}).get('width', B.DEFAULT_TRACK_W)


# ---- V1.1 新规则：孔到孔 ≥0.30mm / 铜到板框（倒角多边形）≥0.30mm ----
HOLE_CLEAR = getattr(B, 'HOLE_CLEAR', 0.30)          # 孔边到孔边（嘉立创EDA otherClearance 默认 0.30）
EDGE_CU_CLEAR = getattr(B, 'EDGE_CU_CLEAR', 0.30)    # 铜到板框（safeSpacing 板框↔导线 默认 0.30）
HOLE_MARGIN = HOLE_CLEAR + 0.05                      # 布线器留 0.05 余量 → ≥0.35
_MAX_HALF = max([B.DEFAULT_TRACK_W / 2.0] + [c.get('width', 0) / 2.0 for c in B.NET_CLASS.values()])
# 走线中心/过孔中心 / 焊盘中心到板框的最小距离（保证铜边≥EDGE_CU_CLEAR）
EDGE_MARGIN = EDGE_CU_CLEAR + max(_MAX_HALF, B.VIA_PAD / 2.0) + 0.05


# ------------------------------------------------------------------ 自动布线
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]

class Router:
    def __init__(self, pads):
        self.pads = pads
        # blocked[layer][cell] = 1
        self.blocked = [bytearray(NCEL), bytearray(NCEL)]
        self.hard = [bytearray(NCEL), bytearray(NCEL)]   # 被走线/过孔永久占用
        self.tracks = []
        self.vias = []
        self._mark_static_obstacles()

    def _mark_circle(self, layer, x, y, r, val=1):
        i0, j0 = cell(x - r, y - r)
        i1, j1 = cell(x + r, y + r)
        for j in range(max(0, j0), min(NY, j1 + 1)):
            for i in range(max(0, i0), min(NX, i1 + 1)):
                cx, cy = xy(i, j)
                if (cx - x) ** 2 + (cy - y) ** 2 <= r * r:
                    self.blocked[layer][idx(i, j)] = val

    def _mark_seg(self, layer, p1, p2, w, val=1):
        x1, y1 = p1; x2, y2 = p2
        i0, j0 = cell(min(x1, x2) - w, min(y1, y2) - w)
        i1, j1 = cell(max(x1, x2) + w, max(y1, y2) + w)
        for j in range(max(0, j0), min(NY, j1 + 1)):
            for i in range(max(0, i0), min(NX, i1 + 1)):
                cx, cy = xy(i, j)
                if seg_dist((cx, cy), p1, p2) <= w:
                    self.blocked[layer][idx(i, j)] = val
                    if val:
                        self.hard[layer][idx(i, j)] = 1

    def _mark_static_obstacles(self):
        # 板框：按 100×80 四角 3mm 45° 倒角多边形（B.board_polygon）判定，
        # 中心距板框 < EDGE_MARGIN 的栅格禁布（保证走线/过孔铜边距板边 ≥0.30mm）
        for layer in (0, 1):
            for j in range(NY):
                for i in range(NX):
                    x, y = xy(i, j)
                    if B.outline_signed_dist(x, y) < EDGE_MARGIN:
                        self.blocked[layer][idx(i, j)] = 1
        # 焊盘：其它网络的焊盘在布线前动态屏蔽，这里先记下
        # 安装孔等永久障碍
        for (ref, name, x, y, p, net) in self.pads:
            if p.get('npth'):
                self._mark_circle(0, x, y, p['drill'] / 2 + 0.6)
                self._mark_circle(1, x, y, p['drill'] / 2 + 0.6)

    def pad_radius(self, p):
        if p['shape'] == 'c':
            return p['pw'] / 2
        return max(p['pw'], p['ph']) / 2

    def reserve_pads(self, net):
        """把本网络之外的焊盘标记为障碍（临时），返回保存的格子以便恢复"""
        saved = {}
        for (ref, name, x, y, p, pnet) in self.pads:
            if p.get('npth') or pnet == net:
                continue
            r = self.pad_radius(p) + B.PAD_CLEAR + 2 * B.GRID
            for layer in (0, 1):
                i0, j0 = cell(x - r, y - r)
                i1, j1 = cell(x + r, y + r)
                for j in range(max(0, j0), min(NY, j1 + 1)):
                    for i in range(max(0, i0), min(NX, i1 + 1)):
                        cx, cy = xy(i, j)
                        if (cx - x) ** 2 + (cy - y) ** 2 <= r * r:
                            k = (layer, idx(i, j))
                            if not self.blocked[layer][idx(i, j)]:
                                saved[k] = 1
                                self.blocked[layer][idx(i, j)] = 1
        return saved

    def unblock_own_pad(self, a):
        """把本网络焊盘中心附近解除屏蔽，保证引出线短且正交"""
        x, y, p = a
        r = p['r']
        saved = {}
        for layer in (0, 1):
            i0, j0 = cell(x - r, y - r)
            i1, j1 = cell(x + r, y + r)
            for j in range(max(0, j0), min(NY, j1 + 1)):
                for i in range(max(0, i0), min(NX, j1 + 1)):
                    cx, cy = xy(i, j)
                    if (cx - x) ** 2 + (cy - y) ** 2 <= r * r:
                        k = (layer, idx(i, j))
                        if self.hard[layer][idx(i, j)]:
                            continue
                        if self.blocked[layer][idx(i, j)]:
                            saved[k] = 1
                            self.blocked[layer][idx(i, j)] = 0
        return saved

    def restore(self, saved):
        for (layer, k) in saved:
            self.blocked[layer][k] = 0

    def restore_blocks(self, saved):
        for (layer, k) in saved:
            self.blocked[layer][k] = 1

    def free(self, i, j, layer):
        if i < 0 or j < 0 or i >= NX or j >= NY:
            return False
        return self.blocked[layer][idx(i, j)] == 0

    def hole_ok(self, x, y, drill=None):
        """V1.1：孔到孔（孔边到孔边）≥HOLE_MARGIN，对所有焊盘孔（含同网络）与已放过的过孔。
        嘉立创EDA DRC 的 otherClearance/holeClearance 默认 0.30mm；这里布线留 0.35mm。"""
        drill = B.VIA_DRILL if drill is None else drill
        for (ref, name, px, py, p, pnet) in self.pads:
            pd = p.get('drill', 0)
            if pd <= 0:
                continue
            if math.hypot(x - px, y - py) - drill / 2.0 - pd / 2.0 < HOLE_MARGIN:
                return False
        for v in self.vias:
            if math.hypot(x - v['x'], y - v['y']) - drill < HOLE_MARGIN:
                return False
        return True

    def can_via(self, i, j):
        """过孔铜环同时落在两层，需要两层 3x3 邻域都空闲；且满足孔到孔规则"""
        for layer in (0, 1):
            for dj in (-1, 0, 1):
                for di in (-1, 0, 1):
                    if not self.free(i + di, j + dj, layer):
                        return False
        x, y = xy(i, j)
        if not self.hole_ok(x, y):
            return False
        return True

    def astar(self, start, goal, w, layer_pref=0):
        """start/goal: (x,y)；返回 [(x,y,layer), ...] 或 None"""
        si, sj = cell(*start)
        gi, gj = cell(*goal)
        # 找最近的空闲起点/终点
        def nearest(i0, j0):
            if self.free(i0, j0, 0) or self.free(i0, j0, 1):
                return i0, j0
            for r in range(1, 8):
                for j in range(-r, r + 1):
                    for i in range(-r, r + 1):
                        if max(abs(i), abs(j)) != r:
                            continue
                        ii, jj = i0 + i, j0 + j
                        if self.free(ii, jj, 0) or self.free(ii, jj, 1):
                            return ii, jj
            return None
        s = nearest(si, sj)
        g = nearest(gi, gj)
        if s is None or g is None:
            return None
        start_node = (s[0], s[1], 0, 0)   # (i,j,layer,dir)
        best = None
        openh = [(0.0, start_node)]
        gcost = {start_node: 0.0}
        parent = {}
        goal_hit = None
        while openh:
            f, node = heapq.heappop(openh)
            i, j, layer, d = node
            if (i, j) == g:
                goal_hit = node
                break
            cur = gcost.get(node, 1e18)
            for nd, (di, dj) in enumerate(DIRS):
                ni, nj = i + di, j + dj
                if not self.free(ni, nj, layer):
                    continue
                turn = 0.0 if (d == nd or d == 4) else 1.5
                base = 1.0 if layer == 0 else 2.5
                ng = cur + base + turn
                nn = (ni, nj, layer, nd)
                if ng < gcost.get(nn, 1e18) - 1e-9:
                    gcost[nn] = ng
                    parent[nn] = node
                    h = (abs(ni - g[0]) + abs(nj - g[1])) * 1.0
                    heapq.heappush(openh, (ng + h, nn))
            # 换层
            other = 1 - layer
            if self.can_via(i, j):
                nn = (i, j, other, 4)
                ng = cur + 60.0
                if ng < gcost.get(nn, 1e18) - 1e-9:
                    gcost[nn] = ng
                    parent[nn] = node
                    h = (abs(i - g[0]) + abs(j - g[1])) * 1.0
                    heapq.heappush(openh, (ng + h, nn))
        if goal_hit is None:
            return None
        path = []
        n = goal_hit
        while n is not None:
            path.append(n)
            n = parent.get(n)
        path.reverse()
        return path

    def snapshot(self):
        return (bytearray(self.blocked[0]), bytearray(self.blocked[1]),
                bytearray(self.hard[0]), bytearray(self.hard[1]),
                len(self.tracks), len(self.vias))

    def add_manual(self, net, segs):
        """手动布线（大电流 2.5mm 走线等）：直接加入并占用栅格，后续网络绕开"""
        for s in segs:
            pts = s['pts']
            self.tracks.append(dict(net=net, layer=s['layer'], w=s['w'], pts=pts))
            for i in range(len(pts) - 1):
                self._mark_seg(s['layer'], pts[i], pts[i + 1],
                               s['w'] / 2 + B.CLEARANCE + B.GRID)

    def restore_snapshot(self, s):
        self.blocked[0][:] = s[0]
        self.blocked[1][:] = s[1]
        self.hard[0][:] = s[2]
        self.hard[1][:] = s[3]
        del self.tracks[s[4]:]
        del self.vias[s[5]:]

    def route_net(self, net, start_idx=0):
        pads = [(x, y, dict(p, r=self.pad_radius(p)))
                for (ref, name, x, y, p, pn) in self.pads if pn == net]
        if len(pads) < 2:
            return []
        saved = self.reserve_pads(net)
        w = track_w(net)
        remaining = pads[1:]
        cur = pads[start_idx]
        remaining = [p for i, p in enumerate(pads) if i != start_idx]
        order = [cur]
        while remaining:
            remaining.sort(key=lambda q: (q[0] - cur[0]) ** 2 + (q[1] - cur[1]) ** 2)
            cur = remaining.pop(0)
            order.append(cur)
        segs = []
        for k in range(len(order) - 1):
            a, b = order[k], order[k + 1]
            sa = self.unblock_own_pad(a)
            sb = self.unblock_own_pad(b)
            path = self.astar((a[0], a[1]), (b[0], b[1]), w)
            if path is None:
                path = self.astar((b[0], b[1]), (a[0], a[1]), w)
                if path is not None:
                    a, b = b, a
                    sa, sb = sb, sa
            if path is None:
                self.restore_blocks(sa)
                self.restore_blocks(sb)
                self.restore(saved)
                return None
            self.restore_blocks(sa)
            self.restore_blocks(sb)
            # 折线（焊盘中心 → 正交引出 → 栅格路径 → 换层 → 正交引入）
            cur_layer = path[0][2]
            pts = [(a[0], a[1])]
            pts += orth_connect((a[0], a[1]), xy(path[0][0], path[0][1]))[1:]
            for (i, j, l, d) in path[1:]:
                p = xy(i, j)
                if l != cur_layer:
                    segs.append(dict(net=net, layer=cur_layer, w=w, pts=chamfer(simplify(pts), w)))
                    self.vias.append(dict(x=p[0], y=p[1], net=net))
                    # 过孔按焊盘尺寸占用栅格，防止后续网络贴太近
                    for layer in (0, 1):
                        ii0, jj0 = cell(p[0] - 1.4, p[1] - 1.4)
                        ii1, jj1 = cell(p[0] + 1.4, p[1] + 1.4)
                        for jj in range(max(0, jj0), min(NY, jj1 + 1)):
                            for ii in range(max(0, ii0), min(NX, ii1 + 1)):
                                if (xy(ii, jj)[0] - p[0]) ** 2 + (xy(ii, jj)[1] - p[1]) ** 2 <= 1.4 ** 2:
                                    self.blocked[layer][idx(ii, jj)] = 1
                    pts = [p]
                    cur_layer = l
                else:
                    pts.append(p)
            pts += orth_connect(pts[-1], (b[0], b[1]))[1:]
            this_seg = dict(net=net, layer=cur_layer, w=w, pts=chamfer(simplify(pts), w))
            segs.append(this_seg)
            # 按实际走线几何做占用标记（半径 0.95mm，保证 0.65/0.85 间距）
            for s in segs[-2:]:
                for i2 in range(len(s['pts']) - 1):
                    self._mark_seg(s['layer'], s['pts'][i2], s['pts'][i2 + 1], 1.15)
        self.restore(saved)
        self.tracks.extend(segs)
        return segs


def simplify(pts):
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = out[-1], pts[i], pts[i + 1]
        if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
            continue
        out.append(b)
    out.append(pts[-1])
    return out


def chamfer(pts, w, setback=0.75):
    """把 90° 直角拐点改成 135° 斜角（45° 倒角），直角内角变钝角。
    焊盘引出的短 stub（边长 ≤ 2×setback）保持原样，避免几何畸变。"""
    if len(pts) < 3:
        return pts
    d = setback
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        # 正交拐点：a-b 与 b-c 方向垂直
        horiz = abs(a[1] - b[1]) < 1e-9 and abs(b[0] - c[0]) < 1e-9
        vert = abs(a[0] - b[0]) < 1e-9 and abs(b[1] - c[1]) < 1e-9
        lab = abs(a[0] - b[0]) + abs(a[1] - b[1])
        lbc = abs(b[0] - c[0]) + abs(b[1] - c[1])
        if (horiz or vert) and lab > 2 * d and lbc > 2 * d:
            t1 = d / lab
            p1 = (b[0] + (a[0] - b[0]) * t1, b[1] + (a[1] - b[1]) * t1)
            t2 = d / lbc
            p2 = (b[0] + (c[0] - b[0]) * t2, b[1] + (c[1] - b[1]) * t2)
            out.append((round(p1[0], 4), round(p1[1], 4)))
            out.append((round(p2[0], 4), round(p2[1], 4)))
            continue
        out.append(b)
    out.append(pts[-1])
    return out


def orth_connect(a, b):
    """焊盘中心到栅格点的正交引出"""
    if abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9:
        return [a, b]
    return [a, (b[0], a[1]), b]


def router_main():
    r = Router(PADS)
    # 先放手动布线（大电流走线），自动布线绕开
    for mnet, msegs in MANUAL.items():
        r.add_manual(mnet, msegs)
    # 先布短网络（每段短），再布长网络
    def net_span(net):
        ps = [(x, y) for (ref, name, x, y, p, pn) in PADS if pn == net]
        xs = [p[0] for p in ps]; ys = [p[1] for p in ps]
        return (len(ps), max(xs) - min(xs) + max(ys) - min(ys))
    order = sorted(NET_NAMES, key=net_span)
    n_pads = {n: len(B.NETS[n]) for n in NET_NAMES}
    failed = []
    for net in order:
        snap = r.snapshot()
        ok = False
        for si in range(n_pads[net]):
            if r.route_net(net, si) is not None:
                ok = True
                break
            r.restore_snapshot(snap)
        if not ok:
            failed.append(net)
    # 对失败网络多轮重试
    for _ in range(4):
        if not failed:
            break
        still = []
        for net in failed:
            snap = r.snapshot()
            ok = False
            for si in range(n_pads[net]):
                if r.route_net(net, si) is not None:
                    ok = True
                    break
                r.restore_snapshot(snap)
            if not ok:
                still.append(net)
        if len(still) == len(failed):
            failed = still
            break
        failed = still
    return r, failed


def seg_dist(p, a, b):
    ax, ay = a; bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


def seg_seg_dist(p1, p2, p3, p4):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    def onseg(a, b, c):
        return min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9 and \
               min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9
    o1, o2, o3, o4 = orient(p1, p2, p3), orient(p1, p2, p4), orient(p3, p4, p1), orient(p3, p4, p2)
    if ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0)):
        return 0.0
    d = min(seg_dist(p1, p3, p4), seg_dist(p2, p3, p4),
            seg_dist(p3, p1, p2), seg_dist(p4, p1, p2))
    return d


# ------------------------------------------------------------------ 校验
def verify(pads, tracks, vias=()):
    errors = []
    # 1) 连通性
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    for t in tracks:
        pts = t['pts']
        for k in range(len(pts) - 1):
            union((t['net'], 't', t['id'], k), (t['net'], 't', t['id'], k + 1))
    # 焊盘吸附到最近走线端点（同一焊盘/同一节点可连接多段走线）
    for (ref, name, x, y, p, net) in pads:
        if net is None or net in POUR_NETS:
            continue
        hits = []
        for t in tracks:
            if t['net'] != net:
                continue
            for k, pt in enumerate(t['pts']):
                if math.hypot(x - pt[0], y - pt[1]) <= 0.02:
                    hits.append((t['id'], k))
        if not hits:
            errors.append(f'[连通] {ref}.{name} ({net}) 未接到任何走线')
        else:
            for (tid, k) in hits:
                union((net, 'p', ref, name), (net, 't', tid, k))
    # 走线之间共点（含过孔换层）也要连起来
    for net in B.NETS:
        if net in POUR_NETS:
            continue
        pts = []
        for t in tracks:
            if t['net'] != net:
                continue
            for k, pt in enumerate(t['pts']):
                pts.append((t['id'], k, pt))
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                if math.hypot(pts[i][2][0] - pts[j][2][0], pts[i][2][1] - pts[j][2][1]) <= 0.02:
                    union((net, 't', pts[i][0], pts[i][1]), (net, 't', pts[j][0], pts[j][1]))
    for net, plist in B.NETS.items():
        if net in POUR_NETS:
            continue
        roots = set()
        for spec in plist:
            roots.add(find((net, 'p', spec.split('.')[0], spec.split('.')[1])))
        if len(roots) > 1:
            errors.append(f'[连通] 网络 {net} 分成 {len(roots)} 段')
    # 2) 间距
    for a in range(len(tracks)):
        for b in range(a + 1, len(tracks)):
            ta, tb = tracks[a], tracks[b]
            if ta['net'] == tb['net'] or ta['layer'] != tb['layer']:
                continue
            need = (ta['w'] + tb['w']) / 2 + B.CLEARANCE
            pa, pb = ta['pts'], tb['pts']
            mind = 1e9
            for i in range(len(pa) - 1):
                for j in range(len(pb) - 1):
                    mind = min(mind, seg_seg_dist(pa[i], pa[i + 1], pb[j], pb[j + 1]))
            if mind < need - 1e-6:
                errors.append(f'[间距] 走线 {ta["net"]} ↔ {tb["net"]} = {mind:.2f} < {need:.2f}')
    # 走线-焊盘
    for t in tracks:
        for (ref, name, x, y, p, net) in pads:
            if p.get('npth') or net == t['net']:
                continue
            r = (p['pw'] / 2 if p['shape'] == 'c' else max(p['pw'], p['ph']) / 2)
            need = r + t['w'] / 2 + B.CLEARANCE
            for i in range(len(t['pts']) - 1):
                d = seg_dist((x, y), t['pts'][i], t['pts'][i + 1])
                if d < need - 1e-6:
                    errors.append(f'[间距] 走线 {t["net"]} ↔ 焊盘 {ref}.{name}({net}) = {d:.2f} < {need:.2f}')
                    break
    # 过孔间距
    for v in vias:
        for t in tracks:
            if t['net'] == v['net']:
                continue
            need = B.VIA_PAD / 2 + t['w'] / 2 + B.CLEARANCE
            for i in range(len(t['pts']) - 1):
                dd = seg_dist((v['x'], v['y']), t['pts'][i], t['pts'][i + 1])
                if dd < need - 1e-6:
                    errors.append(f'[间距] 过孔 {v["net"]} ↔ 走线 {t["net"]} = {dd:.2f} < {need:.2f}')
                    break
        for (ref, name, x, y, p, net) in pads:
            if p.get('npth') or net == v['net']:
                continue
            r = (p['pw'] / 2 if p['shape'] == 'c' else max(p['pw'], p['ph']) / 2)
            need = r + B.VIA_PAD / 2 + B.CLEARANCE
            dd = math.hypot(v['x'] - x, v['y'] - y)
            if dd < need - 1e-6:
                errors.append(f'[间距] 过孔 {v["net"]} ↔ 焊盘 {ref}.{name}({net}) = {dd:.2f} < {need:.2f}')
    # 焊盘-焊盘
    for a in range(len(pads)):
        for b in range(a + 1, len(pads)):
            ra, na, xa, ya, pa_, neta = pads[a]
            rb, nb, xb, yb, pb_, netb = pads[b]
            if neta == netb or pa_.get('npth') or pb_.get('npth'):
                continue
            rr = (pa_['pw'] / 2 if pa_['shape'] == 'c' else max(pa_['pw'], pa_['ph']) / 2) + \
                 (pb_['pw'] / 2 if pb_['shape'] == 'c' else max(pb_['pw'], pb_['ph']) / 2)
            d = math.hypot(xa - xb, ya - yb)
            if d < rr + B.CLEARANCE - 1e-6:
                errors.append(f'[间距] 焊盘 {ra}.{na}({neta}) ↔ {rb}.{nb}({netb}) = {d:.2f} < {rr + B.CLEARANCE:.2f}')
    # 3) 孔到孔（V1.1）：焊盘孔 / 过孔 / NPTH 之间，孔边到孔边 ≥ B.HOLE_CLEAR (0.30mm)
    holes = []
    for (ref, name, x, y, p, net) in pads:
        if p.get('drill', 0) > 0:
            holes.append(('%s.%s' % (ref, name), p['drill'], x, y))
    for k, v in enumerate(vias):
        holes.append(('过孔%s(%.2f,%.2f)' % (v['net'], v['x'], v['y']), B.VIA_DRILL, v['x'], v['y']))
    for i in range(len(holes)):
        for j in range(i + 1, len(holes)):
            a, b = holes[i], holes[j]
            gap = math.hypot(a[2] - b[2], a[3] - b[3]) - a[1] / 2.0 - b[1] / 2.0
            if gap < B.HOLE_CLEAR - 1e-6:
                errors.append('[孔距] %s ↔ %s = %.3f < %.2f' % (a[0], b[0], gap, B.HOLE_CLEAR))
    # 4) 铜到板框（100×80 四角 3mm 45° 倒角多边形）≥ EDGE_CU_CLEAR (0.30mm)
    def _edge_err(label, dcu):
        if dcu < EDGE_CU_CLEAR - 1e-6:
            errors.append('[板边] %s 铜边距板框 %.3f < %.2f' % (label, dcu, EDGE_CU_CLEAR))

    for t in tracks:
        worst = min(B.outline_signed_dist(px, py) for (px, py) in t['pts'])
        _edge_err('走线 %s' % t['net'], worst - t['w'] / 2.0)
    for v in vias:
        _edge_err('过孔 %s(%.2f,%.2f)' % (v['net'], v['x'], v['y']),
                  B.outline_signed_dist(v['x'], v['y']) - B.VIA_PAD / 2.0)
    for (ref, name, x, y, p, net) in pads:
        r = 0.0 if p.get('npth') else (p['pw'] / 2.0 if p['shape'] == 'c' else max(p['pw'], p['ph']) / 2.0)
        _edge_err('焊盘 %s.%s%s' % (ref, name, '(NPTH)' if p.get('npth') else ''),
                  B.outline_signed_dist(x, y) - r)
    for pz in getattr(B, 'POURS', []):
        for poly in pz['polys']:
            worst = min(B.outline_signed_dist(px, py) for (px, py) in poly)
            _edge_err('铺铜 %s' % pz['net'], worst)
    return errors


# ------------------------------------------------------------------ Gerber
class Gerber:
    def __init__(self, name):
        self.name = name
        self.lines = ['G04 %s - 2026 CUP B frontend V1*' % name,
                      '%FSLAX46Y46*%', '%MOMM*%', 'G01*']
        self.ap = {}
        self.ap_id = 10
        self.body = []
        self.pol = 'D'

    def aperture(self, key, shape, *params):
        if key in self.ap:
            return self.ap[key]
        d = self.ap_id
        self.ap_id += 1
        if shape == 'C':
            self.lines.append('%%ADD%dC,%.4f*%%' % (d, params[0]))
        elif shape == 'O':
            self.lines.append('%%ADD%dO,%.4fX%.4f*%%' % (d, params[0], params[1]))
        elif shape == 'R':
            self.lines.append('%%ADD%dR,%.4fX%.4f*%%' % (d, params[0], params[1]))
        else:
            raise ValueError(shape)
        self.ap[key] = d
        return d

    def setpol(self, p):
        if p != self.pol:
            self.body.append('%%LP%s*%%' % p)
            self.pol = p

    def flash(self, key, x, y):
        self.body.append('D%02d*' % self.ap[key])
        self.body.append('X%dY%dD03*' % (xcoord(x), ycoord(y)))

    def draw(self, ap, pts):
        self.body.append('D%02d*' % self.ap[ap])
        self.body.append('X%dY%dD02*' % (xcoord(pts[0][0]), ycoord(pts[0][1])))
        for p in pts[1:]:
            self.body.append('X%dY%dD01*' % (xcoord(p[0]), ycoord(p[1])))

    def region(self, pts):
        self.body.append('G36*')
        self.body.append('X%dY%dD02*' % (xcoord(pts[0][0]), ycoord(pts[0][1])))
        for p in pts[1:]:
            self.body.append('X%dY%dD01*' % (xcoord(p[0]), ycoord(p[1])))
        self.body.append('X%dY%dD01*' % (xcoord(pts[0][0]), ycoord(pts[0][1])))
        self.body.append('G37*')

    def save(self, path):
        with open(path, 'w', encoding='ascii') as f:
            f.write('\n'.join(self.lines + self.body + ['M02*']) + '\n')


def xcoord(v):
    return int(round(v * 1e6))

ycoord = xcoord
ap_code = lambda d: d

def fmt_ap(d):
    return 'D%02d*' % d


def board_outline_pts(inset=0.0):
    w, h = BW - 2 * inset, BH - 2 * inset
    r = B.BOARD['corner_r']
    x0, y0 = inset, inset
    x1, y1 = inset + w, inset + h
    return [(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
            (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)]


def gen_gerbers(pads, tracks, vias):
    os.makedirs(GERBER_DIR, exist_ok=True)
    F = Gerber('F.Cu')
    Bc = Gerber('B.Cu')
    Fs = Gerber('F.SilkS')
    Bs = Gerber('B.SilkS')
    Fm = Gerber('F.Mask')
    Bm = Gerber('B.Mask')
    Ec = Gerber('Edge.Cuts')

    # 焊盘
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            continue
        if p['shape'] == 'c':
            key = ('C', round(p['pw'], 3))
            d = F.aperture(key, 'C', p['pw'])
            d2 = Bc.aperture(key + ('B',), 'C', p['pw'])
            F.flash(key, x, y)
            Bc.flash(key + ('B',), x, y)
            mk = ('C', round(p['pw'] + 0.1, 3))
            Fm.aperture(mk, 'C', p['pw'] + 0.1)
            Bm.aperture(mk + ('B',), 'C', p['pw'] + 0.1)
            Fm.flash(mk, x, y)
            Bm.flash(mk + ('B',), x, y)
        else:
            raise NotImplementedError

    # 过孔铜环（顶层 + 底层）
    for v in vias:
        vk = ('VIA', round(B.VIA_PAD, 3))
        F.aperture(vk, 'C', B.VIA_PAD)
        Bc.aperture(vk + ('B',), 'C', B.VIA_PAD)
        F.flash(vk, v['x'], v['y'])
        Bc.flash(vk + ('B',), v['x'], v['y'])

    # 走线
    for t in tracks:
        layer = t['layer']
        key = ('T', round(t['w'], 3))
        if layer == 0:
            F.aperture(key, 'C', t['w'])
            F.draw(key, t['pts'])
        else:
            k2 = ('TB', round(t['w'], 3))
            Bc.aperture(k2, 'C', t['w'])
            Bc.draw(k2, t['pts'])

    # ---------------- 底层分区铺铜（AGND / DGND）----------------
    pours = getattr(B, 'POURS', None)
    if not pours:
        pours = [dict(net='GND', layer=1, polys=[board_outline_pts(0.6)])]
    pours = [pz for pz in pours if pz.get('layer', 1) == 1]

    def _pip(pt, poly):
        """点是否在多边形内"""
        x, y = pt
        inside = False
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            if (y1 > y) != (y2 > y):
                xin = (x2 - x1) * (y - y1) / (y2 - y1) + x1
                if x < xin:
                    inside = not inside
        return inside

    def _pour_net_at(x, y):
        for pz in pours:
            for poly in pz['polys']:
                if _pip((x, y), poly):
                    return pz['net']
        return None

    Bc.setpol('D')
    for pz in pours:
        for poly in pz['polys']:
            Bc.region(poly)

    # 挖空：凡是不属于"所在铺铜网络"的焊盘、安装孔、过孔、底层走线
    Bc.setpol('C')
    cleared = set()

    def _clear_circle(x, y, r):
        key = ('CLR', round(r * 2, 3))
        if key not in cleared:
            Bc.aperture(key, 'C', r * 2)
            cleared.add(key)
        Bc.flash(key, x, y)

    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            _clear_circle(x, y, p['drill'] / 2 + 0.6)
            continue
        cnet = _pour_net_at(x, y)
        if cnet is not None and net == cnet:
            continue
        r = (p['pw'] / 2 if p['shape'] == 'c' else max(p['pw'], p['ph']) / 2) + B.CLEARANCE
        _clear_circle(x, y, r)
    for v in vias:
        if v['net'] in POUR_NETS:
            continue
        _clear_circle(v['x'], v['y'], B.VIA_PAD / 2 + B.CLEARANCE)
    for t in tracks:
        if t['layer'] != 1:
            continue
        r = t['w'] + 2 * B.CLEARANCE
        key = ('CLRT', round(r, 3))
        if key not in cleared:
            Bc.aperture(key, 'C', r)
            cleared.add(key)
        Bc.draw(key, t['pts'])

    Bc.setpol('D')
    # 重新画底层焊盘 / 过孔 / 走线（铺铜网络焊盘与铺铜相连，其余与铺铜隔离）
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            continue
        key = ('C', round(p['pw'], 3)) + ('B',)
        Bc.setpol('D')
        Bc.flash(key, x, y)
    for v in vias:
        vk = ('VIA', round(B.VIA_PAD, 3)) + ('B',)
        Bc.setpol('D')
        Bc.flash(vk, v['x'], v['y'])
    for t in tracks:
        if t['layer'] != 1:
            continue
        Bc.setpol('D')
        Bc.draw(('TB', round(t['w'], 3)), t['pts'])

    # 丝印
    sil = 0.15
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            continue
        pass
    for part in B.PARTS:
        fp = B.FP[part['fp']]
        bx1, by1, bx2, by2 = fp['body']
        pts = [B.rot_xy(px, py, part['rot']) for (px, py) in
               [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2), (bx1, by1)]]
        pts = [(part['x'] + dx, part['y'] + dy) for (dx, dy) in pts]
        key = ('S', sil)
        Fs.aperture(key, 'C', sil)
        Fs.draw(key, pts)
        # 参考号 + 值
        rox, roy = fp['ref_off']
        dx, dy = B.rot_xy(rox, roy, part['rot'])
        if part['fp'] != 'mount':
            add_text(Fs, part['ref'], part['x'] + dx, part['y'] + dy, 1.3, 0)
        vox, voy = fp['val_off']
        dx, dy = B.rot_xy(vox, voy, part['rot'])
        if part['fp'] not in ('mount',):
            add_text(Fs, part['val'], part['x'] + dx, part['y'] + dy, 1.0, 0)
        # DIP-8 一脚标记
        if part['fp'] == 'dip8':
            cx, cy = part['x'] - 2.6, part['y'] - 0.8
            Fs.draw(key, [(cx - 0.9, cy - 0.9), (cx + 0.9, cy - 0.9),
                          (cx + 0.9, cy + 0.9), (cx - 0.9, cy + 0.9), (cx - 0.9, cy - 0.9)])
    # 丝印文字
    for (text, x, y, size, rot) in B.SILK_TEXT:
        add_text(Fs, text, x, y, size * 1.0, rot)
    # 额外丝印线段（CT 穿线箭头 / 中心孔标识等）
    for pts in getattr(B, 'SILK_LINES', []):
        Fs.draw(key, [(px, py) for (px, py) in pts])
    # 板框
    key = ('E', 0.15)
    Ec.aperture(key, 'C', 0.15)
    Ec.draw(key, board_outline_pts(0.0) + [board_outline_pts(0.0)[0]])

    F.save(os.path.join(GERBER_DIR, 'Gerber_TopLayer.GTL'))
    Bc.save(os.path.join(GERBER_DIR, 'Gerber_BottomLayer.GBL'))
    Fs.save(os.path.join(GERBER_DIR, 'Gerber_TopSilkscreenLayer.GTO'))
    Bs.save(os.path.join(GERBER_DIR, 'Gerber_BottomSilkscreenLayer.GBO'))
    Fm.save(os.path.join(GERBER_DIR, 'Gerber_TopSolderMaskLayer.GTS'))
    Bm.save(os.path.join(GERBER_DIR, 'Gerber_BottomSolderMaskLayer.GBS'))
    Ec.save(os.path.join(GERBER_DIR, 'Gerber_BoardOutlineLayer.GKO'))
    # 钻孔
    pth, npth = [], []
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            npth.append((p['drill'], x, y))
        else:
            pth.append((p['drill'], x, y))
    for v in vias:
        pth.append((B.VIA_DRILL, v['x'], v['y']))
    write_drill(os.path.join(GERBER_DIR, 'Drill_PTH_Through.DRL'), pth)
    write_drill(os.path.join(GERBER_DIR, 'Drill_NPTH_Through.DRL'), npth)


def write_drill(path, holes):
    tools = {}
    for (d, x, y) in holes:
        tools.setdefault(round(d, 3), []).append((x, y))
    lines = ['M48', ';DRILL file', ';FORMAT={-:-/ absolute / metric / decimal}', 'METRIC,TZ']
    for k, (d, _) in enumerate(sorted(tools.items()), start=1):
        lines.append('T%dC%.3f' % (k, d))
    lines += ['%', 'G90', 'G05']
    for k, (d, pts) in enumerate(sorted(tools.items()), start=1):
        lines.append('T%d' % k)
        for (x, y) in pts:
            lines.append('X%.3fY%.3f' % (x, y))
    lines.append('T0')
    lines.append('M30')
    with open(path, 'w', encoding='ascii') as f:
        f.write('\n'.join(lines) + '\n')


# ------------------------------------------------------------------ 5x7 笔画字体（丝印/装配图）
FONT = {
 'A': ["01110","10001","10001","11111","10001","10001","10001"],
 'B': ["11110","10001","10001","11110","10001","10001","11110"],
 'C': ["01110","10001","10000","10000","10000","10001","01110"],
 'D': ["11110","10001","10001","10001","10001","10001","11110"],
 'E': ["11111","10000","10000","11110","10000","10000","11111"],
 'F': ["11111","10000","10000","11110","10000","10000","10000"],
 'G': ["01110","10001","10000","10111","10001","10001","01111"],
 'H': ["10001","10001","10001","11111","10001","10001","10001"],
 'I': ["01110","00100","00100","00100","00100","00100","01110"],
 'J': ["00111","00010","00010","00010","00010","10010","01100"],
 'K': ["10001","10010","10100","11000","10100","10010","10001"],
 'L': ["10000","10000","10000","10000","10000","10000","11111"],
 'M': ["10001","11011","10101","10101","10001","10001","10001"],
 'N': ["10001","11001","10101","10011","10001","10001","10001"],
 'O': ["01110","10001","10001","10001","10001","10001","01110"],
 'P': ["11110","10001","10001","11110","10000","10000","10000"],
 'Q': ["01110","10001","10001","10001","10101","10010","01101"],
 'R': ["11110","10001","10001","11110","10100","10010","10001"],
 'S': ["01111","10000","10000","01110","00001","00001","11110"],
 'T': ["11111","00100","00100","00100","00100","00100","00100"],
 'U': ["10001","10001","10001","10001","10001","10001","01110"],
 'V': ["10001","10001","10001","10001","10001","01010","00100"],
 'W': ["10001","10001","10001","10101","10101","11011","10001"],
 'X': ["10001","10001","01010","00100","01010","10001","10001"],
 'Y': ["10001","10001","01010","00100","00100","00100","00100"],
 'Z': ["11111","00001","00010","00100","01000","10000","11111"],
 '0': ["01110","10001","10011","10101","11001","10001","01110"],
 '1': ["00100","01100","00100","00100","00100","00100","01110"],
 '2': ["01110","10001","00001","00010","00100","01000","11111"],
 '3': ["11111","00010","00100","00010","00001","10001","01110"],
 '4': ["00010","00110","01010","10010","11111","00010","00010"],
 '5': ["11111","10000","11110","00001","00001","10001","01110"],
 '6': ["00110","01000","10000","11110","10001","10001","01110"],
 '7': ["11111","00001","00010","00100","01000","01000","01000"],
 '8': ["01110","10001","10001","01110","10001","10001","01110"],
 '9': ["01110","10001","10001","01111","00001","00010","01100"],
 ' ': ["00000"] * 7,
 '-': ["00000","00000","00000","11111","00000","00000","00000"],
 '.': ["00000","00000","00000","00000","00000","01100","01100"],
 '/': ["00001","00001","00010","00100","01000","10000","10000"],
 '(': ["00010","00100","01000","01000","01000","00100","00010"],
 ')': ["01000","00100","00010","00010","00010","00100","01000"],
 '+': ["00000","00100","00100","11111","00100","00100","00000"],
 '~': ["00000","00000","01001","10110","00000","00000","00000"],
}


def text_cells(text, x, y, h, rot=0):
    """返回字符像素中心点列表（h=字符高度 mm）"""
    cw = h * 5 / 7.0
    gap = cw * 0.45
    out = []
    cx = 0.0
    for ch in str(text).upper():
        g = FONT.get(ch, FONT[' '])
        for row in range(7):
            for col in range(5):
                if g[row][col] == '1':
                    px = cx + (col + 0.5) * cw / 5.0
                    py = y + (6 - row + 0.5) * h / 7.0
                    out.append((px, py))
        cx += cw + gap
    if rot:
        out = [(px, py) for (px, py) in
               [(x + (py - y), y - (px - x)) for (px, py) in out]]
    else:
        out = [(x + px, py) for (px, py) in out]
    return out


def add_text(g, text, x, y, h, rot=0):
    cw = h * 5 / 7.0
    key = ('TXT', round(cw * 0.9 / 5.0, 3))
    if key not in g.ap:
        g.aperture(key, 'C', max(0.15, h * 0.16))
    for (px, py) in text_cells(text, x, y, h, rot):
        g.flash(key, px, py)


# ------------------------------------------------------------------ 渲染
def render(pads, tracks, vias):
    os.makedirs(RENDER_DIR, exist_ok=True)
    from PIL import Image, ImageDraw, ImageFont
    S = 10  # px/mm
    W, H = int(BW * S), int(BH * S)
    try:
        font = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 12)
        font_s = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 9)
    except Exception:
        font = ImageFont.load_default()
        font_s = font

    def mk(bg):
        img = Image.new('RGB', (W, H), bg)
        return img, ImageDraw.Draw(img)

    def P(x, y):
        return (x * S, (BH - y) * S)

    def ell(draw, cx, cy, r, **kw):
        x0, y0 = P(cx - r, cy + r)
        x1, y1 = P(cx + r, cy - r)
        draw.ellipse([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], **kw)

    # 主视图
    img, d = mk((18, 22, 28))
    # 底铺地（分区：AGND 浅蓝 / DGND 深蓝）
    _pours = getattr(B, 'POURS', None) or [dict(net='GND', polys=[board_outline_pts(0.6)])]
    for _pz in _pours:
        _col = (30, 70, 105) if _pz['net'] == 'AGND' else (20, 42, 64)
        for _poly in _pz['polys']:
            d.polygon([P(x, y) for (x, y) in _poly], fill=_col)
    # 底层走线
    for t in tracks:
        if t['layer'] != 1:
            continue
        d.line([P(x, y) for (x, y) in t['pts']], fill=(40, 90, 140),
               width=max(1, int(t['w'] * S)), joint='curve')
    # 顶层走线
    for t in tracks:
        if t['layer'] != 0:
            continue
        d.line([P(x, y) for (x, y) in t['pts']], fill=(200, 70, 50),
               width=max(1, int(t['w'] * S)), joint='curve')
    # 焊盘
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            continue
        r = p['pw'] / 2
        if net in POUR_NETS:
            col = (230, 200, 60)
        else:
            col = (240, 170, 60)
        ell(d, x, y, r, fill=col)
    # 钻孔
    for (ref, name, x, y, p, net) in pads:
        ell(d, x, y, p['drill'] / 2, fill=(10, 10, 12))
    # 过孔
    for v in vias:
        ell(d, v['x'], v['y'], B.VIA_PAD / 2, fill=(230, 190, 160))
        ell(d, v['x'], v['y'], B.VIA_DRILL / 2, fill=(10, 10, 12))
    # 丝印
    for part in B.PARTS:
        fp = B.FP[part['fp']]
        bx1, by1, bx2, by2 = fp['body']
        pts = [B.rot_xy(px, py, part['rot']) for (px, py) in
               [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2), (bx1, by1)]]
        pts = [(part['x'] + dx, part['y'] + dy) for (dx, dy) in pts]
        d.line([P(x, y) for (x, y) in pts], fill=(245, 245, 240), width=1)
        if part['fp'] != 'mount':
            d.text(P(part['x'], part['y'] + 1.0), part['ref'], font=font_s,
                   fill=(255, 220, 120), anchor='mm')
    # 板框
    d.line([P(x, y) for (x, y) in board_outline_pts(0.0) + [board_outline_pts(0.0)[0]]],
           fill=(150, 220, 150), width=2)
    img.save(os.path.join(RENDER_DIR, 'PCB_top.png'))

    # 装配图
    img2, d2 = mk((250, 250, 245))
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            ell(d2, x, y, p['drill'] / 2, outline=(120, 120, 120), width=1)
            continue
        ell(d2, x, y, p['pw'] / 2, fill=(185, 185, 185))
    for part in B.PARTS:
        fp = B.FP[part['fp']]
        bx1, by1, bx2, by2 = fp['body']
        pts = [B.rot_xy(px, py, part['rot']) for (px, py) in
               [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2), (bx1, by1)]]
        pts = [(part['x'] + dx, part['y'] + dy) for (dx, dy) in pts]
        d2.line([P(x, y) for (x, y) in pts], fill=(20, 20, 20), width=1)
        d2.text(P(part['x'], part['y']), part['ref'], font=font, fill=(0, 0, 160), anchor='mm')
        d2.text(P(part['x'], part['y'] - 1.6), part['val'], font=font_s, fill=(120, 0, 0), anchor='mm')
    d2.line([P(x, y) for (x, y) in board_outline_pts(0.0) + [board_outline_pts(0.0)[0]]],
            fill=(0, 0, 0), width=2)
    img2.save(os.path.join(RENDER_DIR, 'PCB_assembly.png'))
    return img, img2


# ------------------------------------------------------------------ BOM
BOM_NOTE = {
    'J5p': '2x5 排母 2.54（接强电板 J5 排针；1/3/5/7=V1P/I1P/V2P/I2P，2/4/6/8=VBIAS，9/10=NC）',
    'U0': '蓝丸 STM32F103C8T6 最小系统 2x20 排母（排距 17.78mm）',
    'U1': 'LM358 DIP-8（5V 供电，VBIAS 1.65V 跟随器）',
    'R6': '10kΩ 1% 轴向（偏置分压上臂 3V3→DIV）',
    'R7': '10kΩ 1% 轴向（偏置分压下臂 DIV→AGND）',
    'C3': '10µF/16V 电解（DIV 滤波，有极性，+ 接 DIV）',
    'C4': '100nF 瓷片（DIV 滤波）',
    'U2': 'LM2596-5.0 TO-220-5（电池 7.4V→5V 降压）',
    'C1': '220µF/25V 电解（LM2596 输入，+ 接 VIN）',
    'C2': '220µF/10V 电解（LM2596 输出，+ 接 5V）',
    'L1': '100µH 直插功率电感（Φ10，额定 ≥2A）',
    'D9': 'SS34 肖特基 DO-201（续流，阳极=DGND，阴极=U2.2 SW）',
    'OLED': '0.96" I2C OLED 模块（4 针：1 GND/2 VDD/3 SCL/4 SDA）',
    'J6': '2.54 单排针 1x4（UART：1=3V3, 2=PA9 TX, 3=PA10 RX, 4=DGND）',
    'J7': '2.54 单排针 1x4（SWD：1=3V3, 2=PA13, 3=PA14, 4=DGND；PA13/14 焊盘不连板内网，需飞线到蓝丸底部 4 针）',
    'JP2': '2.54 单排针 1x3（档位 PB0：1=3V3, 2=PB0, 3=DGND）',
    'JP3': '2.54 单排针 1x3（档位 PB1：1=3V3, 2=PB1, 3=DGND）',
    'J8': 'KF301-2P 5.08mm 接线端子（电池 7.4V 输入）',
    'P_LINK': '0Ω 轴向电阻：AGND 与 DGND 的单点连接（务必装，否则两块地不通）',
    'TP1': '测试盘 Φ1.8 裸铜（5V）', 'TP2': '测试盘 Φ1.8 裸铜（3V3）',
    'TP3': '测试盘 Φ1.8 裸铜（DIV 1.65V）', 'TP4': '测试盘 Φ1.8 裸铜（VBIAS 1.65V）',
    'TP5': '测试盘 Φ1.8 裸铜（PA4/ADC0）', 'TP6': '测试盘 Φ1.8 裸铜（PA5/ADC1）',
    'TP7': '测试盘 Φ1.8 裸铜（AGND）',
}

def gen_bom():
    os.makedirs(os.path.join(OUT, '..', 'bom_lv'), exist_ok=True)
    rows = []
    for part in B.PARTS:
        if part['fp'] == 'mount':
            continue
        fp = B.FP[part['fp']]
        rows.append(dict(
            位号=part['ref'], 型号值=part['val'],
            封装=fp['desc'], 数量=1,
            备注=BOM_NOTE.get(part['ref'], '')))
    rows.sort(key=lambda r: (r['封装'], r['型号值']))
    path = os.path.join(OUT, '..', 'bom_lv', 'BOM_弱电板V1.csv')
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['位号', '型号值', '封装', '数量', '备注'])
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return rows, path


if __name__ == '__main__':
    print('开始自动布线 ...')
    r, failed = router_main()
    print('布线失败网络:', failed if failed else '无')
    for k, t in enumerate(r.tracks):
        t['id'] = k
    pads = PADS
    errs = verify(pads, r.tracks, r.vias)
    print('校验问题数:', len(errs))
    for e in errs[:40]:
        print('  ', e)
    if errs:
        print('存在校验问题，先不生成 Gerber'); sys.exit(1)
    print('过孔数:', len(r.vias), ' 走线段数:', len(r.tracks))
    gen_gerbers(pads, r.tracks, r.vias)
    render(pads, r.tracks, r.vias)
    rows, p = gen_bom()
    print('Gerber/渲染/BOM 已生成')
