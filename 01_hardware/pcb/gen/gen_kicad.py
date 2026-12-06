# -*- coding: utf-8 -*-
"""
生成 KiCad 7 工程（可直接用 KiCad 7 打开，也可被嘉立创EDA专业版通过
「文件 → 导入 → KiCad」导入）：

    01_hardware/pcb/kicad/前端板V1.kicad_pro
    01_hardware/pcb/kicad/前端板V1.kicad_sch
    01_hardware/pcb/kicad/前端板V1.kicad_pcb

所有设计数据（板框/封装/元件/网络表/布线/过孔）都直接复用
board.py 与 pcb_fab.py，不重新发明。

坐标系约定：
    board.py 使用「原点在左下角、y 向上」的板级坐标；
    KiCad PCB 使用 y 向下的文件坐标，二者通过 (x, y) -> (x, BH - y) 转换，
    因此 KiCad 里看到的板子与 Gerber 顶层视图方向一致。
    原理图坐标独立，仅用于排版。

许可证/来源：本脚本只读 board.py / pcb_fab.py，不修改它们。
"""
import os
import sys
import json
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import board as B          # noqa: E402
import pcb_fab as F        # noqa: E402

# ----------------------------------------------------------------- 基本参数
PROJECT = '前端板V1'
OUTDIR = os.path.abspath(os.path.join(HERE, '..', 'kicad'))
BW = B.BOARD['w']
BH = B.BOARD['h']

# 确定性 UUID：同一个设计每次生成结果一致，便于重复运行/版本比较
_NS = uuid.UUID('6b9a1f4e-2c3d-5e6f-8a90-1b2c3d4e5f60')


def uid(*parts):
    return str(uuid.uuid5(_NS, '|'.join(str(p) for p in parts)))


def U(*parts):
    """UUID 在 KiCad 文件里是不加引号的符号 token"""
    return S(uid(*parts))


ROOT_UUID = uid('sheet', PROJECT)

# 内嵌符号库名称（用于自检统计）
LIB_SYMBOL_NAMES = ['R', 'C', 'CT', 'OPAMP8', 'TRANSFORMER', 'CONN2', 'CONN4', 'LOOP', 'GND', '+3V3']

IMPORT_README = """# 在嘉立创EDA专业版里打开这套设计（KiCad 7 工程）

本目录是 **完整的 KiCad 7 工程**（原理图 + PCB + 工程文件），
可被嘉立创EDA专业版导入，也可用免费 KiCad 直接打开。

> 本工程与 `01_hardware/pcb/gen/board.py` 完全同源（14 个位号、11 个网络、100×70 mm）。
> 生产/打样仍以 `01_hardware/pcb/Gerber_前端板V1_嘉立创.zip` 为准，**不要**用导入后重新导出的 Gerber 覆盖它。

## 文件说明

| 文件 | 内容 |
| --- | --- |
| `FrontendV1.kicad_sch` | 原理图：14 个元件符号 + 7 个 GND/3V3 电源符号 + 网络标签 + 7 个 no_connect（U1 空脚 / T2 的 NC 脚） |
| `FrontendV1.kicad_pcb` | PCB：板框 100×70、18 个封装（14 位号 + 4 安装孔）、走线/过孔、底层 GND 铺铜区、12 个网络 |
| `FrontendV1.kicad_pro` | KiCad 工程文件 |
| `前端板V1_KiCad导入包.zip` | **导入嘉立创EDA用**（本目录，内含以上 3 个文件 + 本说明，内部 ASCII 文件名防乱码） |

## 方式 A：导入嘉立创EDA专业版（推荐）

官方文档：[导入 KiCad](https://prodocs.lceda.cn/cn/import-export/import-kicad/)（官方要求 **zip 压缩包**导入）

1. 打开 <https://pro.lceda.cn/editor>（网页版或桌面版），登录；
2. **文件 → 导入 → KiCad**；
3. 选择 `前端板V1_KiCad导入包.zip`，等待解析；
4. 在工程列表打开 → 原理图 / PCB。

导入后请检查 / 注意：

- 原理图：14 个位号、网络标签（V_L/V_F/V_PRI/V_N/VSIG/CT1/I_LOOP1/I_LOOP2/BIAS/3V3/GND）；
- PCB：板框 100×70 mm、18 个封装、走线与过孔、网络名；
- **自定义符号/封装会降级为"普通符号/普通封装"**：焊盘、钻孔、丝印、走线、网络都会保留，但符号↔封装关联可能需要重新指定一次；
- **底层 GND 是 zone**：导入后需在嘉立创EDA 里手动**重建铺铜**才显示填充；
- 标题栏/图框会换成嘉立创EDA 自己的；DRC 规则（0.25 mm 间距、0.30 mm 线宽、0.45/0.90 mm 过孔）需在嘉立创EDA 里重设；
- KiCad 7 文件（sch 20230121 / pcb 20221018）；若提示版本不支持，先用免费 KiCad 7.0.x 打开另存一次再导入。

## 方式 B：官方转换器 → `.eprj3`

<https://github.com/easyeda/kicad-to-easyeda-eprj3>，转换后得到 eprj3，在嘉立创EDA专业版里 **文件 → 打开**。

## 方式 C：免费 KiCad 直接打开（兼容性最好）

<https://www.kicad.org/download/> 安装后双击 `FrontendV1.kicad_pro`。

## 坐标系

本工程 PCB 采用板中心为原点的 KiCad 坐标；Gerber 包为左下角原点，属正常差异。
"""



