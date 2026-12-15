# -*- coding: utf-8 -*-
"""
弱电（低压）板 V1 · KiCad 7 工程生成器
数据只来自 board.py / pcb_fab.py（已定稿产物），本脚本只读不改。

产出：01_hardware/pcb_lv/kicad/ 弱电板V1.kicad_{sch,pcb,pro}
      弱电板V1_KiCad导入包.zip（内部 ASCII 文件名 LVboard_V1/...）
      导入嘉立创EDA说明.md
"""
import os
import sys
import json
import uuid
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import board as B          # noqa: E402
import pcb_fab as F        # noqa: E402

PROJECT = '弱电板V1'
OUTDIR = os.path.abspath(os.path.join(HERE, '..', 'kicad'))
BW = B.BOARD['w']
BH = B.BOARD['h']

_NS = uuid.UUID('7c3e5a91-2b4d-4f6a-9c8d-1e2f3a4b5c6d')


def uid(*parts):
    return str(uuid.uuid5(_NS, '|'.join(str(p) for p in parts)))


def U(*parts):
    return S(uid(*parts))


ROOT_UUID = uid('sheet', PROJECT)


class Sym(str):
    pass


def S(s):
    return Sym(s)


def _is_atom(x):
    return isinstance(x, (Sym, str, int, float, bool))


def _num(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, int):
        return str(v)
    f = float(v)
    if abs(f - round(f)) < 1e-9:
        return str(int(round(f)))
    s = ('%.6f' % f).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def _scalar(x):
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, bool):
        return 'true' if x else 'false'
    if isinstance(x, (int, float)):
        return _num(x)
    if isinstance(x, str):
        return '"' + x.replace('\\', '\\\\').replace('"', '\\"') + '"'
    raise TypeError('bad atom: %r' % (x,))


def sexp(node, level=0):
    if _is_atom(node):
        return _scalar(node)
    if not isinstance(node, (list, tuple)) or not node:
        raise TypeError('bad node: %r' % (node,))
    head = sexp(node[0], level)
    rest = node[1:]
    if not rest:
        return '(' + head + ')'
    if any(isinstance(c, (list, tuple)) for c in rest):
        ind = '  ' * (level + 1)
        body = ('\n' + ind).join(sexp(c, level + 1) for c in rest)
        return '(' + head + '\n' + ind + body + '\n' + '  ' * level + ')'
    flat = ' '.join(sexp(c, level + 1) for c in rest)
    if len(flat) + len(head) + 3 <= 120:
        return '(' + head + ' ' + flat + ')'
    ind = '  ' * (level + 1)
    body = ('\n' + ind).join(sexp(c, level + 1) for c in rest)
    return '(' + head + '\n' + ind + body + '\n' + '  ' * level + ')'


def pt(x, y):
    return round(x, 4), round(BH - y, 4)


# ---------------------------------------------------------------- PCB 网络
NET_NAMES = [''] + list(B.NETS.keys())
NETNUM = {name: i for i, name in enumerate(NET_NAMES)}
NETNUM[''] = 0

_LAYER_STACK = [
    (0, 'F.Cu', 'signal', None),
    (31, 'B.Cu', 'signal', None),
    (36, 'B.SilkS', 'user', 'B.Silkscreen'),
    (37, 'F.SilkS', 'user', 'F.Silkscreen'),
    (38, 'B.Mask', 'user', None),
    (39, 'F.Mask', 'user', None),
    (44, 'Edge.Cuts', 'user', None),
    (45, 'Margin', 'user', None),
]


def layers_node():
    out = [S('layers')]
    for num, name, kind, uname in _LAYER_STACK:
        out.append([num, name, S(kind)] if uname is None else [num, name, S(kind), uname])
    return out


def _stroke(w=0.15, typ='solid'):
    return [S('stroke'), [S('width'), w], [S('type'), S(typ)]]


def _fp_text(kind, text, lx, ly, layer, ts, size=1.0, thickness=0.15, hide=False):
    eff = [S('effects'), [S('font'), [S('size'), size, size], [S('thickness'), thickness]]]
    if hide:
        eff.append(S('hide'))
    return [S('fp_text'), S(kind), text, [S('at'), lx, ly], [S('layer'), layer], eff,
            [S('tstamp'), ts]]


def _pad(pad_name, pad, ts):
    lx, ly = pad.get('_lx'), pad.get('_ly')
    drill = pad['drill']
    if pad.get('npth'):
        return [S('pad'), pad_name, S('np_thru_hole'), S('circle'),
                [S('at'), lx, ly], [S('size'), drill, drill], [S('drill'), drill],
                [S('layers'), '*.Cu', '*.Mask'], [S('tstamp'), ts]]
    pw, ph = pad['pw'], pad['ph']
    net = pad.get('_net') or ''
    node = [S('pad'), pad_name, S('thru_hole'), S('circle'),
            [S('at'), lx, ly], [S('size'), pw, ph], [S('drill'), drill],
            [S('layers'), '*.Cu', '*.Mask']]
    if net:
        node.append([S('net'), NETNUM[net], net])
    node.append([S('tstamp'), ts])
    return node


