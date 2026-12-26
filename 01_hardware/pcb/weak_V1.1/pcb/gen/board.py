# -*- coding: utf-8 -*-
"""
B题 单相功率分析仪 · 弱电（低压）板 V1  —— 严格按《PCB设计指南》第 5 节

板框 100×80mm，2 层，1.6mm，4×M3 孔。
板2 低压板：J5'(2×5 排母，来自强电板) / 蓝丸 2×20 排母 / LM358 VBIAS 跟随 /
LM2596-5.0 离散电源 / OLED 1×4 排母 / UART / SWD / 档位跳线 / 7 个测试盘。
底层分区铺铜：AGND（左侧模拟区）与 DGND（其余），只在 R_LINK(0Ω) 处单点相连。

关键网络约定（按指南 5.2 + 蓝丸排母物理顺序）：
  蓝丸左排 1..20: PB12 PB13 PB14 PB15 PA8 PA9 PA10 PA11 PA12 PA15 PB3 PB4 PB5 PB6 PB7 PB8 PB9 5V GND 3V3
  蓝丸右排 1..20: GND GND 3V3 NRST PB11 PB10 PB1 PB0 PA7 PA6 PA5 PA4 PA3 PA2 PA1 PA0 PC15 PC14 PC13 VBAT
  → PA4=R12  PA5=R11  PA6=R10  PA7=R9  PB0=R8  PB1=R7  PB8=L16  PB9=L17  PA9=L6  PA10=L7
"""
import math

BOARD = dict(w=100.0, h=80.0, corner_r=3.0, thickness=1.6, copper=1.0)
EDGE_CLEAR = 0.6          # 板边（直边）留空，用于铺铜/布线边界（V1 遗留值）
GRID = 0.635
HOLE_CLEAR = 0.30         # 孔边到孔边最小间距（嘉立创EDA otherClearance 默认 0.30mm）
EDGE_CU_CLEAR = 0.30      # 铜（走线/过孔/焊盘/铺铜）到板框（3mm 倒角多边形）最小间隙


def board_polygon(inset=0.0):
    """板框倒角多边形（逆时针）：100×80，四角 45° 倒角 corner_r=3mm，不是圆弧。
    inset = 向内垂直偏移距离（倒角边按 45° 法向平移 inset）。"""
    w, h, r = BOARD['w'], BOARD['h'], BOARD['corner_r']
    c = r + inset * (2 ** 0.5 - 1.0)     # 倒角斜边与直边的交点到板角的距离
    return [(c, inset), (w - c, inset), (w - inset, c), (w - inset, h - c),
            (w - c, h - inset), (c, h - inset), (inset, h - c), (inset, c)]


def outline_signed_dist(x, y):
    """点到板框倒角多边形的有符号距离：板内为正，板外为负。"""
    poly = board_polygon(0.0)
    best = 1e18
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        L = (ex * ex + ey * ey) ** 0.5
        d = (ex * (y - ay) - ey * (x - ax)) / L      # 逆时针多边形：内部在左侧为正
        if d < best:
            best = d
    return best


def clip_poly(subject, clip):
    """凸多边形裁剪（Sutherland–Hodgman）：返回 subject ∩ clip（clip 为逆时针凸多边形）。"""
    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-12

    def inter(p, q, a, b):
        x1, y1 = p; x2, y2 = q; x3, y3 = a; x4, y4 = b
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-15:
            return q
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        return (round(x1 + t * (x2 - x1), 4), round(y1 + t * (y2 - y1), 4))

    out = list(subject)
    for i in range(len(clip)):
        a, b = clip[i], clip[(i + 1) % len(clip)]
        inp, out = out, []
        if not inp:
            break
        s = inp[-1]
        for e in inp:
            if inside(e, a, b):
                if not inside(s, a, b):
                    out.append(inter(s, e, a, b))
                out.append(e)
            elif inside(s, a, b):
                out.append(inter(s, e, a, b))
            s = e
    return out