# ----------------------------------------------------------------- S 表达式
class Sym(str):
    """输出时不加引号的符号 token（yes/no/hide/F.Cu/thru_hole ...）"""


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
    raise TypeError('bad s-expr atom: %r' % (x,))


def sexp(node, level=0):
    """把 list/Sym/str/数字 序列化为 KiCad 风格 S 表达式文本"""
    if _is_atom(node):
        return _scalar(node)
    if not isinstance(node, (list, tuple)) or not node:
        raise TypeError('bad s-expr node: %r' % (node,))
    head = sexp(node[0], level)
    rest = node[1:]
    if not rest:
        return '(' + head + ')'
    if any(isinstance(c, (list, tuple)) for c in rest):
        ind = '  ' * (level + 1)
        body = ('\n' + ind).join(sexp(c, level + 1) for c in rest)
        return '(' + head + '\n' + ind + body + '\n' + '  ' * level + ')'
    # 全为原子：一行输出
    flat = ' '.join(sexp(c, level + 1) for c in rest)
    if len(flat) + len(head) + 3 <= 120:
        return '(' + head + ' ' + flat + ')'
    ind = '  ' * (level + 1)
    body = ('\n' + ind).join(sexp(c, level + 1) for c in rest)
    return '(' + head + '\n' + ind + body + '\n' + '  ' * level + ')'


# ----------------------------------------------------------------- 坐标转换
def pt(x, y):
    """板级坐标（左下方原点，y 向上）-> KiCad PCB 文件坐标（y 向下）"""
    return round(x, 4), round(BH - y, 4)


def rot_off(dx, dy, rot):
    return B.rot_xy(dx, dy, rot)


# ----------------------------------------------------------------- PCB 网络
NET_NAMES = [''] + list(B.NETS.keys())        # 下标即 KiCad net 编号
NETNUM = {name: i for i, name in enumerate(NET_NAMES)}
NETNUM[''] = 0
GND_NUM = NETNUM['GND']

PCB_LAYERS = [
    [S('layers')],
]
_LAYER_STACK = [
    (0, 'F.Cu', 'signal', None),
    (31, 'B.Cu', 'signal', None),
    (32, 'B.Adhes', 'user', 'B.Adhesive'),
    (33, 'F.Adhes', 'user', 'F.Adhesive'),
    (34, 'B.Paste', 'user', None),
    (35, 'F.Paste', 'user', None),
    (36, 'B.SilkS', 'user', 'B.Silkscreen'),
    (37, 'F.SilkS', 'user', 'F.Silkscreen'),
    (38, 'B.Mask', 'user', None),
    (39, 'F.Mask', 'user', None),
    (40, 'Dwgs.User', 'user', 'User.Drawings'),
    (41, 'Cmts.User', 'user', 'User.Comments'),
    (42, 'Eco1.User', 'user', 'User.Eco1'),
    (43, 'Eco2.User', 'user', 'User.Eco2'),
    (44, 'Edge.Cuts', 'user', None),
    (45, 'Margin', 'user', None),
    (46, 'B.CrtYd', 'user', 'B.Courtyard'),
    (47, 'F.CrtYd', 'user', 'F.Courtyard'),
    (48, 'B.Fab', 'user', None),
    (49, 'F.Fab', 'user', None),
]


def layers_node():
    out = [S('layers')]
    for num, name, kind, user_name in _LAYER_STACK:
        if user_name is None:
            out.append([num, name, S(kind)])
        else:
            out.append([num, name, S(kind), user_name])
    return out


# ----------------------------------------------------------------- PCB 封装
def _stroke(w=0.15, typ='solid'):
    return [S('stroke'), [S('width'), w], [S('type'), S(typ)]]


