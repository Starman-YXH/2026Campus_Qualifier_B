# -*- coding: utf-8 -*-
"""交付前自检：DRC / Gerber 解析 / 像素级铺铜+连通性 / 位号与网络统计"""
import os
import sys
import glob
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board as B
import pcb_fab as F
from PIL import Image, ImageDraw

GERBER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'gerber')
S = 0.05
BW, BH = B.BOARD['w'], B.BOARD['h']
W, H = int(BW / S) + 2, int(BH / S) + 2


def P(x, y):
    return (x / S, (BH - y) / S)


def main():
    ok_all = True
    print('=' * 78)
    print('自检 1/5：自动布线 + 连通性/间距 DRC')
    r, failed = F.router_main()
    for k, t in enumerate(r.tracks):
        t['id'] = k
    print('  布线失败网络:', failed if failed else '无')
    errs = F.verify(F.PADS, r.tracks, r.vias)
    print('  DRC 违规数:', len(errs))
    for e in errs[:10]:
        print('   ', e)
    ok_all &= (not failed) and (len(errs) == 0)
    print('  走线段数: %d，过孔数: %d' % (len(r.tracks), len(r.vias)))

    print('=' * 78)
    print('自检 2/5：独立 Gerber 解析器（pygerber）')
    try:
        from pygerber.gerberx3.api.v2 import GerberFile
        files = sorted(glob.glob(os.path.join(GERBER, 'Gerber_*')))
        bad = []
        for p in files:
            try:
                GerberFile.from_file(p).parse()
                print('  OK   %s' % os.path.basename(p))
            except Exception as e:
                bad.append((p, str(e)[:100]))
                print('  FAIL %s : %s' % (os.path.basename(p), str(e)[:100]))
        print('  Gerber 解析: %d 通过 / %d 失败' % (len(files) - len(bad), len(bad)))
        ok_all &= not bad
    except ImportError:
        print('  pygerber 未安装，跳过')

    print('=' * 78)
    print('自检 3/5：像素级底层铺铜（GND）检查')
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)
    d.polygon([P(x, y) for (x, y) in F.board_outline_pts(0.6)], fill=255)
    pads = F.PADS
    # 挖空：非 GND 焊盘、NPTH 孔、过孔、底层走线
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            rr = (p['drill'] / 2 + 0.6) / S
            cx, cy = P(x, y)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
            continue
        if net == 'GND':
            continue
        rr = (p['pw'] / 2 + B.CLEARANCE) / S
        cx, cy = P(x, y)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
    for v in r.vias:
        rr = (B.VIA_PAD / 2 + B.CLEARANCE) / S
        cx, cy = P(v['x'], v['y'])
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
    for t in r.tracks:
        if t['layer'] != 1:
            continue
        d.line([P(x, y) for (x, y) in t['pts']], fill=0,
               width=max(1, int(round((t['w'] + 2 * B.CLEARANCE) / S))), joint='curve')
    # 重新画铜
    for (ref, name, x, y, p, net) in pads:
        if p.get('npth'):
            continue
        rr = (p['pw'] / 2) / S
        cx, cy = P(x, y)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
    for v in r.vias:
        rr = (B.VIA_PAD / 2) / S
        cx, cy = P(v['x'], v['y'])
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
    for t in r.tracks:
        if t['layer'] != 1:
            continue
        d.line([P(x, y) for (x, y) in t['pts']], fill=255,
               width=max(1, int(round(t['w'] / S))), joint='curve')
    gnd = [(ref, name, x, y) for (ref, name, x, y, p, net) in pads if net == 'GND']
    sx, sy = P(gnd[0][2], gnd[0][3])
    ImageDraw.floodfill(img, (int(round(sx)), int(round(sy))), 128)
    miss = [a + '.' + b for (a, b, x, y) in gnd
            if img.getpixel((int(round(P(x, y)[0])), int(round(P(x, y)[1])))) != 128]
    print('  GND 焊盘 %d 个，未连到铺铜: %s' % (len(gnd), miss if miss else '无'))
    shorts = [a + '.' + b for (a, b, x, y, p, net) in pads
              if not p.get('npth') and net not in ('GND', None)
              and img.getpixel((int(round(P(x, y)[0])), int(round(P(x, y)[1])))) == 128]
    print('  铺铜短路到非 GND 焊盘: %s' % (shorts if shorts else '无'))
    ok_all &= (not miss) and (not shorts)
    img.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'render',
                          'bottom_pour_check.png'))

    print('=' * 78)
    print('自检 4/5：像素级双层网络连通检查（F+B 合并，焊盘+走线+过孔）')
    bad_nets = []
    for net in B.NETS:
        if net == 'GND':
            continue
        img = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(img)
        mine = [(ref, name, x, y, p) for (ref, name, x, y, p, n) in pads if n == net]
        for (ref, name, x, y, p) in mine:
            rr = (p['pw'] / 2) / S
            cx, cy = P(x, y)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
        for t in r.tracks:
            if t['net'] != net:
                continue
            d.line([P(x, y) for (x, y) in t['pts']], fill=255,
                   width=max(1, int(round(t['w'] / S))), joint='curve')
        for v in r.vias:
            if v['net'] != net:
                continue
            rr = (B.VIA_PAD / 2) / S
            cx, cy = P(v['x'], v['y'])
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
        ref0 = mine[0]
        sx, sy = P(ref0[2], ref0[3])
        ImageDraw.floodfill(img, (int(round(sx)), int(round(sy))), 128)
        miss = [a + '.' + b for (a, b, x, y, p) in mine
                if img.getpixel((int(round(P(x, y)[0])), int(round(P(x, y)[1])))) != 128]
        flag = 'OK' if not miss else '断开:' + ','.join(miss)
        print('  %-8s 焊盘 %d  %s' % (net, len(mine), flag))
        if miss:
            bad_nets.append(net)
    ok_all &= not bad_nets

    print('=' * 78)
    print('自检 5/5：位号 / 网络 / 焊盘统计（对照用户清单）')
    parts = [p for p in B.PARTS if p['fp'] != 'mount']
    holes = [p for p in B.PARTS if p['fp'] == 'mount']
    print('  元件位号 %d 个: %s' % (len(parts), ' '.join(p['ref'] for p in parts)))
    print('  安装孔 %d 个: %s' % (len(holes), ' '.join(p['ref'] for p in holes)))
    expect = ['J1', 'J2', 'J3', 'C104', 'R1', 'RC', 'RD', 'RA', 'RB', 'T1', 'T2', 'U1', 'P1', 'P2']
    got = sorted(p['ref'] for p in parts)
    print('  与清单一致:', '是' if sorted(expect) == got else '否! %s' % got)
    ok_all &= sorted(expect) == got
    exp_nets = {
        'V_L': ['J1.2', 'C104.1'], 'V_F': ['C104.2', 'R1.1'],
        'V_PRI': ['R1.2', 'T1.IN1'], 'V_N': ['J1.1', 'T1.IN2'],
        'VSIG': ['T1.OUT1', 'RC.1', 'J3.4'], 'CT1': ['T2.OUT1', 'RD.1', 'J3.3'],
        'I_LOOP1': ['J2.1', 'P1.1'], 'I_LOOP2': ['J2.2', 'P2.1'],
        'BIAS': ['RA.2', 'RB.1', 'U1.3'], '3V3': ['J3.1', 'RA.1', 'U1.8'],
        'GND': ['T1.OUT2', 'RC.2', 'RD.2', 'RB.2', 'J3.2', 'U1.4', 'T2.OUT2'],
    }
    print('  网络数:', len(B.NETS), ' 与清单一致:',
          '是' if B.NETS == exp_nets else '否!')
    ok_all &= (B.NETS == exp_nets)
    print('  各网络焊盘数:')
    for net in B.NETS:
        print('    %-8s %d  %s' % (net, len(B.NETS[net]), ', '.join(B.NETS[net])))
    nc = [p['ref'] + '.' + n for p in B.PARTS for (n, x, y, pd) in B.part_pads(p)
          if not pd.get('npth') and B.pad_net(p['ref'], n) is None]
    print('  未接网络焊盘（应仅 U1 的 5 脚 + T2 的 NC1/NC2 = 7 个）:', ' '.join(nc))
    ok_all &= (len(nc) == 7)

    print('=' * 78)
    print('总结果:', '全部通过 ✅' if ok_all else '存在失败 ❌')
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
