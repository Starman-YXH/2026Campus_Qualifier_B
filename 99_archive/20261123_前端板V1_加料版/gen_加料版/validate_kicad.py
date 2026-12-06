# -*- coding: utf-8 -*-
"""
KiCad 7 工程独立校验器（不依赖 KiCad，纯文本/S 表达式解析）：
    python validate_kicad.py [--dir <kicad 目录>]

校验内容：
  1. 三个文件能否整体解析（S 表达式括号配平 / JSON 合法）
  2. PCB：footprint/pad/segment/via 数量与 board.py/pcb_fab.py 完全对应；
         网络名与 board.py 一致；GND 不出现在走线/过孔；板框闭合；GND 铺铜存在
  3. SCH：符号实例、引脚连线、net label / 电源符号 与网络表逐引脚一致
"""
import os
import sys
import json
import math
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import board as B      # noqa: E402
import pcb_fab as F    # noqa: E402

PROJECT = '前端板V1'
BH = B.BOARD['h']
BW = B.BOARD['w']


# ------------------------------------------------------------------ S 表达式
class ParseError(Exception):
    pass


def parse_sexp(text):
    n = len(text)
    pos = 0

    def skip_ws():
        nonlocal pos
        while pos < n and text[pos] in ' \t\r\n':
            pos += 1

    def expr():
        nonlocal pos
        skip_ws()
        if pos >= n:
            raise ParseError('unexpected EOF')
        c = text[pos]
        if c == '(':
            pos += 1
            items = []
            while True:
                skip_ws()
                if pos >= n:
                    raise ParseError('unbalanced parentheses (missing ))')
                if text[pos] == ')':
                    pos += 1
                    return items
                items.append(expr())
        if c == '"':
            pos += 1
            buf = []
            while pos < n:
                ch = text[pos]
                if ch == '\\':
                    nxt = text[pos + 1:pos + 2]
                    buf.append({'n': '\n', 't': '\t', 'r': '\r',
                                '\\': '\\', '"': '"'}.get(nxt, nxt))
                    pos += 2
                    continue
                if ch == '"':
                    pos += 1
                    return ''.join(buf)
                buf.append(ch)
                pos += 1
            raise ParseError('unterminated quoted string')
        start = pos
        while pos < n and text[pos] not in ' \t\r\n()"':
            pos += 1
        if start == pos:
            raise ParseError('bad token at char %d' % pos)
        return text[start:pos]

    value = expr()
    skip_ws()
    if pos != n:
        raise ParseError('trailing data at char %d' % pos)
    return value


def count_parens(text):
    """返回 (左括号数, 右括号数)，跳过字符串内部"""
    depth = 0
    l = r = 0
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == '(':
            l += 1
            depth += 1
        elif ch == ')':
            r += 1
            depth -= 1
    return l, r, depth


def kids(node, name):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == name]


def kid(node, name, default=None):
    ks = kids(node, name)
    return ks[0] if ks else default


def item(node, name, idx=1, default=None):
    k = kid(node, name)
    if k is None or len(k) <= idx:
        return default
    return k[idx]


def all_uuid_tokens(node, acc):
    if isinstance(node, list):
        if node and node[0] in ('uuid', 'tstamp') and len(node) >= 2 and isinstance(node[1], str):
            acc.append(node[1])
            return
        for c in node:
            all_uuid_tokens(c, acc)


# ------------------------------------------------------------------ 校验框架
class Checker:
    def __init__(self):
        self.ok = 0
        self.fail = 0
        self.msgs = []

    def check(self, cond, title, detail=''):
        if cond:
            self.ok += 1
            print('  [ OK ] %s' % title)
        else:
            self.fail += 1
            print('  [FAIL] %s   %s' % (title, detail))
            self.msgs.append(title)

    def info(self, text):
        print('        %s' % text)


def r3(v):
    return round(float(v), 3)


def pt(x, y):
    """board.py 坐标 -> KiCad PCB 坐标（与 gen_kicad.py 一致）"""
    return (r3(x), r3(BH - y))