# 蓝丸排母 40 脚引脚名（供封装丝印与原理图符号共用）
BP_L = ['PB12', 'PB13', 'PB14', 'PB15', 'PA8', 'PA9', 'PA10', 'PA11', 'PA12', 'PA15',
        'PB3', 'PB4', 'PB5', 'PB6', 'PB7', 'PB8', 'PB9', '5V', 'GND', '3V3']
BP_R = ['GND', 'GND', '3V3', 'NRST', 'PB11', 'PB10', 'PB1', 'PB0', 'PA7', 'PA6',
        'PA5', 'PA4', 'PA3', 'PA2', 'PA1', 'PA0', 'PC15', 'PC14', 'PC13', 'VBAT']


def pcb_footprint(part):
    ref = part['ref']
    fp = B.FP[part['fp']]
    px, py = pt(part['x'], part['y'])
    node = [S('footprint'), 'LV_V1:' + part['fp'],
            [S('layer'), 'F.Cu'],
            [S('tstamp'), U('fp', ref)],
            [S('at'), px, py],
            [S('attr'), S('through_hole')]]
    rx, ry = B.rot_xy(fp['ref_off'][0], fp['ref_off'][1], part['rot'])
    node.append(_fp_text('reference', ref, rx, -ry, 'F.SilkS', U('fptext', ref, 'ref')))
    vx, vy = B.rot_xy(fp['val_off'][0], fp['val_off'][1], part['rot'])
    node.append(_fp_text('value', part['val'], vx, -vy, 'F.Fab', U('fptext', ref, 'val')))
    bx1, by1, bx2, by2 = fp['body']
    corners = []
    for (cx, cy) in [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2)]:
        ox, oy = B.rot_xy(cx, cy, part['rot'])
        corners.append((round(ox, 4), round(-oy, 4)))
    for i in range(4):
        a = corners[i]
        b = corners[(i + 1) % 4]
        node.append([S('fp_line'), [S('start'), a[0], a[1]], [S('end'), b[0], b[1]],
                     _stroke(0.15), [S('layer'), 'F.SilkS'], [S('tstamp'), U('fpline', ref, i)]])
    # 蓝丸排母：每针标引脚名丝印
    if part['fp'] == 'bp2x20':
        for i in range(20):
            nm = BP_L[i]
            node.append(_fp_text('user', nm, i * 2.54, -2.2, 'F.SilkS',
                                 U('pinname', ref, 'L', i), size=0.55, thickness=0.12))
            node.append(_fp_text('user', BP_R[i], i * 2.54, 17.78 + 2.2, 'F.SilkS',
                                 U('pinname', ref, 'R', i), size=0.55, thickness=0.12))
    for name, x, y, pad in B.part_pads(part):
        ox, oy = B.rot_xy(pad['dx'], pad['dy'], part['rot'])
        local = dict(pad)
        local['_lx'] = round(ox, 4)
        local['_ly'] = round(-oy, 4)
        local['_net'] = B.pad_net(ref, name)
        node.append(_pad(name, local, U('pad', ref, name)))
    return node


