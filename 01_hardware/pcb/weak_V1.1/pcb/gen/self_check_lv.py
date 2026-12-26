# -*- coding: utf-8 -*-
"""弱电板自检：分区铺铜连通性 + Gerber 独立解析 + 网络-焊盘对照
+ V1.1 新增：孔到孔 ≥0.30mm / 铜到板框（3mm 倒角多边形）≥0.30mm / 原理图网表 == PCB 网表"""
import os, glob, sys, math
from PIL import Image, ImageDraw
import board as B
import pcb_fab as F

S = 0.05
bw, bh = B.BOARD['w'], B.BOARD['h']
W, H = int(bw / S) + 2, int(bh / S) + 2


def P(x, y):
    return (x / S, (bh - y) / S)


def build_bottom(pads, tracks, vias, pours):
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)

    def pip(pt, poly):
        x, y = pt
        ins = False
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            if (y1 > y) != (y2 > y):
                xin = (x2 - x1) * (y - y1) / (y2 - y1) + x1
                if x < xin:
                    ins = not ins
        return ins

    def pnet(x, y):
        for pz in pours:
            for poly in pz['polys']:
                if pip((x, y), poly):
                    return pz['net']
        return None

    # 铺铜区域
    for pz in pours:
        for poly in pz['polys']:
            d.polygon([P(x, y) for (x, y) in poly], fill=255)
    # 挖空
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            r = p['drill'] / 2 + 0.6
        else:
            cn = pnet(x, y)
            if cn is not None and net == cn:
                continue
            r = (p['pw'] / 2) + B.CLEARANCE
        cx, cy = P(x, y)
        rr = r / S
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
    for v in vias:
        rr = (B.VIA_PAD / 2 + B.CLEARANCE) / S
        cx, cy = P(v['x'], v['y'])
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
    for t in tracks:
        if t['layer'] != 1:
            continue
        d.line([P(x, y) for (x, y) in t['pts']], fill=0,
               width=max(1, int((t['w'] + 2 * B.CLEARANCE) / S)), joint='curve')
    # 重画铜
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            continue
        rr = (p['pw'] / 2) / S
        cx, cy = P(x, y)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
    for v in vias:
        rr = (B.VIA_PAD / 2) / S
        cx, cy = P(v['x'], v['y'])
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
    for t in tracks:
        if t['layer'] != 1:
            continue
        d.line([P(x, y) for (x, y) in t['pts']], fill=255,
               width=max(1, int(t['w'] / S)), joint='curve')
    return img


# ====================== V1.1 新增检查 ======================
def check_hole_to_hole(pads, vias):
    """孔到孔（孔边到孔边）：焊盘孔 / 过孔 / NPTH 两两之间 ≥ B.HOLE_CLEAR"""
    holes = []
    for (ref, name, x, y, p, net) in pads:
        if p.get('drill', 0) > 0:
            holes.append(('%s.%s' % (ref, name), p['drill'], x, y))
    for k, v in enumerate(vias):
        holes.append(('过孔%s(%.2f,%.2f)' % (v['net'], v['x'], v['y']), B.VIA_DRILL, v['x'], v['y']))
    worst = None
    for i in range(len(holes)):
        for j in range(i + 1, len(holes)):
            a, b = holes[i], holes[j]
            gap = math.hypot(a[2] - b[2], a[3] - b[3]) - a[1] / 2.0 - b[1] / 2.0
            if worst is None or gap < worst[0]:
                worst = (gap, a[0], b[0])
    return worst, len(holes)


def check_copper_to_edge(pads, tracks, vias):
    """铜（走线 / 过孔 / 焊盘 / 铺铜）到板框（100×80 四角 3mm 45° 倒角多边形）≥ B.EDGE_CU_CLEAR"""
    worst = None
    for t in tracks:
        d = min(B.outline_signed_dist(px, py) for (px, py) in t['pts']) - t['w'] / 2.0
        if worst is None or d < worst[0]:
            worst = (d, '走线 %s' % t['net'])
    for v in vias:
        d = B.outline_signed_dist(v['x'], v['y']) - B.VIA_PAD / 2.0
        if worst is None or d < worst[0]:
            worst = (d, '过孔 %s(%.2f,%.2f)' % (v['net'], v['x'], v['y']))
    for (ref, name, x, y, p, net) in pads:
        r = 0.0 if p.get('npth') else (p['pw'] / 2.0 if p['shape'] == 'c' else max(p['pw'], p['ph']) / 2.0)
        d = B.outline_signed_dist(x, y) - r
        if worst is None or d < worst[0]:
            worst = (d, '焊盘 %s.%s' % (ref, name))
    for pz in getattr(B, 'POURS', []):
        for poly in pz['polys']:
            d = min(B.outline_signed_dist(px, py) for (px, py) in poly)
            if worst is None or d < worst[0]:
                worst = (d, '铺铜 %s' % pz['net'])
    return worst