# ------------------------------------------------------------------ PCB 校验
def check_pcb(path, tracks, vias, ck):
    text = open(path, encoding='utf-8').read()
    l, r, depth = count_parens(text)
    ck.check(l == r and depth == 0, 'PCB 括号配平', 'left=%d right=%d depth=%d' % (l, r, depth))
    try:
        root = parse_sexp(text)
    except ParseError as e:
        ck.check(False, 'PCB 可整体解析', str(e))
        return
    ck.check(True, 'PCB 可整体解析（%d 字节）' % len(text))
    ck.check(root[0] == 'kicad_pcb', 'kicad_pcb 根节点', str(root[0]))
    ck.check(str(item(root, 'version')) == '20221018', 'PCB 版本 20221018',
             str(item(root, 'version')))
    top = [c for c in root[1:] if isinstance(c, list) and c]

    # ---- 网络表 ----
    nets = [(int(c[1]), c[2]) for c in top if c[0] == 'net']
    names = [n for (_i, n) in nets]
    ck.check(names[0] == '', 'net 0 = 空网络', names[:1])
    ck.check(set(n2 for (_i, n2) in nets if n2) == set(B.NETS.keys()),
             'PCB 网络名与 board.py 完全一致（%d 个）' % len(B.NETS),
             'PCB=%s' % sorted(set(n for n in names if n)))
    num2name = {i: n for (i, n) in nets}
    name2num = {n: i for (i, n) in nets}

    # ---- 封装 / 焊盘 ----
    fps = [c for c in top if c[0] == 'footprint']
    ck.check(len(fps) == len(B.PARTS),
             'footprint 数量 = 元件数（%d，含 4 个安装孔）' % len(B.PARTS),
             'PCB=%d' % len(fps))
    fp_by_ref = {}
    pad_total = 0
    for fp in fps:
        ref = None
        for t in kids(fp, 'fp_text'):
            if len(t) > 2 and t[1] == 'reference':
                ref = t[2]
        ck.check(ref is not None, '每个 footprint 有 reference 文本')
        fp_by_ref[ref] = fp
        pad_total += len(kids(fp, 'pad'))
    ck.check(len(fp_by_ref) == len(B.PARTS), 'footprint 位号唯一')
    ck.check(set(fp_by_ref) == {p['ref'] for p in B.PARTS}, 'footprint 位号集合与 board.py 一致',
             str(sorted(set(fp_by_ref) - {p['ref'] for p in B.PARTS})))
    ck.check(pad_total == len(F.PADS), '焊盘总数 = %d' % len(F.PADS), 'PCB=%d' % pad_total)

    # 逐焊盘核对网络
    bad = []
    for part in B.PARTS:
        fp = fp_by_ref.get(part['ref'])
        if fp is None:
            bad.append(part['ref'])
            continue
        got = {}
        for pad in kids(fp, 'pad'):
            pname = pad[1]
            netnode = kid(pad, 'net')
            got[pname] = netnode[2] if netnode and len(netnode) > 2 else None
        exp = {name: B.pad_net(part['ref'], name) for (name, _x, _y, _p) in B.part_pads(part)}
        if got != exp:
            bad.append('%s: got=%s exp=%s' % (part['ref'], got, exp))
    ck.check(not bad, '每个焊盘的 net 与 board.py 网络表一致', '; '.join(bad[:3]))

    # ---- 走线 ----
    segs = [c for c in top if c[0] == 'segment']
    exp_segs = []
    exp_len = 0.0
    for ti, t in enumerate(tracks):
        layer = 'F.Cu' if t['layer'] == 0 else 'B.Cu'
        for k in range(len(t['pts']) - 1):
            a = pt(*t['pts'][k])
            b = pt(*t['pts'][k + 1])
            exp_segs.append((layer, r3(t['w']), t['net'], tuple(sorted([a, b]))))
            exp_len += math.hypot(t['pts'][k + 1][0] - t['pts'][k][0],
                                  t['pts'][k + 1][1] - t['pts'][k][1])
    got_segs = []
    for s in segs:
        st = kid(s, 'start')
        en = kid(s, 'end')
        got_segs.append((item(s, 'layer'), r3(item(s, 'width')),
                         num2name[int(item(s, 'net'))],
                         tuple(sorted([(r3(st[1]), r3(st[2])), (r3(en[1]), r3(en[2]))]))))
    n_router_pts = sum(len(t['pts']) for t in tracks)
    ck.check(len(segs) == sum(len(t['pts']) - 1 for t in tracks),
             'segment 数量 = router track 折线段数（%d = Σ(pts-1)，router 有 %d 条 track / %d 个折点）'
             % (len(segs), len(tracks), n_router_pts))
    ck.check(sorted(got_segs) == sorted(exp_segs), '每段走线的 layer/宽度/net/端点与 router 输出一致')
    gnd_seg = [s for s in got_segs if s[2] == 'GND']
    ck.check(not gnd_seg, 'GND 不出现 track（由底层铺铜连接）', str(gnd_seg[:2]))

    # ---- 过孔 ----
    vias_pcb = [c for c in top if c[0] == 'via']
    ck.check(len(vias_pcb) == len(vias), 'via 数量 = %d' % len(vias), 'PCB=%d' % len(vias_pcb))
    exp_vias = []
    for v in vias:
        p = pt(v['x'], v['y'])
        exp_vias.append((p, r3(B.VIA_PAD), r3(B.VIA_DRILL), 'F.Cu', 'B.Cu', v['net']))
    got_vias = []
    for v in vias_pcb:
        at = kid(v, 'at')
        lay = kid(v, 'layers')
        got_vias.append(((r3(at[1]), r3(at[2])), r3(item(v, 'size')), r3(item(v, 'drill')),
                         lay[1], lay[2], num2name[int(item(v, 'net'))]))
    ck.check(sorted(got_vias) == sorted(exp_vias), 'via 的位置/尺寸/层/net 与 router 输出一致')
    ck.check(not [v for v in got_vias if v[5] == 'GND'], 'GND 不出现 via')

    # ---- 板框 ----
    edges = [c for c in top if c[0] == 'gr_line' and item(c, 'layer') == 'Edge.Cuts']
    ck.check(len(edges) == 8, 'Edge.Cuts 由 8 条线段组成', 'PCB=%d' % len(edges))
    starts = []
    for e in edges:
        a = kid(e, 'start')
        starts.append(((r3(a[1]), r3(a[2])), (r3(kid(e, 'end')[1]), r3(kid(e, 'end')[2]))))
    nxt = dict()
    for (s, e) in starts:
        nxt.setdefault(s, []).append(e)
    closed = all(len(v) == 1 for v in nxt.values()) and \
        all(e in nxt for (_s, e) in starts) and len(nxt) == 8
    ck.check(closed and len(starts) == 8, 'Edge.Cuts 首尾相接构成闭合板框')
    xs = [p[0] for (s, _e) in starts for p in (s,)]
    ys = [p[1] for (s, _e) in starts for p in (s,)]
    exp_outline = [pt(x, y) for (x, y) in F.board_outline_pts(0.0)]
    ck.check(sorted(pt(x, y) for (x, y) in F.board_outline_pts(0.0)) ==
             sorted(list(nxt.keys())),
             '板框顶点 = board_outline_pts() 的 8 点')

    # ---- GND 铺铜 ----
    zones = [c for c in top if c[0] == 'zone']
    ck.check(len(zones) == 1, 'B.Cu 上有 1 个 GND zone', 'PCB=%d' % len(zones))
    if zones:
        z = zones[0]
        ck.check(item(z, 'layer') == 'B.Cu', 'zone 层 = B.Cu', str(item(z, 'layer')))
        ck.check(num2name[int(item(z, 'net'))] == 'GND', 'zone 网络 = GND')
        ck.check((item(z, 'net_name') or '') == 'GND', 'zone net_name = GND')
        pts = kid(kid(z, 'polygon'), 'pts')
        xy = [(r3(p[1]), r3(p[2])) for p in pts if p and p[0] == 'xy']
        ck.check(len(xy) == 8, 'zone 多边形 = 8 点', 'n=%d' % len(xy))
        exp_zone = sorted(pt(x, y) for (x, y) in F.board_outline_pts(0.6))
        ck.check(sorted(xy) == exp_zone, 'zone 多边形 = 板框内缩 0.6mm')
        fillnode = kid(z, 'fill')
        ck.check(fillnode is not None and fillnode[1] == 'yes', 'zone fill = yes',
                 str(fillnode[:2] if fillnode else None))

    # ---- UUID 唯一性 ----
    acc = []
    all_uuid_tokens(root, acc)
    ck.check(len(acc) == len(set(acc)), 'PCB 内 uuid/tstamp 唯一（%d 个）' % len(acc),
             '重复 %d 个' % (len(acc) - len(set(acc))))
    ck.info('PCB 统计：footprint=%d pads=%d segments=%d vias=%d zones=%d nets=%d'
            % (len(fps), pad_total, len(segs), len(vias_pcb), len(zones), len(nets)))