def _fp_text(kind, text, lx, ly, layer, tstamp, angle=0, size=1.0, thickness=0.15, hide=False):
    eff = [S('effects'), [S('font'), [S('size'), size, size], [S('thickness'), thickness]]]
    if hide:
        eff.append(S('hide'))
    return [S('fp_text'), S(kind), text, [S('at'), lx, ly, angle], [S('layer'), layer], eff,
            [S('tstamp'), tstamp]]


def _pad(pad_name, pad, tx_uid):
    """生成一个焊盘节点（局部坐标已按 rot 旋转、y 取反）"""
    lx, ly = pad.get('_lx'), pad.get('_ly')
    drill = pad['drill']
    if pad.get('npth'):
        return [S('pad'), pad_name, S('np_thru_hole'), S('circle'),
                [S('at'), lx, ly], [S('size'), drill, drill], [S('drill'), drill],
                [S('layers'), '*.Cu', '*.Mask'], [S('tstamp'), tx_uid]]
    pw, ph = pad['pw'], pad['ph']
    net = pad.get('_net') or ''
    node = [S('pad'), pad_name, S('thru_hole'), S('circle'),
            [S('at'), lx, ly], [S('size'), pw, ph], [S('drill'), drill],
            [S('layers'), '*.Cu', '*.Mask']]
    if net:
        node.append([S('net'), NETNUM[net], net])
    node.append([S('tstamp'), tx_uid])
    return node


def pcb_footprint(part):
    ref = part['ref']
    fp = B.FP[part['fp']]
    px, py = pt(part['x'], part['y'])
    node = [S('footprint'), 'B_V1:' + part['fp'],
            [S('layer'), 'F.Cu'],
            [S('tstamp'), U('fp', ref)],
            [S('at'), px, py],
            [S('attr'), S('through_hole')]]

    # 参考号 / 数值 文本（局部坐标 = 旋转后取反 y）
    rx, ry = rot_off(fp['ref_off'][0], fp['ref_off'][1], part['rot'])
    node.append(_fp_text('reference', ref, rx, -ry, 'F.SilkS',
                         U('fptext', ref, 'ref'), size=1.0, thickness=0.15))
    vx, vy = rot_off(fp['val_off'][0], fp['val_off'][1], part['rot'])
    node.append(_fp_text('value', part['val'], vx, -vy, 'F.Fab',
                         U('fptext', ref, 'val'), size=1.0, thickness=0.15))

    # 丝印外框（4 条 fp_line，局部坐标）
    bx1, by1, bx2, by2 = fp['body']
    corners = []
    for (cx, cy) in [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2)]:
        ox, oy = rot_off(cx, cy, part['rot'])
        corners.append((round(ox, 4), round(-oy, 4)))
    for i in range(4):
        a = corners[i]
        b = corners[(i + 1) % 4]
        node.append([S('fp_line'), [S('start'), a[0], a[1]], [S('end'), b[0], b[1]],
                     _stroke(0.15), [S('layer'), 'F.SilkS'],
                     [S('tstamp'), U('fpline', ref, i)]])

    # 焊盘
    for name, x, y, pad in B.part_pads(part):
        # 局部坐标
        ox, oy = rot_off(pad['dx'], pad['dy'], part['rot'])
        local = dict(pad)
        local['_lx'] = round(ox, 4)
        local['_ly'] = round(-oy, 4)
        net = B.pad_net(ref, name)
        local['_net'] = net
        node.append(_pad(name, local, U('pad', ref, name)))
    return node