def _sch_netlist(path):
    """从 kicad_sch 提取 引脚→网络（走线并查集 + 网络标签 + 符号引脚坐标）"""
    from kiutils.schematic import Schematic
    from kiutils.utils import sexpr as sx
    sch = Schematic.from_sexpr(sx.parse_sexp(open(path, encoding='utf-8').read()))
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

    def key(x, y):
        return (round(x, 2), round(y, 2))

    n_wire = 0
    for g in (sch.graphicalItems or []):
        if g.__class__.__name__ == 'Connection':
            pts = [(p.X, p.Y) for p in g.points]
            n_wire += 1
            for i in range(len(pts) - 1):
                union(key(*pts[i]), key(*pts[i + 1]))
    label_at = {}
    for lab in (sch.labels or []):
        label_at.setdefault(key(lab.position.X, lab.position.Y), set()).add(lab.text)
    root_labels = {}
    for k, texts in label_at.items():
        root_labels.setdefault(find(k), set()).update(texts)
    libpins = {}
    for ls in sch.libSymbols:
        pins = list(ls.pins or [])
        for u in (ls.units or []):
            pins += list(u.pins or [])
        libpins[ls.libId] = [(p.number, p.position.X, p.position.Y) for p in pins]
    netmap = {}
    for sym in sch.schematicSymbols:
        ref = None
        for pr in (sym.properties or []):
            if pr.key == 'Reference':
                ref = pr.value
        if not ref or ref.startswith('#'):
            continue
        if abs(getattr(sym.position, 'angle', 0) or 0) > 1e-6:
            raise RuntimeError('V1.1 网表提取只支持 0° 放置的符号: %s' % ref)
        X, Y = sym.position.X, sym.position.Y
        for (pnum, px, py) in libpins.get(sym.libId, []):
            root = find(key(X + px, Y - py))       # 库坐标 Y 向上 → 图纸 Y 向下取负
            labs = root_labels.get(root, set())
            netmap['%s.%s' % (ref, pnum)] = ('/'.join(sorted(labs)) if labs else None)
    return netmap, n_wire


def _pcb_netlist(path):
    """从 kicad_pcb 提取 焊盘→网络（逐 footprint pad）"""
    from kiutils.board import Board
    from kiutils.utils import sexpr as sx
    b = Board.from_sexpr(sx.parse_sexp(open(path, encoding='utf-8').read()))
    out = {}
    for fp in b.footprints:
        ref = None
        for g in (fp.graphicItems or []):
            if g.__class__.__name__ == 'FpText' and g.type == 'reference':
                ref = g.text
        for pad in fp.pads:
            nm = None
            if pad.net is not None and (pad.net.name or '') != '':
                nm = pad.net.name
            out['%s.%s' % (ref, pad.number)] = nm
    return out


def check_netlist_consistency():
    base = os.path.join(F.OUT, 'kicad')
    sch, n_wire = _sch_netlist(os.path.join(base, '弱电板V1.kicad_sch'))
    pcb = _pcb_netlist(os.path.join(base, '弱电板V1.kicad_pcb'))
    want = {'%s.%s' % (ref, name): net for (ref, name, x, y, p, net) in F.PADS}
    # 连通焊盘（有网络）才参与比对；mount 孔无网络、蓝丸未用脚等为 None
    diffs = []
    keys = sorted(set(want) | set(sch) | set(pcb))
    for k in keys:
        w = want.get(k, None)
        s_ = sch.get(k, None)
        p_ = pcb.get(k, None)
        # 原理图里没有的（例如安装孔 NPTH）不比较
        if k in sch and s_ != w:
            diffs.append('%s: 原理图=%s PCB=%s board.py=%s' % (k, s_, p_, w))
        if k in pcb and p_ != w:
            diffs.append('%s: PCB=%s board.py=%s' % (k, p_, w))
        if k in want and w and k not in pcb:
            diffs.append('%s: PCB 里找不到该焊盘' % k)
        if k in want and w and k not in sch:
            diffs.append('%s: 原理图里找不到该引脚' % k)
    n_net_pads = len([1 for k, v in want.items() if v])
    return diffs, len(sch), len(pcb), n_wire, n_net_pads