# ------------------------------------------------------------------ SCH 校验
def check_sch(path, ck):
    text = open(path, encoding='utf-8').read()
    l, r, depth = count_parens(text)
    ck.check(l == r and depth == 0, 'SCH 括号配平', 'left=%d right=%d depth=%d' % (l, r, depth))
    try:
        root = parse_sexp(text)
    except ParseError as e:
        ck.check(False, 'SCH 可整体解析', str(e))
        return
    ck.check(True, 'SCH 可整体解析（%d 字节）' % len(text))
    ck.check(root[0] == 'kicad_sch', 'kicad_sch 根节点', str(root[0]))
    ck.check(str(item(root, 'version')) == '20230121', 'SCH 版本 20230121',
             str(item(root, 'version')))
    ck.check(item(root, 'paper') == 'A3', '图纸 A3', str(item(root, 'paper')))
    tb = kid(root, 'title_block')
    ck.check(tb is not None and item(tb, 'title', default='') ==
             '2026 电赛校赛 B 题 单相功率分析仪 - 模拟前端板 V1', '标题栏 title 正确',
             str(item(tb, 'title') if tb else None))
    ck.check(tb is not None and item(tb, 'rev') == 'A', '标题栏 rev = A')
    ck.check(tb is not None and item(tb, 'date') == '2026-11-23', '标题栏 date 正确')

    # ---- 符号库 ----
    lib = kid(root, 'lib_symbols')
    ck.check(lib is not None, '存在 lib_symbols')
    lib_pins = {}
    lib_names = []
    for sym in (kids(lib, 'symbol') if lib else []):
        name = sym[1]
        lib_names.append(name)
        pins = {}
        for sub in kids(sym, 'symbol'):
            for pin in kids(sub, 'pin'):
                num = item(pin, 'number')
                at = kid(pin, 'at')
                pins[num] = (float(at[1]), float(at[2]))
        lib_pins[name] = pins
    EXPECT_LIBS = {'B_V1:R', 'B_V1:C', 'B_V1:D', 'B_V1:OPAMP8', 'B_V1:TRANSFORMER',
                   'B_V1:CONN2', 'B_V1:CONN4', 'B_V1:TP', 'B_V1:GND', 'B_V1:+3V3'}
    ck.check(EXPECT_LIBS.issubset(set(lib_names)), '内嵌 10 个符号（R/C/D/OPAMP8/TRANSFORMER/CONN2/CONN4/TP/GND/+3V3）',
             str(sorted(EXPECT_LIBS - set(lib_names))))

    # ---- 实例 ----
    syms = [c for c in root[1:] if isinstance(c, list) and c and c[0] == 'symbol']
    dev, pwr = {}, {}
    bad_inst = []
    for s in syms:
        lib_id = item(s, 'lib_id')
        ref = None
        inst = kid(s, 'instances')
        if inst is None:
            bad_inst.append('无 instances')
            continue
        proj = kid(inst, 'project')
        pathn = kid(proj, 'path') if proj else None
        if pathn is None or len(pathn) < 2:
            bad_inst.append('无 path')
            continue
        refnode = kid(pathn, 'reference')
        ref = refnode[1] if refnode and len(refnode) > 1 else None
        if kid(s, 'uuid') is None:
            bad_inst.append('无 uuid')
        if proj is not None and proj[1] != PROJECT:
            bad_inst.append('project 名不符')
        if pathn is not None and not str(pathn[1]).startswith('/'):
            bad_inst.append('path 格式不符')
        at = kid(s, 'at')
        entry = (lib_id, float(at[1]), float(at[2]), ref)
        if lib_id in ('B_V1:GND', 'B_V1:+3V3'):
            pwr[ref] = entry
        else:
            dev[ref] = entry
    ck.check(not bad_inst, '每个 symbol 实例都有 instances/project/path/reference/uuid',
             '; '.join(bad_inst[:5]))
    exp_refs = {p['ref'] for p in B.PARTS if p['fp'] != 'mount'}
    ck.check(set(dev) == exp_refs, '元件实例数 = %d（不含安装孔）' % len(exp_refs),
             'PCB=%s' % sorted(set(dev) - exp_refs))
    ck.check(len(pwr) == 22, 'GND/3V3 电源符号 22 个（GND 15 + 3V3 7）', str(len(pwr)))

    # ---- 连线 / label ----
    wires = []
    for w in [c for c in root[1:] if isinstance(c, list) and c and c[0] == 'wire']:
        pts = kid(w, 'pts')
        xy = [(r3(p[1]), r3(p[2])) for p in pts if p[0] == 'xy']
        wires.append((xy[0], xy[1]))
    labels = {}
    for lb in [c for c in root[1:] if isinstance(c, list) and c and c[0] == 'label']:
        at = kid(lb, 'at')
        labels[(r3(at[1]), r3(at[2]))] = lb[1]
    pin_pos = {}
    for ref, (lib_id, X, Y, _r) in dev.items():
        for pnum, (px, py) in lib_pins.get(lib_id, {}).items():
            pin_pos[(r3(X + px), r3(Y - py))] = (ref, pnum)
    pwr_pos = {}
    for ref, (lib_id, X, Y, _r) in pwr.items():
        net = 'GND' if lib_id == 'B_V1:GND' else '3V3'
        pwr_pos[(r3(X), r3(Y))] = net

    ck.check(len(wires) == len(pin_pos), 'wire 数量 = 元件引脚数（%d）' % len(pin_pos),
             'wires=%d pins=%d' % (len(wires), len(pin_pos)))
    # 每个引脚都要有一条 wire 端点落在引脚连接点上
    conn = {}
    unmatched = []
    for (a, b) in wires:
        if a in pin_pos and b not in pin_pos:
            conn.setdefault(pin_pos[a], []).append(b)
        elif b in pin_pos and a not in pin_pos:
            conn.setdefault(pin_pos[b], []).append(a)
        else:
            unmatched.append((a, b))
    missing = [pp for pp in pin_pos.values() if pp not in conn]
    ck.check(not missing, '每条 wire 一端接元件引脚、另一端接 label/电源符号',
             'missing pins: %s' % (missing[:5],))
    ck.check(len(conn) == len(pin_pos), '所有元件引脚都已引线（%d）' % len(pin_pos))

    # 逐引脚确定网络，并与 board.py 对比
    exp_net = {}
    for part in B.PARTS:
        for (name, _x, _y, _p) in B.part_pads(part):
            n = B.pad_net(part['ref'], name)
            if n:
                exp_net[(part['ref'], name)] = n
    got_net = {}
    bad_net = []
    missing_end = []
    for (ref, pnum), ends in conn.items():
        cand = []
        for e in ends:
            if e in labels:
                cand.append(labels[e])
            elif e in pwr_pos:
                cand.append(pwr_pos[e])
        if not cand:
            missing_end.append((ref, pnum))
            continue
        got_net[(ref, pnum)] = cand[0]
    ck.check(not missing_end, '每条引出线末端都有 net label 或电源符号',
             str(missing_end[:5]))
    for k2, v2 in exp_net.items():
        g = got_net.get(k2)
        if g != v2:
            bad_net.append('%s.%s got=%s exp=%s' % (k2[0], k2[1], g, v2))
    ck.check(not bad_net, '原理图逐引脚网络 = board.py 网络表（%d 个引脚）' % len(exp_net),
             '; '.join(bad_net[:5]))
    used = set(got_net.values())
    ck.check(used == set(B.NETS.keys()), '原理图出现全部 %d 个网络' % len(B.NETS),
             '缺: %s' % sorted(set(B.NETS) - used))
    ck.check(len(labels) + len(pwr_pos) == len(pin_pos),
             'net label + 电源符号数量 = 引脚数（%d + %d = %d）'
             % (len(labels), len(pwr_pos), len(pin_pos)))

    # ---- 实例 uuid / sheet_instances ----
    acc = []
    all_uuid_tokens(root, acc)
    ck.check(len(acc) == len(set(acc)), 'SCH 内 uuid 唯一（%d 个）' % len(acc),
             '重复 %d 个' % (len(acc) - len(set(acc))))
    si = kid(root, 'sheet_instances')
    ck.check(si is not None and len(kids(si, 'path')) >= 1, '存在 sheet_instances')
    if si:
        pth = kid(si, 'path')
        ck.check(pth[1] == '/', 'sheet_instances 路径 = /', str(pth[1]))
        ck.check(item(pth, 'page') == '1', 'sheet_instances page = 1')
    ck.info('SCH 统计：symbols=%d (device=%d power=%d) wires=%d labels=%d lib_symbols=%d'
            % (len(syms), len(dev), len(pwr), len(wires), len(labels), len(lib_names)))