def build_kicad_pcb(tracks, vias):
    root = [S('kicad_pcb'),
            [S('version'), 20221018],
            [S('generator'), S('pcbnew')],
            [S('general'), [S('thickness'), B.BOARD['thickness']]],
            [S('paper'), 'A4'],
            layers_node(),
            [S('setup'), [S('pad_to_mask_clearance'), 0]]]
    for i, name in enumerate(NET_NAMES):
        root.append([S('net'), i, name])
    for part in B.PARTS:
        root.append(pcb_footprint(part))
    outline = [pt(x, y) for (x, y) in F.board_outline_pts(0.0)]
    for i in range(len(outline)):
        a = outline[i]
        b = outline[(i + 1) % len(outline)]
        root.append([S('gr_line'), [S('start'), a[0], a[1]], [S('end'), b[0], b[1]],
                     _stroke(0.1, 'solid'), [S('layer'), 'Edge.Cuts'], [S('tstamp'), U('edge', i)]])
    # 丝印文字与丝印线（AGND/DGND 分区虚线、极性标记等，来自 board.py）
    for (text, x, y, size, rot) in B.SILK_TEXT:
        px, py = pt(x, y)
        root.append([S('gr_text'), text, [S('at'), px, py],
                     [S('layer'), 'F.SilkS'],
                     [S('effects'), [S('font'), [S('size'), size, size], [S('thickness'), 0.15]]],
                     [S('tstamp'), U('silktext', text, x, y)]])
    for i, (a, b) in enumerate(B.SILK_LINES):
        ax, ay = pt(*a)
        bx, by = pt(*b)
        root.append([S('gr_line'), [S('start'), ax, ay], [S('end'), bx, by],
                     _stroke(0.15, 'solid'), [S('layer'), 'F.SilkS'],
                     [S('tstamp'), U('silkline', i)]])
    # 走线（含 45° 倒角折线，逐段拆 segment）
    n_seg = 0
    for ti, t in enumerate(tracks):
        layer = 'F.Cu' if t['layer'] == 0 else 'B.Cu'
        pts = t['pts']
        for si in range(len(pts) - 1):
            a = pt(*pts[si])
            b = pt(*pts[si + 1])
            root.append([S('segment'), [S('start'), a[0], a[1]], [S('end'), b[0], b[1]],
                         [S('width'), t['w']], [S('layer'), layer],
                         [S('net'), NETNUM[t['net']]], [S('tstamp'), U('seg', ti, si)]])
            n_seg += 1
    for vi, v in enumerate(vias):
        p = pt(v['x'], v['y'])
        root.append([S('via'), [S('at'), p[0], p[1]],
                     [S('size'), B.VIA_PAD], [S('drill'), B.VIA_DRILL],
                     [S('layers'), 'F.Cu', 'B.Cu'],
                     [S('net'), NETNUM[v['net']]], [S('tstamp'), U('via', vi)]])
    # 底层分区铺铜：AGND 1 块 + DGND 2 块（与 board.py POURS 一致）
    zi = 0
    for pz in B.POURS:
        for poly in pz['polys']:
            zpts = [pt(x, y) for (x, y) in poly]
            root.append([S('zone'),
                         [S('net'), NETNUM[pz['net']]], [S('net_name'), pz['net']],
                         [S('layer'), 'B.Cu'],
                         [S('tstamp'), U('zone', zi)],
                         [S('hatch'), S('edge'), 0.508],
                         [S('connect_pads'), [S('clearance'), B.CLEARANCE]],
                         [S('min_thickness'), 0.254],
                         [S('fill'), S('yes'),
                          [S('thermal_gap'), 0.508], [S('thermal_bridge_width'), 0.508]],
                         [S('polygon'), [S('pts')] + [[S('xy'), x, y] for (x, y) in zpts]]])
            zi += 1
    return root, n_seg


# ---------------------------------------------------------------- 原理图
PIN_FONT = lambda: [S('effects'), [S('font'), [S('size'), 1.27, 1.27]]]


def _pin(kind, style, x, y, angle, length, name, number):
    return [S('pin'), S(kind), S(style), [S('at'), x, y, angle], [S('length'), length],
            [S('name'), name, PIN_FONT()],
            [S('number'), number, PIN_FONT()]]


def _poly(pts, width=0.254, fill='none'):
    return [S('polyline'), [S('pts')] + [[S('xy'), x, y] for (x, y) in pts],
            [S('stroke'), [S('width'), width], [S('type'), S('default')]],
            [S('fill'), [S('type'), S(fill)]]]


def _rect(x1, y1, x2, y2, width=0.254, fill='none'):
    return [S('rectangle'), [S('start'), x1, y1], [S('end'), x2, y2],
            [S('stroke'), [S('width'), width], [S('type'), S('default')]],
            [S('fill'), [S('type'), S(fill)]]]


def _circle(cx, cy, r, width=0.254, fill='none'):
    return [S('circle'), [S('center'), cx, cy], [S('radius'), r],
            [S('stroke'), [S('width'), width], [S('type'), S('default')]],
            [S('fill'), [S('type'), S(fill)]]]


def _prop(name, value, x, y, angle=0, hide=False, justify=None):
    eff = [S('effects'), [S('font'), [S('size'), 1.27, 1.27]]]
    if justify:
        eff.append([S('justify'), S(justify)])
    if hide:
        eff.append(S('hide'))
    return [S('property'), name, value, [S('at'), x, y, angle], eff]