# ----------------------------------------------------------------- PCB 文件
def build_kicad_pcb(tracks, vias):
    root = [S('kicad_pcb'),
            [S('version'), 20221018],
            [S('generator'), S('pcbnew')],
            [S('general'), [S('thickness'), B.BOARD['thickness']]],
            [S('paper'), 'A4'],
            layers_node(),
            [S('setup'), [S('pad_to_mask_clearance'), 0]]]
    # 网络表
    for i, name in enumerate(NET_NAMES):
        root.append([S('net'), i, name])

    # 元件封装
    for part in B.PARTS:
        root.append(pcb_footprint(part))

    # 板框（Edge.Cuts，8 点闭合折线）
    outline = [pt(x, y) for (x, y) in F.board_outline_pts(0.0)]
    for i in range(len(outline)):
        a = outline[i]
        b = outline[(i + 1) % len(outline)]
        root.append([S('gr_line'), [S('start'), a[0], a[1]], [S('end'), b[0], b[1]],
                     _stroke(0.1, 'solid'), [S('layer'), 'Edge.Cuts'],
                     [S('tstamp'), U('edge', i)]])

    # 走线：router 的每条 track 是折线，拆成相邻点之间的 segment
    n_seg = 0
    for ti, t in enumerate(tracks):
        layer = 'F.Cu' if t['layer'] == 0 else 'B.Cu'
        pts = t['pts']
        for si in range(len(pts) - 1):
            a = pt(*pts[si])
            b = pt(*pts[si + 1])
            root.append([S('segment'), [S('start'), a[0], a[1]], [S('end'), b[0], b[1]],
                         [S('width'), t['w']], [S('layer'), layer],
                         [S('net'), NETNUM[t['net']]],
                         [S('tstamp'), U('seg', ti, si)]])
            n_seg += 1

    # 过孔
    for vi, v in enumerate(vias):
        p = pt(v['x'], v['y'])
        root.append([S('via'), [S('at'), p[0], p[1]],
                     [S('size'), B.VIA_PAD], [S('drill'), B.VIA_DRILL],
                     [S('layers'), 'F.Cu', 'B.Cu'],
                     [S('net'), NETNUM[v['net']]],
                     [S('tstamp'), U('via', vi)]])

    # 底层 GND 铺铜（KiCad 打开后会自动重算填充）
    zpts = [pt(x, y) for (x, y) in F.board_outline_pts(0.6)]
    zone = [S('zone'),
            [S('net'), GND_NUM], [S('net_name'), 'GND'],
            [S('layer'), 'B.Cu'],
            [S('tstamp'), U('zone', 'gnd')],
            [S('hatch'), S('edge'), 0.508],
            [S('connect_pads'), [S('clearance'), B.CLEARANCE]],
            [S('min_thickness'), 0.254],
            [S('fill'), S('yes'),
             [S('thermal_gap'), 0.508], [S('thermal_bridge_width'), 0.508]],
            [S('polygon'), [S('pts')] + [[S('xy'), x, y] for (x, y) in zpts]]]
    root.append(zone)
    return root, n_seg


