# -*- coding: utf-8 -*-
"""弱电板 KiCad 工程自检：kiutils 解析 + 逐项数据一致性比对"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board as B
import pcb_fab as F
from gen_kicad import BP_L, BP_R  # 引脚名表

from kiutils.board import Board
from kiutils.schematic import Schematic
from kiutils.utils import sexpr as sx

BP_L_NAMES, BP_R_NAMES = BP_L, BP_R

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kicad'))
ok = True


def check(cond, msg):
    global ok
    print(('  OK  ' if cond else '  FAIL ') + msg)
    if not cond:
        ok = False


# ---- PCB ----
pcb_text = open(os.path.join(BASE, '弱电板V1.kicad_pcb'), encoding='utf-8').read()
board = Board.from_sexpr(sx.parse_sexp(pcb_text))
print('PCB 解析通过: footprints=%d traceItems=%d nets=%d zones=%d'
      % (len(board.footprints), len(board.traceItems), len(board.nets), len(board.zones)))
check(len(board.footprints) == 30, 'footprint=30')
r, failed = F.router_main()
n_seg = sum(len(t['pts']) - 1 for t in r.tracks)
segs = [x for x in board.traceItems if x.__class__.__name__ == 'Segment']
vias = [x for x in board.traceItems if x.__class__.__name__ == 'Via']
check(len(segs) == n_seg, 'segment=%d (期望 %d)' % (len(segs), n_seg))
check(len(vias) == len(r.vias), 'via=%d' % len(vias))
check(len(board.nets) == len(B.NETS) + 1, 'net 表 %d 项' % len(board.nets))
check(len(board.zones) == 3, 'zone=3 (AGND 1 + DGND 2)')

# 逐焊盘网络比对
def fp_ref(fp):
    for g in fp.graphicItems or []:
        if g.__class__.__name__ == 'FpText' and g.type == 'reference':
            return g.text
    return '?'

mismatch = 0
for fp in board.footprints:
    ref = fp_ref(fp)
    for pad in fp.pads:
        want = B.pad_net(ref, pad.number) or ''
        got = '' if pad.net is None else pad.net.name
        if want != got:
            mismatch += 1
            if mismatch <= 10:
                print('    net 不一致: %s.%s want=%s got=%s' % (ref, pad.number, want, got))
check(mismatch == 0, '逐焊盘网络比对 0 不一致 (实际 %d)' % mismatch)

# 蓝丸排母 40 脚顺序与位置（L 排 dy=0 / R 排 dy=17.78，脚距 2.54）
bp = [fp for fp in board.footprints if fp_ref(fp) == 'U0'][0]
nums = {pad.number: pad for pad in bp.pads}
want = ['L%d' % i for i in range(1, 21)] + ['R%d' % i for i in range(1, 21)]
check(set(nums) == set(want), '蓝丸 40 脚齐全')
pos_ok = True
for i in range(20):
    lp = nums['L%d' % (i + 1)]
    rp = nums['R%d' % (i + 1)]
    if abs(lp.position.X - i * 2.54) > 1e-3 or abs(rp.position.X - i * 2.54) > 1e-3:
        pos_ok = False
    if abs(lp.position.Y) > 1e-3 or abs(rp.position.Y - (-17.78)) > 1e-3:
        pos_ok = False
check(pos_ok, 'L 排 Y=0 / R 排 Y=-17.78 / 针距 2.54 正确')
print('  左排 1~20:', ' '.join(BP_L_NAMES))
print('  右排 1~20:', ' '.join(BP_R_NAMES))
# 引脚名丝印（fp_text user）
pin_texts = [g.text for g in (bp.graphicItems or []) if g.__class__.__name__ == 'FpText' and g.type == 'user']
print('  蓝丸引脚名丝印数: %d (期望 40)' % len(pin_texts))
check(len(pin_texts) == 40, '40 个引脚名丝印')

# ---- SCH ----
sch_text = open(os.path.join(BASE, '弱电板V1.kicad_sch'), encoding='utf-8').read()
sch = Schematic.from_sexpr(sx.parse_sexp(sch_text))
n_wires = len([g for g in (sch.graphicalItems or []) if g.__class__.__name__ == 'Connection'])
n_nc = len(getattr(sch, 'noConnects', []) or [])
print('SCH 解析通过: symbols=%d wires=%d labels=%d no_connect=%d libSymbols=%d'
      % (len(sch.schematicSymbols), n_wires, len(sch.labels), n_nc, len(sch.libSymbols)))
refs = sorted(p.properties[0].value for p in sch.schematicSymbols
              if p.properties and not p.properties[0].value.startswith('#'))
print('  元件位号:', ' '.join(refs))
want_refs = sorted(p['ref'] for p in B.PARTS if p['fp'] != 'mount')
check(refs == want_refs, '位号与 board.py 一致')
# V1.1：去掉 GND/+PWR 两个电源符号（改用网络标签），lib_symbols 15 → 13
check(len(sch.libSymbols) == 13, 'lib_symbols=13 (V1.1 去掉 GND/+PWR 电源符号)')

print()
print('总结果:', '全部通过 ✅' if ok else '存在失败 ❌')
sys.exit(0 if ok else 1)
