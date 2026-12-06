# -*- coding: utf-8 -*-
"""
B题 单相功率分析仪 · 模拟前端板 V1（严格按用户手绘草图）
板级数据：板框、封装、元件放置、网络表、丝印

本版**只做用户草图上画的东西**，不额外加任何元件：
  - 电压通道：J1(AC) → C104(0.1uF 串在回路) → R1(1k) → T1(SPT204A 一次侧)；
               二次侧 OUT1 → RC(510R burden) → GND，OUT1 直接引到 J3-A1
  - 电流通道：J2(负载回路) → P1/P2 大焊盘（被测电流线从 P1 穿过 CT 的 Φ5 孔再焊到 P2）；
               T2(SCT254AK 穿心式) 二次侧 OUT1 → RD(510R burden) → GND，OUT1 直接引到 J3-A0
  - 偏置：RA/RB = 10k/10k 从 3V3/GND 分压得 1.65V，中点 BIAS 引到 U1 同相输入(3)
  - U1：DIP-8 焊盘**留位不装件**，只把 4 脚接 GND、8 脚接 3V3，其余 6 脚不接网络
  - 输出排针 J3：3V3 / GND / A0(电流) / A1(电压)
"""
import math

BOARD = dict(w=100.0, h=70.0, corner_r=2.0, thickness=1.6, copper=1.0)
EDGE_CLEAR = 0.6          # 板边铜皮距离
GRID = 0.635              # 自动布线栅格

# ---------------------------------------------------------------- 封装库
# pads: name -> dict(dx,dy,drill,pw,ph,shape[,npth])   shape: 'c' 圆
# body: 丝印外框 (x1,y1,x2,y2)，相对元件原点
FP = {}

FP['term2'] = dict(
    desc='KF301-2P 5.08mm 接线端子', pads={
        '1': dict(dx=0, dy=0,   drill=1.3, pw=2.4, ph=2.4, shape='c'),
        '2': dict(dx=0, dy=5.08, drill=1.3, pw=2.4, ph=2.4, shape='c')},
    body=(-7.4, -2.2, 2.6, 7.28), ref_off=(-2.4, 8.6), val_off=(-2.4, -3.6))