# ----------------------------------------------------------------- 原理图符号库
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
    """内嵌符号库：电阻/电容/二极管/DIP-8 运放/互感器/连接器/测试点/电源"""
    lib = [S('lib_symbols')]

    # ---------------- 电阻 ----------------
    lib.append([S('symbol'), 'B_V1:R',
                [S('pin_numbers'), S('hide')],
                [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'R', 2.032, 0, 90),
                _prop('Value', 'R', 0, 0, 90),
                _prop('Footprint', '', -1.778, 0, 90, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'R_0_1', _rect(-1.016, -2.54, 1.016, 2.54)],
                [S('symbol'), 'R_1_1',
                 _pin('passive', 'line', 0, 3.81, 270, 1.27, '~', '1'),
                 _pin('passive', 'line', 0, -3.81, 90, 1.27, '~', '2')]])

    # ---------------- 电容 ----------------
    lib.append([S('symbol'), 'B_V1:C',
                [S('pin_numbers'), S('hide')],
                [S('pin_names'), [S('offset'), 0]],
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

    # ---------------- 穿心式电流互感器 SCT254AK（4 脚 + 中心 Φ5 孔） ----------------
    lib.append([S('symbol'), 'B_V1:CT',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'T', 0, 8.89, 0),
                _prop('Value', 'CT', 0, -8.89, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CT_0_1',
                 _rect(-6.35, 6.35, 6.35, -6.35, fill='background'),
                 # 中心穿心孔示意
                 _circle(0, 0, 2.032),
                 _poly([(0, 2.032), (0, 5.08)])],
                [S('symbol'), 'CT_1_1',
                 _pin('passive', 'line', -8.89, 3.81, 0, 2.54, 'NC1', 'NC1'),
                 _pin('passive', 'line', -8.89, -3.81, 0, 2.54, 'NC2', 'NC2'),
                 _pin('passive', 'line', 8.89, 3.81, 180, 2.54, 'OUT1', 'OUT1'),
                 _pin('passive', 'line', 8.89, -3.81, 180, 2.54, 'OUT2', 'OUT2')]])

    # ---------------- DIP-8 双运放（MCP6002） ----------------
    lib.append([S('symbol'), 'B_V1:OPAMP8',
                [S('pin_names'), [S('offset'), 0.254]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'U', 0, 12.7, 0),
                _prop('Value', 'MCP6002', 0, -12.7, 0),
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

    # ---------------- 互感器（4 脚矩形符号） ----------------
    lib.append([S('symbol'), 'B_V1:TRANSFORMER',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'T', 0, 6.35, 0),
                _prop('Value', 'TRANSFORMER', 0, -6.35, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'TRANSFORMER_0_1',
                 _rect(-5.08, 5.08, 5.08, -5.08, fill='background'),
                 # 一次/二次绕组的示意弧线（左、右各三道）
                 _poly([(-3.048, 3.048), (-2.032, 1.524), (-3.048, 0)]),
                 _poly([(-3.048, 1.524), (-2.032, 0), (-3.048, -1.524)]),
                 _poly([(-3.048, 0), (-2.032, -1.524), (-3.048, -3.048)]),
                 _poly([(2.032, 3.048), (3.048, 1.524), (2.032, 0)]),
                 _poly([(2.032, 1.524), (3.048, 0), (2.032, -1.524)]),
                 _poly([(2.032, 0), (3.048, -1.524), (2.032, -3.048)])],
                [S('symbol'), 'TRANSFORMER_1_1',
                 _pin('passive', 'line', -7.62, 2.54, 0, 2.54, 'IN1', 'IN1'),
                 _pin('passive', 'line', -7.62, -2.54, 0, 2.54, 'IN2', 'IN2'),
                 _pin('passive', 'line', 7.62, 2.54, 180, 2.54, 'OUT1', 'OUT1'),
                 _pin('passive', 'line', 7.62, -2.54, 180, 2.54, 'OUT2', 'OUT2')]])

    # ---------------- 2 脚连接器 ----------------
    lib.append([S('symbol'), 'B_V1:CONN2',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'J', 0, 5.08, 0),
                _prop('Value', 'CONN2', 0, -6.35, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CONN2_0_1',
                 _rect(-2.54, 3.81, 2.54, -3.81, fill='background')],
                [S('symbol'), 'CONN2_1_1',
                 _pin('passive', 'line', -5.08, 1.27, 0, 2.54, 'Pin_1', '1'),
                 _pin('passive', 'line', -5.08, -1.27, 0, 2.54, 'Pin_2', '2')]])

    # ---------------- 4 脚连接器 ----------------
    lib.append([S('symbol'), 'B_V1:CONN4',
                [S('pin_names'), [S('offset'), 0.508]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'J', 0, 6.35, 0),
                _prop('Value', 'CONN4', 0, -7.62, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'CONN4_0_1',
                 _rect(-2.54, 5.08, 2.54, -5.08, fill='background')],
                [S('symbol'), 'CONN4_1_1',
                 _pin('passive', 'line', -5.08, 3.81, 0, 2.54, 'Pin_1', '1'),
                 _pin('passive', 'line', -5.08, 1.27, 0, 2.54, 'Pin_2', '2'),
                 _pin('passive', 'line', -5.08, -1.27, 0, 2.54, 'Pin_3', '3'),
                 _pin('passive', 'line', -5.08, -3.81, 0, 2.54, 'Pin_4', '4')]])

    # ---------------- 电流线大焊盘（P1/P2） ----------------
    lib.append([S('symbol'), 'B_V1:LOOP',
                [S('pin_numbers'), S('hide')],
                [S('pin_names'), [S('offset'), 0.254]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', 'P', 2.54, 2.54, 0),
                _prop('Value', 'LOOP', 2.54, 0, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), 'LOOP_0_1',
                 _circle(0, 2.54, 1.524, fill='background')],
                [S('symbol'), 'LOOP_1_1',
                 _pin('passive', 'line', 0, 0, 90, 1.524, '1', '1')]])

    # ---------------- GND 电源符号 ----------------
    lib.append([S('symbol'), 'B_V1:GND',
                [S('power')],
                [S('pin_names'), [S('offset'), 0]],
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

    # ---------------- +3V3 电源符号（网络名 3V3） ----------------
    lib.append([S('symbol'), 'B_V1:+3V3',
                [S('power')],
                [S('pin_names'), [S('offset'), 0]],
                [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                _prop('Reference', '#PWR', 0, 3.81, 0, hide=True),
                _prop('Value', '3V3', 0, 3.81, 0),
                _prop('Footprint', '', 0, 0, 0, hide=True),
                _prop('Datasheet', '~', 0, 0, 0, hide=True),
                [S('symbol'), '+3V3_0_1',
                 _poly([(0, 0), (0, 1.27)]),
                 _poly([(-0.762, 1.27), (0, 2.54), (0.762, 1.27)])],
                [S('symbol'), '+3V3_1_1',
                 _pin('power_in', 'line', 0, 0, 90, 0, '3V3', '1')]])
    return lib


# 原理图符号定义：fp -> (lib 名, [(引脚号, 库内 x, 库内 y, 引出方向 dx, 引出方向 dy)])
# 方向是「画布坐标」方向（y 向下）：(-1,0)=向左引出，(0,-1)=向上引出
SCH_PINS = {
    'R': ('B_V1:R', [('1', 0, 3.81, 0, -1), ('2', 0, -3.81, 0, 1)]),
    'C': ('B_V1:C', [('1', 0, 3.81, 0, -1), ('2', 0, -3.81, 0, 1)]),
    'OPAMP8': ('B_V1:OPAMP8', [
        ('3', -10.16, 5.08, -1, 0), ('2', -10.16, 2.54, -1, 0),
        ('5', -10.16, -2.54, -1, 0), ('6', -10.16, -5.08, -1, 0),
        ('1', 10.16, 5.08, 1, 0), ('7', 10.16, 2.54, 1, 0),
        ('8', 0, 12.7, 0, -1), ('4', 0, -12.7, 0, 1)]),
    'TRANSFORMER': ('B_V1:TRANSFORMER', [
        ('IN1', -7.62, 2.54, -1, 0), ('IN2', -7.62, -2.54, -1, 0),
        ('OUT1', 7.62, 2.54, 1, 0), ('OUT2', 7.62, -2.54, 1, 0)]),
    'CT': ('B_V1:CT', [
        ('NC1', -8.89, 3.81, -1, 0), ('NC2', -8.89, -3.81, -1, 0),
        ('OUT1', 8.89, 3.81, 1, 0), ('OUT2', 8.89, -3.81, 1, 0)]),
    'CONN2': ('B_V1:CONN2', [('1', -5.08, 1.27, -1, 0), ('2', -5.08, -1.27, -1, 0)]),
    'CONN4': ('B_V1:CONN4', [
        ('1', -5.08, 3.81, -1, 0), ('2', -5.08, 1.27, -1, 0),
        ('3', -5.08, -1.27, -1, 0), ('4', -5.08, -3.81, -1, 0)]),
    'LOOP': ('B_V1:LOOP', [('1', 0, 0, 0, 1)]),
}

FP2SYM = {
    'term2': 'CONN2', 'hdr1x4': 'CONN4',
    'axR': 'R', 'radC': 'C', 'dip8': 'OPAMP8',
    'spt204a': 'TRANSFORMER', 'sct254ak': 'CT', 'looppad': 'LOOP',
    'mount': None,
}

STUB = 6.35          # 引脚引出线长度
SYM_GRID = (6, 5)    # 6 列 5 行
SYM_X0, SYM_Y0 = 62.0, 52.0
SYM_DX, SYM_DY = 58.0, 46.0


def _sym_instance(part, X, Y):
    sym_key = FP2SYM[part['fp']]
    lib_name, pins = SCH_PINS[sym_key]
    node = [S('symbol'),
            [S('lib_id'), lib_name],
            [S('at'), X, Y, 0],
            [S('unit'), 1],
            [S('in_bom'), S('yes')], [S('on_board'), S('yes')], [S('dnp'), S('no')],
            [S('fields_autoplaced')],
            [S('uuid'), U('sym', part['ref'])],
            _prop('Reference', part['ref'], X, Y - 15.24),
            _prop('Value', part['val'], X, Y + 16.51),
            _prop('Footprint', 'B_V1:' + part['fp'], X, Y, hide=True),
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
            [S('uuid'), S(ROOT_UUID)],
            [S('paper'), 'A3'],
            [S('title_block'),
             [S('title'), '2026 电赛校赛 B 题 单相功率分析仪 - 模拟前端板 V1'],
             [S('date'), '2026-11-24'],
             [S('rev'), 'A'],
             [S('company'), '硬件组'],
             [S('comment'), 1, '严格按手绘草图：J1-C104(0.1uF)-R1(1k)-T1(SPT204A)，RC 510R burden'],
             [S('comment'), 2, 'J2-P1/P2 负载电流线穿 SCT254AK 中心 Φ5 孔，RD 510R burden'],
             [S('comment'), 3, 'U1 = LM358 DIP-8 留位（不装件，3=BIAS/4=GND/8=3V3）；J3=3V3/GND/A0/A1']]]
    root.append(lib_symbols())

    wires, labels, symbols, noconn = [], [], [], []
    pwr_idx = 0
    parts = [p for p in B.PARTS if FP2SYM.get(p['fp'])]
    cols, rows = SYM_GRID
    assert len(parts) <= cols * rows, '原理图网格不够放'

    for i, part in enumerate(parts):
        col = i % cols
        row = i // cols
        X = SYM_X0 + col * SYM_DX
        Y = SYM_Y0 + row * SYM_DY
        sym, lib_name, pins = _sym_instance(part, X, Y)
        symbols.append(sym)
        for (pnum, lx, ly, sdir_x, sdir_y) in pins:
            # 画布上的引脚连接点 = (X + 库x, Y - 库y)
            ax = round(X + lx, 4)
            ay = round(Y - ly, 4)
            bx = round(ax + sdir_x * STUB, 4)
            by = round(ay + sdir_y * STUB, 4)
            net = B.pad_net(part['ref'], pnum)
            if net is None:
                # 明确不接的脚（U1 其余脚 / T2 的 NC 脚）：引脚处打 no_connect
                noconn.append([S('no_connect'), [S('at'), ax, ay],
                               [S('uuid'), U('nc', part['ref'], pnum)]])
                continue
            wires.append([S('wire'),
                          [S('pts'), [S('xy'), ax, ay], [S('xy'), bx, by]],
                          [S('stroke'), [S('width'), 0], [S('type'), S('default')]],
                          [S('uuid'), U('wire', part['ref'], pnum)]])
            if net == 'GND':
                pwr_idx += 1
                symbols.append(_power_instance('B_V1:GND', 'GND', '#PWR%02d' % pwr_idx, bx, by))
            elif net == '3V3':
                pwr_idx += 1
                symbols.append(_power_instance('B_V1:+3V3', '3V3', '#PWR%02d' % pwr_idx, bx, by))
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

    # 图面说明（A3 下方）
    notes = [
        'U1 = LM358 DIP-8 留位（不装件）：3=1.65V 偏置中点，4=GND，8=3V3，其余引脚空',
        '电流通道：被测烧流线焊 P1 → 穿过 SCT254AK 中心 Φ5 孔 → 焊 P2（本板不布线穿 CT）',
        'A0 = CT 通道(RD 510R 上端)；A1 = VT 通道(RC 510R 上端)；本版无前置运放，A0/A1 为单极性信号',
    ]
    for k, txt in enumerate(notes):
        root.append([S('text'), txt,
                     [S('at'), 30.0, 168.0 + k * 7.0, 0],
                     [S('effects'), [S('font'), [S('size'), 2.0, 2.0]]],
                     [S('uuid'), U('text', 'note', k)]])
    root.append([S('text'), '2026 电赛校赛 B 题 - 模拟前端板 V1（按手绘草图）',
                 [S('at'), 30.0, 160.0, 0],
                 [S('effects'), [S('font'), [S('size'), 2.6, 2.6]]],
                 [S('uuid'), U('text', 'title')]])

    # 保持 KiCad 习惯的书写顺序：wire -> no_connect -> label -> symbol
    root.extend(wires)
    root.extend(noconn)
    root.extend(labels)
    root.extend(symbols)
    root.append([S('sheet_instances'), [S('path'), '/', [S('page'), '1']]])
    return root, len(wires), len(labels), pwr_idx, len(noconn)


# ----------------------------------------------------------------- 工程文件
def kicad_pro():
    return {
        'board': {
            '3dviewports': [],
            'design_settings': {
                'defaults': {},
                'rules': {'min_clearance': 0.25, 'min_track_width': 0.2,
                          'min_via_diameter': 0.6, 'min_through_hole_diameter': 0.3},
                'track_widths': [0.0, 0.25, 0.3, 0.4, 0.5, 1.0],
                'via_dimensions': [{'diameter': 0.9, 'drill': 0.45}],
            },
            'layer_presets': [],
            'viewports': [],
        },
        'boards': [],
        'cvpcb': {'equivalence_files': []},
        'erc': {'erc_exclusions': [], 'meta': {'version': 0},
                'rule_severities': {}, 'rule_severities_to_exclude': []},
        'libraries': {'pinned_footprint_libs': [], 'pinned_symbol_libs': []},
        'meta': {'filename': PROJECT + '.kicad_pro', 'version': 1},
        'net_settings': {
            'classes': [{'name': 'Default', 'clearance': 0.25,
                         'track_width': 0.3, 'via_diameter': 0.9, 'via_drill': 0.45,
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


# ----------------------------------------------------------------- 主流程
def main():
    import argparse
    ap = argparse.ArgumentParser(description='生成 KiCad 7 工程（复用 board.py/pcb_fab.py）')
    ap.add_argument('--outdir', default=OUTDIR)
    args = ap.parse_args()
    outdir = os.path.abspath(args.outdir)
    os.makedirs(outdir, exist_ok=True)

    print('[1/4] 调用 pcb_fab.router_main() 取得布线结果 ...')
    r, failed = F.router_main()
    if failed:
        raise SystemExit('布线失败: %s' % failed)
    tracks, vias = r.tracks, r.vias
    n_track_pts = sum(len(t['pts']) for t in tracks)
    print('      tracks=%d（折点 %d），vias=%d' % (len(tracks), n_track_pts, len(vias)))

    print('[2/4] 生成 .kicad_pcb ...')
    pcb, n_seg = build_kicad_pcb(tracks, vias)
    pcb_path = os.path.join(outdir, PROJECT + '.kicad_pcb')
    with open(pcb_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(sexp(pcb) + '\n')

    print('[3/4] 生成 .kicad_sch ...')
    sch, n_wire, n_label, n_pwr, n_nc = build_kicad_sch()
    sch_path = os.path.join(outdir, PROJECT + '.kicad_sch')
    with open(sch_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(sexp(sch) + '\n')

    print('[4/4] 生成 .kicad_pro ...')
    pro_path = os.path.join(outdir, PROJECT + '.kicad_pro')
    with open(pro_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(kicad_pro(), f, ensure_ascii=False, indent=2)
        f.write('\n')

    print('[5/5] 打包导入 ZIP + 写说明 ...')
    readme_path = os.path.join(outdir, '导入嘉立创EDA说明.md')
    with open(readme_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(IMPORT_README)
    zip_path = os.path.join(outdir, PROJECT + '_KiCad导入包.zip')
    import zipfile
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(pcb_path, 'FrontendV1/FrontendV1.kicad_pcb')
        z.write(sch_path, 'FrontendV1/FrontendV1.kicad_sch')
        z.write(pro_path, 'FrontendV1/FrontendV1.kicad_pro')
        z.write(readme_path, 'FrontendV1/README_import.md')

    n_parts = len([p for p in B.PARTS if p['fp'] != 'mount'])
    print()
    print('生成完成：')
    for p in (pro_path, sch_path, pcb_path, zip_path, readme_path):
        print('  %-58s %8d bytes' % (p, os.path.getsize(p)))
    print()
    print('统计：')
    print('  PCB: footprints=%d(含 %d 安装孔)  pads=%d  segments=%d  vias=%d  nets=%d  edge_cuts=8  zones=1'
          % (len(B.PARTS), len(B.PARTS) - n_parts, len(F.PADS), n_seg, len(vias), len(NET_NAMES)))
    print('  SCH: 元件符号=%d  wires=%d  labels=%d  power_symbols=%d  no_connect=%d  lib_symbols=%d'
          % (n_parts, n_wire, n_label, n_pwr, n_nc, len(LIB_SYMBOL_NAMES)))
    print('  说明：router 返回 %d 条 track（折线），按折点拆成 segment 共 %d 段（含手动 2.5mm 电流走线）。'
          % (len(tracks), n_seg))

    # ---------------- 自检：kiutils 解析 + 数量比对 ----------------
    print()
    print('自检：')
    try:
        sys.setrecursionlimit(30000)
        from kiutils.board import Board
        from kiutils.schematic import Schematic
        from kiutils.utils import sexpr as ksexpr
        board = Board.from_sexpr(ksexpr.parse_sexp(open(pcb_path, encoding='utf-8').read()))
        schm = Schematic.from_sexpr(ksexpr.parse_sexp(open(sch_path, encoding='utf-8').read()))
        checks = [
            ('PCB 封装数 == len(B.PARTS)', len(board.footprints), len(B.PARTS)),
            ('PCB 走线+过孔数 == segments+vias', len(board.traceItems), n_seg + len(vias)),
            ('PCB 网络数 == NET_NAMES', len(board.nets), len(NET_NAMES)),
            ('PCB 铺铜区数', len(board.zones), 1),
            ('SCH 符号实例数 == 元件+电源', len(schm.schematicSymbols), n_parts + n_pwr),
            ('SCH 导线数', len(schm.graphicalItems), n_wire),
            ('SCH 网络标签数', len(schm.labels), n_label),
            ('SCH 不接标记数', len(schm.noConnects), n_nc),
            ('SCH 库符号数', len(schm.libSymbols), len(LIB_SYMBOL_NAMES)),
        ]
        ok_all = True
        for name, got, want in checks:
            ok = (got == want)
            ok_all = ok_all and ok
            print('  [%s] %-34s 实测=%-4d 期望=%-4d' % ('OK  ' if ok else 'FAIL', name, got, want))
        print('  自检结果:', '全部通过 ✅' if ok_all else '存在不一致 ❌')
        if not ok_all:
            return 2
    except ImportError:
        print('  （未安装 kiutils，跳过解析型自检；文件已生成）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
