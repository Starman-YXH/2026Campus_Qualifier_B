# -*- coding: utf-8 -*-
"""弱电板自检：分区铺铜连通性 + Gerber 独立解析 + 网络-焊盘对照"""
import os, glob, sys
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

    # 网络-焊盘对照
    print('\n=== 网络 → 焊盘 ===')
    for net in B.NETS:
        print('  %-6s %s' % (net, ', '.join(B.NETS[net])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