# ------------------------------------------------------------------ 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=os.path.abspath(os.path.join(HERE, '..', 'kicad')))
    args = ap.parse_args()
    d = args.dir
    pro = os.path.join(d, PROJECT + '.kicad_pro')
    sch = os.path.join(d, PROJECT + '.kicad_sch')
    pcb = os.path.join(d, PROJECT + '.kicad_pcb')
    for p in (pro, sch, pcb):
        if not os.path.exists(p):
            raise SystemExit('缺少文件: %s' % p)

    ck = Checker()
    print('=' * 78)
    print('KiCad 7 工程校验：%s' % d)
    print('=' * 78)

    print('\n-- 1) 工程文件 .kicad_pro --')
    try:
        pro_data = json.load(open(pro, encoding='utf-8'))
        ck.check(True, 'JSON 合法（%d 字节）' % os.path.getsize(pro))
        ck.check(pro_data.get('meta', {}).get('filename') == PROJECT + '.kicad_pro',
                 'meta.filename 正确', str(pro_data.get('meta')))
    except Exception as e:
        ck.check(False, '.kicad_pro 可解析', str(e))

    print('\n-- 2) PCB 文件 .kicad_pcb --')
    r, failed = F.router_main()
    ck.check(not failed, 'pcb_fab.router_main() 布线成功（用于比对）', str(failed))
    check_pcb(pcb, r.tracks, r.vias, ck)

    print('\n-- 3) 原理图文件 .kicad_sch --')
    check_sch(sch, ck)

    print('\n' + '=' * 78)
    print('结果：%d 项通过，%d 项失败' % (ck.ok, ck.fail))
    if ck.fail:
        print('失败项：')
        for m in ck.msgs:
            print('  - %s' % m)
        return 1
    print('全部检查通过 ✓')
    return 0


if __name__ == '__main__':
    sys.exit(main())