FP['hdr1x4'] = dict(
    desc='2.54 单排针 1x4', pads={
        '1': dict(dx=0, dy=0,    drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=0, dy=2.54, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '3': dict(dx=0, dy=5.08, drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '4': dict(dx=0, dy=7.62, drill=1.0, pw=1.8, ph=1.8, shape='c')},
    body=(-1.27, -1.27, 1.27, 8.89), ref_off=(-4.6, 3.2), val_off=(-4.6, 0.6))

FP['spt204a'] = dict(
    desc='SPT204A 电压互感器 19.5x17.5x19mm', pads={
        'IN1':  dict(dx=0,  dy=0,     drill=1.1, pw=2.2, ph=2.2, shape='c'),
        'IN2':  dict(dx=0,  dy=-12.8, drill=1.1, pw=2.2, ph=2.2, shape='c'),
        'OUT2': dict(dx=10, dy=0,     drill=1.1, pw=2.2, ph=2.2, shape='c'),
        'OUT1': dict(dx=10, dy=-12.8, drill=1.1, pw=2.2, ph=2.2, shape='c')},
    body=(-4.75, -16.15, 14.75, 1.35), ref_off=(5.0, 3.4), val_off=(5.0, -18.4))

# SCT254AK：穿心式，中心 Φ5 NPTH 穿线孔，4 个引脚（2 NC + OUT1/OUT2）
FP['sct254ak'] = dict(
    desc='SCT254AK 穿心式电流互感器 19.5x18 Φ5', pads={
        'NC1':  dict(dx=-8.25, dy=5.6,  drill=1.1, pw=2.2, ph=2.2, shape='c'),
        'NC2':  dict(dx=-8.25, dy=-5.6, drill=1.1, pw=2.2, ph=2.2, shape='c'),
        'OUT1': dict(dx=8.25,  dy=6.5,  drill=1.1, pw=2.2, ph=2.2, shape='c'),
        'OUT2': dict(dx=8.25,  dy=-6.5, drill=1.1, pw=2.2, ph=2.2, shape='c'),
        'HOLE': dict(dx=0, dy=0, drill=5.0, pw=0.0, ph=0.0, shape='c', npth=True)},
    body=(-9.75, -9.0, 9.75, 9.0), ref_off=(0.0, 11.6), val_off=(0.0, -12.6))

FP['dip8'] = dict(
    desc='DIP-8 焊盘（留位不装件）', pads={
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
    desc='径向电容 2.54mm', pads={
        '1': dict(dx=0, dy=0,    drill=0.8, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=0, dy=2.54, drill=0.8, pw=1.8, ph=1.8, shape='c')},
    body=(-2.5, -0.3, 2.5, 2.84), ref_off=(3.4, 1.27), val_off=(-3.4, 1.27))

FP['looppad'] = dict(
    desc='电流线大焊盘 Φ3.0/Φ1.2', pads={
        '1': dict(dx=0, dy=0, drill=1.2, pw=3.0, ph=3.0, shape='c')},
    body=(-2.2, -2.2, 2.2, 2.2), ref_off=(0.0, 3.9), val_off=(0.0, -4.4))

FP['mount'] = dict(
    desc='M3 安装孔 Φ3.2 (NPTH)', pads={
        'M': dict(dx=0, dy=0, drill=3.2, pw=0.0, ph=0.0, shape='c', npth=True)},
    body=(-3.2, -3.2, 3.2, 3.2), ref_off=(0, 0), val_off=(0, 0))

# ---------------------------------------------------------------- 元件放置
# 坐标单位 mm，板左下角为原点；rot: 0/90/180/270（逆时针）
PARTS = [
    # ---- 电压通道 ----
    dict(ref='J1',   val='V IN',     fp='term2',   x=12.0,  y=54.0,  rot=0),
    dict(ref='C104', val='0.1uF',    fp='radC',    x=24.0,  y=59.08, rot=0),
    dict(ref='R1',   val='1k',       fp='axR',     x=30.0,  y=61.62, rot=0),
    dict(ref='T1',   val='SPT204A',  fp='spt204a', x=48.0,  y=60.0,  rot=0),
    dict(ref='RC',   val='510R',     fp='axR',     x=66.0,  y=42.0,  rot=0),
    # ---- 电流通道 ----
    dict(ref='J2',   val='I IN',     fp='term2',   x=12.0,  y=20.0,  rot=0),
    dict(ref='P1',   val='I LOOP',   fp='looppad', x=34.0,  y=22.0,  rot=0),
    dict(ref='P2',   val='I LOOP',   fp='looppad', x=62.0,  y=22.0,  rot=0),
    dict(ref='T2',   val='SCT254AK', fp='sct254ak', x=48.0, y=22.0,  rot=0),
    dict(ref='RD',   val='510R',     fp='axR',     x=68.0,  y=30.0,  rot=0),
    # ---- 偏置 ----
    dict(ref='RA',   val='10k',      fp='axR',     x=24.0,  y=7.0,   rot=90),
    dict(ref='RB',   val='10k',      fp='axR',     x=34.0,  y=7.0,   rot=90),
    # ---- 运放留位（DIP-8 焊盘，不装件）----
    dict(ref='U1',   val='LM358 DNP', fp='dip8',   x=70.0,  y=12.0,  rot=0),
    # ---- 输出排针 3V3/GND/A0/A1 ----
    dict(ref='J3',   val='OUT',      fp='hdr1x4',  x=88.0,  y=44.0,  rot=0),
    # ---- 安装孔 ----
    dict(ref='H1',   val='M3',       fp='mount',   x=4.0,   y=4.0,   rot=0),
    dict(ref='H2',   val='M3',       fp='mount',   x=96.0,  y=4.0,   rot=0),
    dict(ref='H3',   val='M3',       fp='mount',   x=4.0,   y=66.0,  rot=0),
    dict(ref='H4',   val='M3',       fp='mount',   x=96.0,  y=66.0,  rot=0),
]

PART_BY_REF = {p['ref']: p for p in PARTS}

# ---------------------------------------------------------------- 网络表（严格按用户清单）
NETS = {
    # 电压通道一次侧
    'V_L':   ['J1.2', 'C104.1'],            # AC 输入 → C104
    'V_F':   ['C104.2', 'R1.1'],            # C104 → 1k 限流
    'V_PRI': ['R1.2', 'T1.IN1'],            # 1k → VT 一次侧
    'V_N':   ['J1.1', 'T1.IN2'],            # AC 回线 → VT 一次侧另一端
    # 电压通道二次侧
    'VSIG':  ['T1.OUT1', 'RC.1', 'J3.4'],   # 二次 → 510R burden → A1
    # 电流通道
    'CT1':   ['T2.OUT1', 'RD.1', 'J3.3'],   # CT 二次 → 510R burden → A0
    'I_LOOP1': ['J2.1', 'P1.1'],            # 负载电流线（P1 侧，2.5mm 走线）
    'I_LOOP2': ['J2.2', 'P2.1'],            # 负载电流线（P2 侧，2.5mm 走线）
    # 偏置 / 电源 / 地
    'BIAS':  ['RA.2', 'RB.1', 'U1.3'],      # 1.65V → 运放同相输入（留位）
    '3V3':   ['J3.1', 'RA.1', 'U1.8'],
    'GND':   ['T1.OUT2', 'RC.2', 'RD.2', 'RB.2', 'J3.2', 'U1.4', 'T2.OUT2'],
}

# 不走自动布线的网络：手动给折线（负载电流 2.5mm 大电流走线）
MANUAL_ROUTES = {
    'I_LOOP1': [dict(layer=0, w=2.5, pts=[(12.0, 20.0), (12.0, 22.0), (34.0, 22.0)])],
    'I_LOOP2': [dict(layer=0, w=2.5, pts=[(12.0, 25.08), (16.0, 25.08),
                                          (16.0, 35.0), (62.0, 35.0), (62.0, 22.0)])],
}

# 网络属性（未列出的按 DEFAULT_TRACK_W）
NET_CLASS = {
    'GND':  dict(width=0.5, pour=True),
    '3V3':  dict(width=0.5),
    'I_LOOP1': dict(width=2.5),
    'I_LOOP2': dict(width=2.5),
}
DEFAULT_TRACK_W = 0.30

CLEARANCE = 0.25          # 铜皮间距（嘉立创 2 层工艺常规值）
PAD_CLEAR = 0.25          # 焊盘与走线间距
VIA_DRILL = 0.45
VIA_PAD = 0.90

# ---------------------------------------------------------------- 丝印文字（ASCII，5x7 笔画字体）
SILK_TEXT = [
    ('V IN 0.5~50V', 7.0, 46.6, 1.4, 0),
    ('I IN', 7.0, 13.4, 1.4, 0),
    ('T1 SPT204A', 42.0, 64.8, 1.3, 0),
    ('CT SCT254AK', 34.0, 8.8, 1.2, 0),
    ('THRU', 52.0, 8.8, 1.2, 0),
    ('U1 LM358 DNP', 63.5, 16.2, 1.2, 0),
    ('3V3 GND A0 A1', 73.0, 55.4, 1.3, 0),
    ('2026 CUP B FRONT-END', 33.0, 4.2, 1.4, 0),
]

# 额外丝印线段（绝对坐标）：CT 穿线箭头 + 中心孔标识圆
SILK_LINES = []


def _build_silk_lines():
    t2 = PART_BY_REF['T2']
    cx, cy = t2['x'], t2['y']
    # 穿线箭头：从上方指向中心孔
    SILK_LINES.append([(cx + 5.4, cy + 11.0), (cx + 5.4, cy + 4.2)])
    SILK_LINES.append([(cx + 4.2, cy + 5.4), (cx + 5.4, cy + 4.0), (cx + 6.6, cy + 5.4)])
    # 中心 Φ5 孔外圈（8 段折线近似）
    r = 3.4
    n = 8
    for k in range(n):
        a1 = 2 * math.pi * k / n
        a2 = 2 * math.pi * (k + 1) / n
        SILK_LINES.append([(cx + r * math.cos(a1), cy + r * math.sin(a1)),
                           (cx + r * math.cos(a2), cy + r * math.sin(a2))])


_build_silk_lines()


def rot_xy(x, y, rot):
    if rot == 0:   return x, y
    if rot == 90:  return -y, x
    if rot == 180: return -x, -y
    if rot == 270: return y, -x
    raise ValueError(rot)


def part_pads(part):
    """返回 [(padname, abs_x, abs_y, pad_dict)]"""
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
    """[(ref, padname, x, y, pad_dict, net)]"""
    out = []
    for part in PARTS:
        for name, x, y, p in part_pads(part):
            out.append((part['ref'], name, x, y, p, pad_net(part['ref'], name)))
    return out


def net_pads(net):
    return [item for item in all_pads() if item[5] == net]


# 明确"不接网络"的焊盘（DIP-8 留位其余 6 脚 + CT 的 2 个 NC 脚）
NO_CONNECT = {'U1.1', 'U1.2', 'U1.5', 'U1.6', 'U1.7', 'T2.NC1', 'T2.NC2'}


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
    print('网络表自检通过，有网络焊盘数 =', len(seen), ' 显式不接 =', len(NO_CONNECT))
    print('元件数 =', len([p for p in PARTS if p['fp'] != 'mount']),
          '（另安装孔', len([p for p in PARTS if p['fp'] == 'mount']), '）')
    print('网络数 =', len(NETS))