def lib_symbols():
    lib = [S('lib_symbols')]

    lib.append([S('symbol'), 'LV_V1:R',
                [S('pin_numbers'), S('hide')], [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'R', 2.032, 0, 90),
                _prop('Value', 'R', 0, 0, 90),
                _prop('Footprint', '', -1.778, 0, 90, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'R_0_1', _rect(-1.016, -2.54, 1.016, 2.54)],
                [S('symbol'), 'R_1_1',
                 _pin('passive', 'line', 0, 3.81, 270, 1.27, '~', '1'),
                 _pin('passive', 'line', 0, -3.81, 90, 1.27, '~', '2')]])

    lib.append([S('symbol'), 'LV_V1:C',
                [S('pin_numbers'), S('hide')], [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'C', 2.032, 0, 90),
                _prop('Value', 'C', 0, 0, 90),
                _prop('Footprint', '', -1.778, 0, 90, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'C_0_1',
                 _poly([(-1.524, 0.508), (1.524, 0.508)]),
                 _poly([(-1.524, -0.508), (1.524, -0.508)])],
                [S('symbol'), 'C_1_1',
                 _pin('passive', 'line', 0, 3.81, 270, 3.302, '~', '1'),
                 _pin('passive', 'line', 0, -3.81, 90, 3.302, '~', '2')]])

    # 电解电容（有极性）：1=+，2=−
    lib.append([S('symbol'), 'LV_V1:CP',
                [S('pin_numbers'), S('hide')], [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'C', 2.032, 0, 90),
                _prop('Value', 'CP', 0, 0, 90),
                _prop('Footprint', '', -1.778, 0, 90, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CP_0_1',
                 _poly([(-1.524, 0.508), (-1.524, -0.508)]),
                 _poly([(1.524, 0.508), (1.524, -0.508), (1.016, -0.508), (1.016, -1.016), (2.032, -1.016), (2.032, 0), (1.016, 0), (1.016, 0.508)])],
                [S('symbol'), 'CP_1_1',
                 _pin('passive', 'line', 0, 3.81, 270, 3.302, '+', '1'),
                 _pin('passive', 'line', 0, -3.81, 90, 3.302, '~', '2')]])

    lib.append([S('symbol'), 'LV_V1:L',
                [S('pin_numbers'), S('hide')], [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'L', 2.032, 0, 90),
                _prop('Value', 'L', 0, 0, 90),
                _prop('Footprint', '', -1.778, 0, 90, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'L_0_1',
                 _poly([(-1.778, 0), (-1.397, 0), (-1.016, -0.889), (-0.254, 0.889), (0.508, -0.889), (1.27, 0.889), (1.778, 0)]),
                 _poly([(-1.778, 0.889), (-1.778, -0.889)]),
                 _poly([(1.778, 0.889), (1.778, -0.889)])],
                [S('symbol'), 'L_1_1',
                 _pin('passive', 'line', -3.81, 0, 0, 2.032, '~', '1'),
                 _pin('passive', 'line', 3.81, 0, 180, 2.032, '~', '2')]])

    lib.append([S('symbol'), 'LV_V1:D',
                [S('pin_names'), [S('offset'), 0.254]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'D', 0, 2.54, 0),
                _prop('Value', 'D', 0, -2.54, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'D_0_1',
                 _poly([(-1.27, 1.27), (-1.27, -1.27), (1.27, 0), (-1.27, 1.27)]),
                 _poly([(1.27, 1.27), (1.27, -1.27)]),
                 _poly([(1.27, 1.27), (0.762, 1.27)]),
                 _poly([(1.27, -1.27), (1.778, -1.27)])],
                [S('symbol'), 'D_1_1',
                 _pin('passive', 'line', -3.81, 0, 0, 2.54, 'A', 'A'),
                 _pin('passive', 'line', 3.81, 0, 180, 2.54, 'K', 'K')]])

    lib.append([S('symbol'), 'LV_V1:OPAMP8',
                [S('pin_names'), [S('offset'), 0.254]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'U', 0, 12.7, 0),
                _prop('Value', 'LM358', 0, -12.7, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'OPAMP8_0_1',
                 _rect(-7.62, 10.16, 7.62, -10.16, fill='background')],
                [S('symbol'), 'OPAMP8_1_1',
                 _pin('input', 'line', -10.16, 5.08, 0, 2.54, 'INA+', '3'),
                 _pin('input', 'line', -10.16, 2.54, 0, 2.54, 'INA-', '2'),
                 _pin('output', 'line', 10.16, 5.08, 180, 2.54, 'OUTA', '1'),
                 _pin('output', 'line', 10.16, 2.54, 180, 2.54, 'OUTB', '7'),
                 _pin('input', 'line', -10.16, -2.54, 0, 2.54, 'INB+', '5'),
                 _pin('input', 'line', -10.16, -5.08, 0, 2.54, 'INB-', '6'),
                 _pin('power_in', 'line', 0, 12.7, 270, 2.54, 'VDD', '8'),
                 _pin('power_in', 'line', 0, -12.7, 90, 2.54, 'GND', '4')]])

    lib.append([S('symbol'), 'LV_V1:LM2596',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'U', -7.62, 7.62, 0),
                _prop('Value', 'LM2596-5.0', 7.62, -7.62, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'LM2596_0_1', _rect(-6.35, 7.62, 6.35, -7.62, fill='background')],
                [S('symbol'), 'LM2596_1_1',
                 _pin('input', 'line', -8.89, 5.08, 0, 2.54, 'VIN', '1'),
                 _pin('output', 'line', -8.89, 2.54, 0, 2.54, 'OUT', '2'),
                 _pin('power_in', 'line', -8.89, 0, 0, 2.54, 'GND', '3'),
                 _pin('input', 'line', -8.89, -2.54, 0, 2.54, 'FB', '4'),
                 _pin('input', 'line', -8.89, -5.08, 0, 2.54, 'ON/OFF', '5')]])

    # 2 脚 / 3 脚 / 4 脚 / 10 脚连接器
    lib.append([S('symbol'), 'LV_V1:CONN2',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'J', 0, 5.08, 0),
                _prop('Value', 'CONN2', 0, -6.35, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CONN2_0_1', _rect(-2.54, 3.81, 2.54, -3.81, fill='background')],
                [S('symbol'), 'CONN2_1_1',
                 _pin('passive', 'line', -5.08, 1.27, 0, 2.54, 'Pin_1', '1'),
                 _pin('passive', 'line', -5.08, -1.27, 0, 2.54, 'Pin_2', '2')]])
    lib.append([S('symbol'), 'LV_V1:CONN3',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'J', 0, 6.35, 0),
                _prop('Value', 'CONN3', 0, -7.62, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CONN3_0_1', _rect(-2.54, 4.445, 2.54, -4.445, fill='background')],
                [S('symbol'), 'CONN3_1_1',
                 _pin('passive', 'line', -5.08, 2.54, 0, 2.54, 'Pin_1', '1'),
                 _pin('passive', 'line', -5.08, 0, 0, 2.54, 'Pin_2', '2'),
                 _pin('passive', 'line', -5.08, -2.54, 0, 2.54, 'Pin_3', '3')]])
    lib.append([S('symbol'), 'LV_V1:CONN4',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'J', 0, 6.35, 0),
                _prop('Value', 'CONN4', 0, -7.62, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CONN4_0_1', _rect(-2.54, 5.08, 2.54, -5.08, fill='background')],
                [S('symbol'), 'CONN4_1_1',
                 _pin('passive', 'line', -5.08, 3.81, 0, 2.54, 'Pin_1', '1'),
                 _pin('passive', 'line', -5.08, 1.27, 0, 2.54, 'Pin_2', '2'),
                 _pin('passive', 'line', -5.08, -1.27, 0, 2.54, 'Pin_3', '3'),
                 _pin('passive', 'line', -5.08, -3.81, 0, 2.54, 'Pin_4', '4')]])
    lib.append([S('symbol'), 'LV_V1:CONN10',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'J', 0, 13.97, 0),
                _prop('Value', 'CONN10', 0, -15.24, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CONN10_0_1', _rect(-2.54, 12.7, 2.54, -12.7, fill='background')],
                [S('symbol'), 'CONN10_1_1'] + [
                    _pin('passive', 'line', -5.08, 11.43 - k * 2.54, 0, 2.54, 'P%d' % (k + 1), str(k + 1))
                    for k in range(10)]])

    # 蓝丸 2×20 排母大符号（40 脚，左 L1~L20 / 右 R1~R20，脚名即信号名）
    bpl_pins = []
    for i in range(20):
        y = 24.13 - i * 2.54
        bpl_pins.append(_pin('passive', 'line', -15.24, y, 0, 2.54, BP_L[i], 'L%d' % (i + 1)))
        bpl_pins.append(_pin('passive', 'line', 15.24, y, 180, 2.54, BP_R[i], 'R%d' % (i + 1)))
    lib.append([S('symbol'), 'LV_V1:BPL40',
                [S('pin_names'), [S('offset'), 0.381]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'U', -19.05, 0, 0),
                _prop('Value', 'BLUE_PILL', 19.05, 0, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'BPL40_0_1', _rect(-12.7, 25.4, 12.7, -25.4, fill='background')],
                [S('symbol'), 'BPL40_1_1'] + bpl_pins])

    lib.append([S('symbol'), 'LV_V1:TP',
                [S('pin_numbers'), S('hide')], [S('pin_names'), [S('offset'), 0.254]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'TP', 2.54, 2.54, 0),
                _prop('Value', 'TP', 2.54, 0, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'TP_0_1', _circle(0, 2.54, 1.016)],
                [S('symbol'), 'TP_1_1',
                 _pin('passive', 'line', 0, 0, 90, 1.524, '1', '1')]])

    lib.append([S('symbol'), 'LV_V1:GND',
                [S('power')], [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', '#PWR', 0, -6.35, 0, hide=True),
                _prop('Value', 'GND', 0, -3.81, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'GND_0_1',
                 _poly([(0, 0), (0, -1.27)]),
                 _poly([(-1.27, -1.27), (1.27, -1.27)]),
                 _poly([(-0.762, -1.905), (0.762, -1.905)]),
                 _poly([(-0.254, -2.54), (0.254, -2.54)])],
                [S('symbol'), 'GND_1_1',
                 _pin('power_in', 'line', 0, 0, 270, 0, 'GND', '1')]])

    lib.append([S('symbol'), 'LV_V1:+PWR',
                [S('power')], [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', '#PWR', 0, 3.81, 0, hide=True),
                _prop('Value', 'V+', 0, 3.81, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), '+PWR_0_1',
                 _poly([(0, 0), (0, 1.27)]),
                 _poly([(-0.762, 1.27), (0, 2.54), (0.762, 1.27)])],
                [S('symbol'), '+PWR_1_1',
                 _pin('power_in', 'line', 0, 0, 90, 0, 'V+', '1')]])
    return lib


# fp -> (lib 名, [(焊盘号, 库内 x, 库内 y, 引出方向 dx, 引出方向 dy)])
SCH_PINS = {
    'R': ('LV_V1:R', [('1', 0, 3.81, 0, -1), ('2', 0, -3.81, 0, 1)]),
    'C': ('LV_V1:C', [('1', 0, 3.81, 0, -1), ('2', 0, -3.81, 0, 1)]),
    'CP': ('LV_V1:CP', [('1', 0, 3.81, 0, -1), ('2', 0, -3.81, 0, 1)]),
    'L': ('LV_V1:L', [('1', -3.81, 0, -1, 0), ('2', 3.81, 0, 1, 0)]),
    'D': ('LV_V1:D', [('A', -3.81, 0, -1, 0), ('K', 3.81, 0, 1, 0)]),
    'OPAMP8': ('LV_V1:OPAMP8', [
        ('3', -10.16, 5.08, -1, 0), ('2', -10.16, 2.54, -1, 0),
        ('5', -10.16, -2.54, -1, 0), ('6', -10.16, -5.08, -1, 0),
        ('1', 10.16, 5.08, 1, 0), ('7', 10.16, 2.54, 1, 0),
        ('8', 0, 12.7, 0, -1), ('4', 0, -12.7, 0, 1)]),
    'LM2596': ('LV_V1:LM2596', [
        ('1', -8.89, 5.08, -1, 0), ('2', -8.89, 2.54, -1, 0),
        ('3', -8.89, 0, -1, 0), ('4', -8.89, -2.54, -1, 0),
        ('5', -8.89, -5.08, -1, 0)]),
    'CONN2': ('LV_V1:CONN2', [('1', -5.08, 1.27, -1, 0), ('2', -5.08, -1.27, -1, 0)]),
    'CONN3': ('LV_V1:CONN3', [('1', -5.08, 2.54, -1, 0), ('2', -5.08, 0, -1, 0),
                              ('3', -5.08, -2.54, -1, 0)]),
    'CONN4': ('LV_V1:CONN4', [
        ('1', -5.08, 3.81, -1, 0), ('2', -5.08, 1.27, -1, 0),
        ('3', -5.08, -1.27, -1, 0), ('4', -5.08, -3.81, -1, 0)]),
    'CONN10': ('LV_V1:CONN10', [('1', -5.08, 11.43, -1, 0)] +
               [('%d' % (k + 1), -5.08, 11.43 - k * 2.54, -1, 0) for k in range(10)][0:]),
    'TP': ('LV_V1:TP', [('1', 0, 0, 0, 1)]),
}

# BPL40 引脚映射：40 脚
_BPL_PINS = []
for _i in range(20):
    _y = 24.13 - _i * 2.54
    _BPL_PINS.append(('L%d' % (_i + 1), -15.24, _y, -1, 0))
    _BPL_PINS.append(('R%d' % (_i + 1), 15.24, _y, 1, 0))
SCH_PINS['BPL40'] = ('LV_V1:BPL40', _BPL_PINS)

FP2SYM = {
    'term2': 'CONN2', 'hdr1x3': 'CONN3', 'hdr1x4': 'CONN4', 'hdr2x5f': 'CONN10',
    'axR': 'R', 'radC': 'C', 'elecC': 'CP', 'ind_th': 'L', 'do201': 'D',
    'dip8': 'OPAMP8', 'to220_5': 'LM2596', 'bp2x20': 'BPL40', 'testpad': 'TP',
    'mount': None,
}

STUB = 6.35

# 图面分区摆放：U0 独立一列，其余按功能分组
SCH_POS = {
    'U0': (44.0, 66.0),
    'J8': (108.0, 26.0), 'C1': (160.0, 26.0), 'U2': (212.0, 26.0),
    'L1': (264.0, 26.0), 'D9': (316.0, 26.0),
    'C2': (108.0, 62.0), 'TP1': (160.0, 62.0), 'TP2': (212.0, 62.0),
    'J5p': (108.0, 98.0), 'U1': (160.0, 98.0), 'R6': (212.0, 98.0),
    'R7': (264.0, 98.0), 'TP7': (316.0, 98.0),
    'C3': (108.0, 134.0), 'C4': (160.0, 134.0), 'P_LINK': (212.0, 134.0),
    'TP3': (264.0, 134.0), 'TP4': (316.0, 134.0),
    'OLED': (108.0, 170.0), 'J6': (160.0, 170.0), 'J7': (212.0, 170.0),
    'JP2': (264.0, 170.0), 'JP3': (316.0, 170.0),
    'TP5': (108.0, 206.0), 'TP6': (160.0, 206.0),
}


def _sym_instance(part):
    sym_key = FP2SYM[part['fp']]
    lib_name, pins = SCH_PINS[sym_key]
    X, Y = SCH_POS[part['ref']]
    node = [S('symbol'),
            [S('lib_id'), lib_name],
            [S('at'), X, Y, 0],
            [S('unit'), 1],
            [S('in_bom'), S('yes')], [S('on_board'), S('yes')], [S('dnp'), S('no')],
            [S('uuid'), U('sym', part['ref'])],
            _prop('Reference', part['ref'], X, Y - 12.7),
            _prop('Value', part['val'], X, Y + 12.7),
            _prop('Footprint', 'LV_V1:' + part['fp'], X, Y, hide=True),
            _prop('Datasheet', '~', X, Y, hide=True)]
    for (pnum, _lx, _ly, _sx, _sy) in pins:
        node.append([S('pin'), pnum, [S('uuid'), U('sympin', part['ref'], pnum)]])
    node.append([S('instances'),
                 [S('project'), PROJECT,
                  [S('path'), '/' + ROOT_UUID,
                   [S('reference'), part['ref']], [S('unit'), 1]]]])
    return node, lib_name, pins


def _power_instance(lib_name, value, ref, X, Y):
    return [S('symbol'),
            [S('lib_id'), lib_name],
            [S('at'), X, Y, 0],
            [S('unit'), 1],
            [S('in_bom'), S('yes')], [S('on_board'), S('yes')], [S('dnp'), S('no')],
            [S('uuid'), U('pwr', ref)],
            _prop('Reference', ref, X, Y + 2.54, hide=True),
            _prop('Value', value, X, Y - 2.54),
            _prop('Footprint', '', X, Y, hide=True),
            _prop('Datasheet', '~', X, Y, hide=True),
            [S('pin'), '1', [S('uuid'), U('pwrpin', ref)]],
            [S('instances'),
             [S('project'), PROJECT,
              [S('path'), '/' + ROOT_UUID,
               [S('reference'), ref], [S('unit'), 1]]]]]


def build_kicad_sch():
    root = [S('kicad_sch'),
            [S('version'), 20230121],
            [S('generator'), S('eeschema')],
            [S('uuid'), '"%s"' % ROOT_UUID],
            [S('paper'), 'A3'],
            [S('title_block'),
             [S('title'), '2026 电赛校赛 B 题 单相功率分析仪 - 弱电（低压）板 V1'],
             [S('date'), '2026-12-11'],
             [S('rev'), 'A'],
             [S('company'), '硬件组'],
             [S('comment'), 1, '蓝丸2x20排母 / LM2596-5.0 离散电源 / LM358 VBIAS 1.65V 跟随'],
             [S('comment'), 2, 'J5p 四路差分输入(2/4/6/8 接 VBIAS) / AGND-DGND 经 P_LINK 0R 单点'],
             [S('comment'), 3, '网络表与 board.py 完全一致']]]
    root.append(lib_symbols())

    wires, labels, symbols, noconn = [], [], [], []
    pwr_idx = 0
    for part in B.PARTS:
        if FP2SYM.get(part['fp']) is None:
            continue
        sym, lib_name, pins = _sym_instance(part)
        symbols.append(sym)
        X, Y = SCH_POS[part['ref']]
        for (pnum, lx, ly, sdir_x, sdir_y) in pins:
            ax = round(X + lx, 4)
            ay = round(Y - ly, 4)
            bx = round(ax + sdir_x * STUB, 4)
            by = round(ay + sdir_y * STUB, 4)
            net = B.pad_net(part['ref'], pnum)
            if net is None:
                # 显式不接：no_connect 直接落在引脚端
                noconn.append([S('no_connect'), [S('at'), ax, ay],
                               [S('uuid'), U('nc', part['ref'], pnum)]])
                continue
            wires.append([S('wire'),
                          [S('pts'), [S('xy'), ax, ay], [S('xy'), bx, by]],
                          [S('stroke'), [S('width'), 0], [S('type'), S('default')]],
                          [S('uuid'), U('wire', part['ref'], pnum)]])
            if net in ('AGND', 'DGND'):
                pwr_idx += 1
                symbols.append(_power_instance('LV_V1:GND', net, '#PWR%02d' % pwr_idx, bx, by))
            elif net in ('VIN', '5V', '3V3'):
                pwr_idx += 1
                symbols.append(_power_instance('LV_V1:+PWR', net, '#PWR%02d' % pwr_idx, bx, by))
            else:
                if sdir_x < 0:
                    ang, just = 180, 'left'
                elif sdir_x > 0:
                    ang, just = 0, 'left'
                elif sdir_y < 0:
                    ang, just = 90, 'left'
                else:
                    ang, just = 270, 'left'
                labels.append([S('label'), net,
                               [S('at'), bx, by, ang],
                               [S('effects'),
                                [S('font'), [S('size'), 1.27, 1.27]],
                                [S('justify'), S(just), S('bottom')]],
                               [S('uuid'), U('label', part['ref'], pnum)]])
    root.extend(wires)
    root.extend(labels)
    root.extend(noconn)
    root.extend(symbols)
    root.append([S('sheet_instances'), [S('path'), '/', [S('page'), '1']]])
    return root, len(wires), len(labels), len(noconn), pwr_idx


def kicad_pro():
    return {
        'board': {
            '3dviewports': [], 'layer_presets': [], 'viewports': [],
            'design_settings': {
                'defaults': {},
                'rules': {'min_clearance': 0.25, 'min_track_width': 0.2,
                          'min_via_diameter': 0.6, 'min_through_hole_diameter': 0.3},
                'track_widths': [0.0, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8],
                'via_dimensions': [{'diameter': B.VIA_PAD, 'drill': B.VIA_DRILL}],
            },
        },
        'boards': [],
        'cvpcb': {'equivalence_files': []},
        'erc': {'erc_exclusions': [], 'meta': {'version': 0},
                'rule_severities': {}, 'rule_severities_to_exclude': []},
        'libraries': {'pinned_footprint_libs': [], 'pinned_symbol_libs': []},
        'meta': {'filename': PROJECT + '.kicad_pro', 'version': 1},
        'net_settings': {
            'classes': [{'name': 'Default', 'clearance': 0.25,
                         'track_width': 0.3, 'via_diameter': B.VIA_PAD, 'via_drill': B.VIA_DRILL,
                         'wire_width': 6, 'bus_width': 12, 'line_style': 0,
                         'priority': 0, 'has_custom_track_width': False,
                         'has_custom_via_size': False}],
            'meta': {'version': 3},
        },
        'pcbnew': {'dialog': {}, 'last_paths': {}, 'page_layout_descr_file': ''},
        'schematic': {'legacy_lib_dir': '', 'legacy_lib_list': []},
        'sheets': [],
        'text_variables': {},
    }


README_IMPORT = '''# 弱电板 V1 · 导入嘉立创EDA专业版说明

本目录是 KiCad 7 工程（LVboard_V1.kicad_{sch,pcb,pro}）。

## 导入步骤
1. 打开 https://pro.lceda.cn/editor （专业版）
2. 文件 → 导入 → KiCad → 选 `弱电板V1_KiCad导入包.zip`（官方要求 zip 形式）
3. 解析后在工程列表打开

## 导入后必做
- **重建铺铜**：底层 AGND/DGND 两块铺铜是 zone(fill yes)，导入后需手动重建才显示填充
- **重设 DRC 规则**：间距 0.25mm / 线宽 0.3mm（电源 0.6mm）/ 过孔 0.4-0.8
- 自定义符号/封装会降级为普通件：焊盘、走线、网络都保留，符号↔封装关联可能要重新指定
- 蓝丸排母 40 脚引脚名（PB12...VBAT）以丝印/符号脚名为准；排距 17.78mm、针距 2.54mm

## 与 Gerber 的关系
打样仍用 `01_hardware/pcb_lv/Gerber_弱电板V1_嘉立创.zip`（已过 DRC/铺铜/解析自检）。
导入 EDA 仅用于查看/编辑，不要用 EDA 重导出的 Gerber 覆盖打样包。

## 直接打开（不经过嘉立创EDA）
安装免费 KiCad 7（https://www.kicad.org/download/）→ 双击 `LVboard_V1.kicad_pro`。
'''


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    r, failed = F.router_main()
    if failed:
        raise SystemExit('布线失败: %s' % failed)
    tracks, vias = r.tracks, r.vias

    pcb, n_seg = build_kicad_pcb(tracks, vias)
    pcb_path = os.path.join(OUTDIR, PROJECT + '.kicad_pcb')
    with open(pcb_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(sexp(pcb) + '\n')

    sch, n_wire, n_label, n_nc, n_pwr = build_kicad_sch()
    sch_path = os.path.join(OUTDIR, PROJECT + '.kicad_sch')
    with open(sch_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(sexp(sch) + '\n')

    pro_path = os.path.join(OUTDIR, PROJECT + '.kicad_pro')
    with open(pro_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(kicad_pro(), f, ensure_ascii=False, indent=2)
        f.write('\n')

    readme_path = os.path.join(OUTDIR, '导入嘉立创EDA说明.md')
    with open(readme_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(README_IMPORT)

    zip_path = os.path.join(OUTDIR, PROJECT + '_KiCad导入包.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(pcb_path, 'LVboard_V1/LVboard_V1.kicad_pcb')
        z.write(sch_path, 'LVboard_V1/LVboard_V1.kicad_sch')
        z.write(pro_path, 'LVboard_V1/LVboard_V1.kicad_pro')
        z.write(readme_path, 'LVboard_V1/README_import.md')

    print('生成完成:')
    for p in (pro_path, sch_path, pcb_path, readme_path, zip_path):
        print('  %-52s %8d bytes' % (p, os.path.getsize(p)))
    print('PCB: footprints=%d segments=%d vias=%d nets=%d zones=%d'
          % (len(B.PARTS), n_seg, len(vias), len(NET_NAMES), len(B.POURS)))
    print('SCH: wires=%d labels=%d no_connect=%d power=%d symbols=%d'
          % (n_wire, n_label, n_nc, n_pwr, len([p for p in B.PARTS if FP2SYM.get(p['fp'])])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