# ---------------------------------------------------------------- 封装库
FP = {}

# 2×5 排母（IDC 2.54）：1/3/5/7/9 一行，2/4/6/8/10 另一行
FP['hdr2x5f'] = dict(
    desc='2x5 排母 2.54 (IDC)', pads={
        '1': dict(dx=0,    dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '3': dict(dx=2.54, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '5': dict(dx=5.08, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '7': dict(dx=7.62, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '9': dict(dx=10.16, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=0,    dy=2.54, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '4': dict(dx=2.54, dy=2.54, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '6': dict(dx=5.08, dy=2.54, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '8': dict(dx=7.62, dy=2.54, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '10': dict(dx=10.16, dy=2.54, drill=1.0, pw=1.8, ph=1.8, shape='c')},
    body=(-1.6, -1.6, 11.76, 4.14), ref_off=(5.08, -3.6), val_off=(5.08, 6.4))

# 蓝丸 2×20 排母：排距 17.78，针距 2.54，总长 50.8
_bp_pads = {}
for _i in range(20):
    _bp_pads['L%d' % (_i + 1)] = dict(dx=_i * 2.54, dy=0.0, drill=1.0, pw=1.8, ph=1.8, shape='c')
    _bp_pads['R%d' % (_i + 1)] = dict(dx=_i * 2.54, dy=17.78, drill=1.0, pw=1.8, ph=1.8, shape='c')
FP['bp2x20'] = dict(
    desc='蓝丸 2x20 排母 (17.78x2.54)', pads=_bp_pads,
    body=(-2.5, -2.5, 50.8, 20.28), ref_off=(24.13, 22.6), val_off=(24.13, -4.4))

FP['dip8'] = dict(
    desc='DIP-8 (LM358)', pads={
        '1': dict(dx=0, dy=0,     drill=0.9, pw=1.6, ph=1.6, shape='c'),
        '2': dict(dx=0, dy=-2.54, drill=0.9, pw=1.6, ph=1.6, shape='c'),
        '3': dict(dx=0, dy=-5.08, drill=0.9, pw=1.6, ph=1.6, shape='c'),
        '4': dict(dx=0, dy=-7.62, drill=0.9, pw=1.6, ph=1.6, shape='c'),
        '5': dict(dx=7.62, dy=-7.62, drill=0.9, pw=1.6, ph=1.6, shape='c'),
        '6': dict(dx=7.62, dy=-5.08, drill=0.9, pw=1.6, ph=1.6, shape='c'),
        '7': dict(dx=7.62, dy=-2.54, drill=0.9, pw=1.6, ph=1.6, shape='c'),
        '8': dict(dx=7.62, dy=0,     drill=0.9, pw=1.6, ph=1.6, shape='c')},
    body=(-1.27, -9.53, 8.89, 1.27), ref_off=(-1.3, -11.4), val_off=(-1.3, 3.0))

FP['axR'] = dict(
    desc='轴向电阻 1/4W (10.16mm)', pads={
        '1': dict(dx=0, dy=0, drill=0.8, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=10.16, dy=0, drill=0.8, pw=1.8, ph=1.8, shape='c')},
    body=(1.5, -1.15, 8.66, 1.15), ref_off=(5.08, 2.9), val_off=(5.08, -3.0))

FP['radC'] = dict(
    desc='径向电容 2.54mm (100nF)', pads={
        '1': dict(dx=0, dy=0,    drill=0.8, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=0, dy=2.54, drill=0.8, pw=1.8, ph=1.8, shape='c')},
    body=(-2.5, -0.3, 2.5, 2.84), ref_off=(3.6, 1.27), val_off=(-3.6, 1.27))

FP['elecC'] = dict(
    desc='电解电容 2.5mm (Φ6.3, 有极性)', pads={
        '1': dict(dx=0,    dy=0, drill=0.9, pw=2.0, ph=2.0, shape='c'),   # +
        '2': dict(dx=2.54, dy=0, drill=0.9, pw=2.0, ph=2.0, shape='c')},  # -
    body=(-1.1, -3.3, 3.64, 3.3), ref_off=(1.27, 4.6), val_off=(1.27, -5.2))

FP['to220_5'] = dict(
    desc='TO-220-5 (LM2596, 1.7mm 脚距)', pads={
        '1': dict(dx=0.0, dy=0, drill=0.75, pw=1.2, ph=1.2, shape='c'),
        '2': dict(dx=1.7, dy=0, drill=0.75, pw=1.2, ph=1.2, shape='c'),
        '3': dict(dx=3.4, dy=0, drill=0.75, pw=1.2, ph=1.2, shape='c'),
        '4': dict(dx=5.1, dy=0, drill=0.75, pw=1.2, ph=1.2, shape='c'),
        '5': dict(dx=6.8, dy=0, drill=0.75, pw=1.2, ph=1.2, shape='c')},
    body=(-1.3, 4.2, 8.1, 12.2), ref_off=(3.4, -2.6), val_off=(3.4, 14.6))

FP['do201'] = dict(
    desc='DO-201 肖特基 (SS34, 10.16mm)', pads={
        'A': dict(dx=0,    dy=0, drill=0.9, pw=2.0, ph=2.0, shape='c'),
        'K': dict(dx=10.16, dy=0, drill=0.9, pw=2.0, ph=2.0, shape='c')},
    body=(2.0, -1.3, 8.2, 1.3), ref_off=(5.08, 3.0), val_off=(5.08, -3.4))

FP['ind_th'] = dict(
    desc='直插电感 100uH (Φ10, 5.08mm)', pads={
        '1': dict(dx=0,    dy=0, drill=0.9, pw=2.4, ph=2.4, shape='c'),
        '2': dict(dx=5.08, dy=0, drill=0.9, pw=2.4, ph=2.4, shape='c')},
    body=(-2.4, -5.0, 7.48, 5.0), ref_off=(2.54, 6.4), val_off=(2.54, -6.6))

FP['hdr1x3'] = dict(
    desc='2.54 单排针 1x3 (档位跳线)', pads={
        '1': dict(dx=0,    dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=2.54, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '3': dict(dx=5.08, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c')},
    body=(-1.27, -1.27, 6.35, 1.27), ref_off=(2.54, 3.4), val_off=(2.54, -3.4))

FP['hdr1x4'] = dict(
    desc='2.54 单排针/母 1x4', pads={
        '1': dict(dx=0,    dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=2.54, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '3': dict(dx=5.08, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '4': dict(dx=7.62, dy=0, drill=1.0, pw=1.8, ph=1.8, shape='c')},
    body=(-1.27, -1.27, 8.89, 1.27), ref_off=(3.81, 3.4), val_off=(3.81, -3.4))

FP['term2'] = dict(
    desc='KF301-2P 5.08mm 接线端子', pads={
        '1': dict(dx=0, dy=0,   drill=1.4, pw=3.0, ph=3.0, shape='c'),
        '2': dict(dx=0, dy=5.08, drill=1.4, pw=3.0, ph=3.0, shape='c')},
    body=(-7.4, -2.2, 2.6, 7.28), ref_off=(-2.4, 8.6), val_off=(-2.4, -3.6))

FP['testpad'] = dict(
    desc='测试盘 Φ1.8 裸铜', pads={
        '1': dict(dx=0, dy=0, drill=0.9, pw=1.8, ph=1.8, shape='c')},
    body=(-1.3, -1.3, 1.3, 1.3), ref_off=(2.2, 1.5), val_off=(2.2, -1.2))

FP['mount'] = dict(
    desc='M3 安装孔 Φ3.2 (NPTH)', pads={
        'M': dict(dx=0, dy=0, drill=3.2, pw=0.0, ph=0.0, shape='c', npth=True)},
    body=(-3.2, -3.2, 3.2, 3.2), ref_off=(0, 0), val_off=(0, 0))


# ---------------------------------------------------------------- 元件放置
PARTS = [
    # ---- 接口 / 电源输入 ----
    dict(ref='J5p', val='FROM PWR BD', fp='hdr2x5f',  x=10.0, y=71.0,  rot=0),
    dict(ref='J8',  val='BAT 7.4V',    fp='term2',    x=4.0,  y=14.0,  rot=0),
    # ---- 模拟区（AGND）----
    dict(ref='U1',  val='LM358',       fp='dip8',     x=13.0, y=32.0,  rot=0),
    dict(ref='R6',  val='10k',         fp='axR',      x=20.0, y=46.0,  rot=90),
    dict(ref='R7',  val='10k',         fp='axR',      x=24.0, y=33.84, rot=0),
    dict(ref='C3',  val='10uF',        fp='elecC',    x=30.0, y=26.0,  rot=0),
    dict(ref='C4',  val='100nF',       fp='radC',     x=36.0, y=26.0,  rot=0),
    dict(ref='P_LINK', val='0R',       fp='axR',      x=34.0, y=52.0,  rot=0),
    # ---- 数字区（DGND）----
    dict(ref='U0',  val='BLUE PILL',   fp='bp2x20',   x=43.0, y=55.0,  rot=0),
    dict(ref='OLED', val='0.96 I2C',   fp='hdr1x4',   x=46.0, y=24.0,  rot=0),
    dict(ref='J6',  val='UART',        fp='hdr1x4',   x=12.0, y=4.0,   rot=0),
    dict(ref='J7',  val='SWD',         fp='hdr1x4',   x=26.0, y=4.0,   rot=0),
    dict(ref='JP2', val='GEAR0',       fp='hdr1x3',   x=96.0, y=40.0,  rot=270),
    dict(ref='JP3', val='GEAR1',       fp='hdr1x3',   x=96.0, y=28.0,  rot=270),
    # ---- LM2596 离散电源 ----
    dict(ref='C1',  val='220uF/25V',   fp='elecC',    x=50.0, y=14.0,  rot=0),
    dict(ref='U2',  val='LM2596-5.0',  fp='to220_5',  x=52.0, y=4.0,   rot=0),
    dict(ref='L1',  val='100uH',       fp='ind_th',   x=64.0, y=8.0,   rot=0),
    dict(ref='C2',  val='220uF/10V',   fp='elecC',    x=74.0, y=14.0,  rot=0),
    dict(ref='D9',  val='SS34',        fp='do201',    x=82.0, y=8.0,   rot=0),
    # ---- 测试盘 ----
    dict(ref='TP1', val='5V',          fp='testpad',  x=60.0, y=22.0,  rot=0),
    dict(ref='TP2', val='3V3',         fp='testpad',  x=66.0, y=22.0,  rot=0),
    dict(ref='TP3', val='DIV',         fp='testpad',  x=38.0, y=44.0,  rot=0),
    dict(ref='TP4', val='VBIAS',       fp='testpad',  x=38.0, y=58.0,  rot=0),
    dict(ref='TP5', val='PA4',         fp='testpad',  x=28.0, y=62.0,  rot=0),
    dict(ref='TP6', val='PA5',         fp='testpad',  x=32.0, y=68.0,  rot=0),
    dict(ref='TP7', val='AGND',        fp='testpad',  x=8.0,  y=26.0,  rot=0),
    # ---- 安装孔 ----
    dict(ref='H1',  val='M3',          fp='mount',    x=5.0,  y=5.0,   rot=0),
    dict(ref='H2',  val='M3',          fp='mount',    x=95.0, y=5.0,   rot=0),
    dict(ref='H3',  val='M3',          fp='mount',    x=5.0,  y=75.0,  rot=0),
    dict(ref='H4',  val='M3',          fp='mount',    x=95.0, y=75.0,  rot=0),
]
PART_BY_REF = {p['ref']: p for p in PARTS}

# ---------------------------------------------------------------- 网络表
NETS = {
    # 电源链：电池 → LM2596 → 5V → 蓝丸 → 3V3
    'VIN':   ['J8.1', 'C1.1', 'U2.1'],
    'SW':    ['U2.2', 'L1.1', 'D9.K'],
    '5V':    ['L1.2', 'C2.1', 'U2.4', 'U0.L18', 'U1.8', 'TP1.1'],
    '3V3':   ['U0.L20', 'U0.R3', 'OLED.2', 'JP2.1', 'JP3.1', 'R6.1', 'J6.1', 'J7.1', 'TP2.1'],
    # 模拟偏置
    'VBIAS': ['U1.1', 'U1.2', 'J5p.2', 'J5p.4', 'J5p.6', 'J5p.8', 'TP4.1'],
    'DIV':   ['R6.2', 'R7.1', 'U1.3', 'C3.1', 'C4.1', 'TP3.1'],
    # 四路 ADC（P 端 → 蓝丸右排 12/11/10/9）
    'ADC0':  ['J5p.1', 'U0.R12', 'TP5.1'],
    'ADC1':  ['J5p.3', 'U0.R11', 'TP6.1'],
    'ADC2':  ['J5p.5', 'U0.R10'],
    'ADC3':  ['J5p.7', 'U0.R9'],
    # 数字接口
    'SCL':   ['U0.L16', 'OLED.3'],
    'SDA':   ['U0.L17', 'OLED.4'],
    'TX':    ['U0.L6', 'J6.2'],
    'RX':    ['U0.L7', 'J6.3'],
    'GEAR0': ['U0.R8', 'JP2.2'],
    'GEAR1': ['U0.R7', 'JP3.2'],
    # 地
    'AGND':  ['R7.2', 'C3.2', 'C4.2', 'U1.4', 'TP7.1', 'P_LINK.1'],
    'DGND':  ['U0.L19', 'U0.R1', 'U0.R2', 'OLED.1', 'J6.4', 'J7.4', 'J8.2',
              'C1.2', 'C2.2', 'D9.A', 'U2.3', 'U2.5', 'JP2.3', 'JP3.3', 'P_LINK.2'],
}

NO_CONNECT = {'J5p.9', 'J5p.10', 'J7.2', 'J7.3', 'U1.5', 'U1.6', 'U1.7'}
# 蓝丸排母上未使用的引脚一律显式"不接"（避免误接）
_ASSIGNED = {s for pads in NETS.values() for s in pads}
for _i in range(1, 21):
    for _row in ('L', 'R'):
        _spec = 'U0.%s%d' % (_row, _i)
        if _spec not in _ASSIGNED:
            NO_CONNECT.add(_spec)

# 铺铜网络（不参与自动布线，靠底层分区铺铜连接）
POUR_NETS = {'AGND', 'DGND'}

# 分区铺铜：AGND 在左侧模拟区，DGND 其余；两块间距 ≥0.6mm，只在 P_LINK(0Ω) 处连
POURS = [
    # AGND：左侧模拟区（x 0.6~42，y 24~79.4）
    dict(net='AGND', layer=1, polys=[[(0.6, 24.0), (42.0, 24.0), (42.0, 79.4), (0.6, 79.4)]]),
    # DGND：底部整条 + 右侧整块，两块共用 y=23.4 的边（连通）；与 AGND 保 0.6mm 间隙
    dict(net='DGND', layer=1, polys=[
        [(0.6, 0.6), (99.4, 0.6), (99.4, 23.4), (0.6, 23.4)],
        [(42.6, 23.4), (99.4, 23.4), (99.4, 79.4), (42.6, 79.4)]]),
]

# V1.1：铺铜按倒角多边形裁剪（内缩 EDGE_CU_CLEAR+0.3=0.6mm），不再让四角铜皮探出倒角边
_POUR_CLIP = board_polygon(0.6)
for _pz in POURS:
    _pz['polys'] = [clip_poly(_poly, _POUR_CLIP) for _poly in _pz['polys']]
    assert all(len(_p) >= 3 for _p in _pz['polys']), '铺铜裁剪失败: %s' % _pz['net']


# 电源部分手动布线（LM2596 开关回路 + 5V 分配）：宽 0.6mm，走线短、回路面积小
MANUAL_ROUTES = {
    'VIN': [
        dict(layer=0, w=0.6, pts=[(4.0, 14.0), (50.0, 14.0), (50.0, 4.0), (52.0, 4.0)]),
    ],
    'SW': [
        # SW 主干走下方 y=2.2，并在 L1 处留 T 型节点
        dict(layer=0, w=0.6, pts=[(53.7, 4.0), (53.7, 2.2), (64.0, 2.2), (92.16, 2.2), (92.16, 8.0)]),
        dict(layer=0, w=0.6, pts=[(64.0, 2.2), (64.0, 8.0)]),
    ],
    'SCL': [
        # I2C 两根线走底层，避免穿过模拟前端/与数字线抢道（THT 焊盘两层都有，无需过孔）
        dict(layer=1, w=0.3, pts=[(81.1, 55.0), (81.1, 26.0), (51.08, 26.0), (51.08, 24.0)]),
    ],
    'SDA': [
        dict(layer=1, w=0.3, pts=[(83.64, 55.0), (83.64, 18.5), (53.62, 18.5), (53.62, 24.0)]),
    ],
    '5V': [
        # FB → 上绕 → L1.2/C2/5V 分配 → 蓝丸5V；不跨 SW 走线
        dict(layer=0, w=0.6, pts=[(57.1, 4.0), (57.1, 6.5), (60.0, 6.5), (60.0, 11.0),
                                  (69.08, 11.0), (74.0, 11.0), (74.0, 14.0), (74.0, 17.0), (80.0, 17.0),
                                  (80.0, 20.0), (86.18, 20.0), (86.18, 55.0)]),
        dict(layer=0, w=0.5, pts=[(69.08, 11.0), (69.08, 8.0)]),
        dict(layer=0, w=0.45, pts=[(80.0, 20.0), (60.0, 20.0), (60.0, 22.0)]),
        dict(layer=0, w=0.45, pts=[(60.0, 20.0), (40.0, 20.0), (40.0, 32.0), (20.62, 32.0)]),
    ],
}

NET_CLASS = {
    'VIN': dict(width=0.6),
    'SW': dict(width=0.6),
    '5V': dict(width=0.6),
    '3V3': dict(width=0.6),
    'DGND': dict(width=0.8),
    'AGND': dict(width=0.8),
}
DEFAULT_TRACK_W = 0.30

CLEARANCE = 0.25
PAD_CLEAR = 0.25
VIA_DRILL = 0.4
VIA_PAD = 0.8

# ---------------------------------------------------------------- 丝印文字
SILK_TEXT = [
    ('LV BOARD 2026 CUP B', 26.0, 4.2, 1.5, 0),
    ('J5 FROM POWER BD', 8.0, 64.0, 1.2, 0),
    ('ANALOG / AGND', 4.0, 44.0, 1.2, 0),
    ('DIGITAL / DGND', 46.0, 44.0, 1.2, 0),
    ('LM358 VBIAS', 11.0, 24.0, 1.2, 0),
    ('DIV 1.65V', 30.0, 40.0, 1.1, 0),
    ('BLUE PILL 2x20', 56.0, 92.0, 1.2, 0) if False else ('BLUE PILL 2x20', 56.0, 51.0, 1.2, 0),
    ('OLED 1 GND 2 VDD 3 SCL 4 SDA', 44.0, 20.0, 1.0, 0),
    ('UART 3V3 TX RX GND', 8.0, 12.0, 1.0, 0),
    ('SWD 3V3 PA13 PA14 GND', 22.0, 12.0, 1.0, 0),
    ('GEAR0 GEAR1', 58.0, 70.0, 1.1, 0),
    ('LM2596 5V', 52.0, 19.0, 1.1, 0),
    ('BAT IN', 2.0, 24.0, 1.0, 0),
    ('0R AGND-DGND', 30.0, 48.0, 1.0, 0),
]
SILK_LINES = []


def _build_silk_lines():
    # AGND/DGND 分区虚线（间隔短线）
    y = 23.7
    x = 1.0
    while x < 99.0:
        SILK_LINES.append([(x, y), (x + 1.2, y)])
        x += 2.0
    x = 42.5
    y0 = 24.0
    while y0 < 79.0:
        SILK_LINES.append([(x, y0), (x, y0 + 1.2)])
        y0 += 2.0
    # 电解电容极性 + 号（C1/C2/C3）
    for ref in ('C3', 'C1', 'C2'):
        p = PART_BY_REF[ref]
        cx, cy = p['x'] + 1.27, p['y'] - 2.0
        SILK_LINES.append([(cx - 0.5, cy), (cx + 0.5, cy)])
        SILK_LINES.append([(cx, cy - 0.5), (cx, cy + 0.5)])
    # TO-220 一脚标记（U2 脚 1 左侧）
    p = PART_BY_REF['U2']
    SILK_LINES.append([(p['x'] - 1.0, p['y'] + 3.4), (p['x'] + 0.6, p['y'] + 3.4)])
    # BLUE PILL 排母一脚（L1 位置）标记方块
    p = PART_BY_REF['U0']
    cx, cy = p['x'] - 1.9, p['y'] - 1.9
    SILK_LINES.append([(cx - 0.8, cy - 0.8), (cx + 0.8, cy - 0.8)])
    SILK_LINES.append([(cx + 0.8, cy - 0.8), (cx + 0.8, cy + 0.8)])
    SILK_LINES.append([(cx + 0.8, cy + 0.8), (cx - 0.8, cy + 0.8)])
    SILK_LINES.append([(cx - 0.8, cy + 0.8), (cx - 0.8, cy - 0.8)])


_build_silk_lines()


def rot_xy(x, y, rot):
    if rot == 0:   return x, y
    if rot == 90:  return -y, x
    if rot == 180: return -x, -y
    if rot == 270: return y, -x
    raise ValueError(rot)


def part_pads(part):
    fp = FP[part['fp']]
    out = []
    for name, p in fp['pads'].items():
        dx, dy = rot_xy(p['dx'], p['dy'], part['rot'])
        out.append((name, round(part['x'] + dx, 4), round(part['y'] + dy, 4), p))
    return out


def pad_net(part_ref, pad_name):
    for net, pads in NETS.items():
        if f'{part_ref}.{pad_name}' in pads:
            return net
    return None


def all_pads():
    out = []
    for part in PARTS:
        for name, x, y, p in part_pads(part):
            out.append((part['ref'], name, x, y, p, pad_net(part['ref'], name)))
    return out


if __name__ == '__main__':
    seen = {}
    for net, pads in NETS.items():
        for spec in pads:
            assert spec not in seen, f'{spec} 重复分配: {seen[spec]} / {net}'
            seen[spec] = net
    for part in PARTS:
        for name, x, y, p in part_pads(part):
            if p.get('npth'):
                continue
            spec = f"{part['ref']}.{name}"
            assert spec in seen or spec in NO_CONNECT, f'未分配网络: {spec}'
    # 检查元件是否越界
    bw, bh = BOARD['w'], BOARD['h']
    for part in PARTS:
        if part['fp'] == 'mount':
            continue
        for name, x, y, p in part_pads(part):
            assert 0 < x < bw and 0 < y < bh, f"{part['ref']}.{name} 越界 ({x},{y})"
    print('网络自检通过：有网络焊盘 %d，显式不接 %d，元件 %d，网络 %d'
          % (len(seen), len(NO_CONNECT),
             len([p for p in PARTS if p['fp'] != 'mount']), len(NETS)))