def main():
    r, failed = F.router_main()
    if failed:
        print('布线失败:', failed)
        return 1
    for k, t in enumerate(r.tracks):
        t['id'] = k
    errs = F.verify(F.PADS, r.tracks, r.vias)
    print('DRC 违规数:', len(errs))
    for e in errs[:10]:
        print('  ', e)

    pours = getattr(B, 'POURS', [])
    img = build_bottom(F.PADS, r.tracks, r.vias, pours)
    img.save(os.path.join(F.RENDER_DIR, 'bottom_pour.png'))

    pads = F.PADS
    def check_net(net):
        ps = [(ref, name, x, y) for (ref, name, x, y, p, n) in pads if n == net]
        if not ps:
            return 0, []
        sx, sy = [int(round(v)) for v in P(ps[0][2], ps[0][3])]
        if img.getpixel((sx, sy)) == 0:
            return -1, [ps[0][0] + '.' + ps[0][1]]
        ImageDraw.floodfill(img, (sx, sy), 128)
        miss = [ref + '.' + name for (ref, name, x, y) in ps
                if img.getpixel((int(round(P(x, y)[0])), int(round(P(x, y)[1])))) != 128]
        return len(ps), miss

    n_ag, miss_ag = check_net('AGND')
    print('AGND 焊盘 %d 个，未连: %s' % (n_ag, miss_ag if miss_ag else '无'))
    # 重新生成图（上一步被 floodfill 改成 128），再检查 DGND
    img2 = build_bottom(F.PADS, r.tracks, r.vias, pours)
    pads2 = [(ref, name, x, y) for (ref, name, x, y, p, n) in pads if n == 'DGND']
    sx, sy = [int(round(v)) for v in P(pads2[0][2], pads2[0][3])]
    ImageDraw.floodfill(img2, (sx, sy), 128)
    miss_dg = [ref + '.' + name for (ref, name, x, y) in pads2
               if img2.getpixel((int(round(P(x, y)[0])), int(round(P(x, y)[1])))) != 128]
    print('DGND 焊盘 %d 个，未连: %s' % (len(pads2), miss_dg if miss_dg else '无'))

    # AGND 与 DGND 是否通过铺铜互相连通（应"不连通"，只在 P_LINK 单点）
    cross = [ref + '.' + name for (ref, name, x, y) in pads2
             if img.getpixel((int(round(P(x, y)[0])), int(round(P(x, y)[1])))) == 128]
    print('AGND 铺铜是否碰到 DGND 焊盘:', cross if cross else '无（正确，两块地分离）')

    # Gerber 解析
    try:
        from pygerber.gerberx3.api.v2 import GerberFile
        ok = fail = 0
        for p in sorted(glob.glob(os.path.join(F.GERBER_DIR, '*.G*'))):
            try:
                GerberFile.from_file(p).parse()
                ok += 1
            except Exception as e:
                fail += 1
                print('  Gerber FAIL', os.path.basename(p), str(e)[:100])
        print('Gerber 解析: %d 通过 / %d 失败' % (ok, fail))
    except ImportError:
        print('pygerber 未安装，跳过')

    # ---- V1.1 新增：孔到孔 / 铜到板框（倒角多边形）/ 原理图网表==PCB 网表 ----
    print('\n=== V1.1 新增检查 ===')
    (hgap, ha, hb), nholes = check_hole_to_hole(F.PADS, r.vias)
    ok_hole = hgap >= B.HOLE_CLEAR - 1e-6
    print('孔到孔: 最小 %.3f mm (%s ↔ %s)  要求 ≥ %.2f  %s'
          % (hgap, ha, hb, B.HOLE_CLEAR, 'OK' if ok_hole else 'FAIL'))
    ed, elabel = check_copper_to_edge(F.PADS, r.tracks, r.vias)
    ok_edge = ed >= B.EDGE_CU_CLEAR - 1e-6
    print('铜到板框（3mm 倒角多边形）: 最小 %.3f mm (%s)  要求 ≥ %.2f  %s'
          % (ed, elabel, B.EDGE_CU_CLEAR, 'OK' if ok_edge else 'FAIL'))
    try:
        diffs, n_sch, n_pcb, n_wire, n_net = check_netlist_consistency()
        ok_net = not diffs
        print('网表一致: 原理图引脚 %d / PCB 焊盘 %d / 有网络焊盘 %d / 连线 %d  差异 %d  %s'
              % (n_sch, n_pcb, n_net, n_wire, len(diffs), 'OK' if ok_net else 'FAIL'))
        for d in diffs[:10]:
            print('   ', d)
    except Exception as e:
        ok_net = False
        print('网表一致: 检查异常:', repr(e))
    ok_all = ok_hole and ok_edge and ok_net and (len(errs) == 0)
    print('V1.1 三项 + DRC:', '全部通过 ✅' if ok_all else '存在失败 ❌')

    # 网络-焊盘对照
    print('\n=== 网络 → 焊盘 ===')
    for net in B.NETS:
        print('  %-6s %s' % (net, ', '.join(B.NETS[net])))
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
