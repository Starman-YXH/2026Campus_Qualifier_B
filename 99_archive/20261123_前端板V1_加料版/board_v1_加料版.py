# -*- coding: utf-8 -*-
"""
B题 单相功率分析仪 · 模拟前端板 V1
板级数据：板框、封装、元件放置、网络表、丝印

设计要点（与讲义 §7 / 器件手册一致）：
  - 电压通道：SPT204A（1:1 电流型 VT），一次侧 24k 限流（50V→2.08mA），
              二次侧 470Ω burden（手册要求 <500Ω），1uF 隔直 + 1M 偏置 1.65V，MCP6002 跟随
  - 电流通道：SCT254AK（5A/2.5mA，1:2000）二次侧经 J4 飞线接入，390Ω burden（手册 <400Ω），
              1uF 隔直 + 1M 偏置，MCP6002 跟随
  - 输出：1k + 33nF 抗混叠（fc≈4.8kHz），BAT85 双钳位，进 STM32 双 ADC
  - 3.3V 由 F103 板经 J3 提供，与 ADC 基准同源（比例式）
"""
import math

BOARD = dict(w=120.0, h=80.0, corner_r=2.0, thickness=1.6, copper=1.0)
EDGE_CLEAR = 0.6          # 板边铜皮距离
GRID = 0.635              # 自动布线栅格

# ---------------------------------------------------------------- 封装库
# pads: name -> dict(dx,dy,drill,pw,ph,shape)   shape: 'c' 圆 / 'o' 椭圆
# body: 丝印外框 (x1,y1,x2,y2)，相对元件原点
# text: 参考坐标与器件名偏移
FP = {}

FP['term2'] = dict(
    desc='KF301-2P 5.08mm 接线端子', pads={
        '1': dict(dx=0, dy=0,   drill=1.3, pw=2.4, ph=2.4, shape='c'),
        '2': dict(dx=0, dy=5.08, drill=1.3, pw=2.4, ph=2.4, shape='c')},
    body=(-7.4, -2.2, 2.6, 7.28), ref_off=(-2.4, 8.6), val_off=(-2.4, -3.6))

FP['hdr1x2'] = dict(
    desc='2.54 单排针 1x2', pads={
        '1': dict(dx=0, dy=0,    drill=1.0, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=0, dy=2.54, drill=1.0, pw=1.8, ph=1.8, shape='c')},
    body=(-1.27, -1.27, 1.27, 3.81), ref_off=(2.2, -0.4), val_off=(2.2, 2.1))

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

FP['dip8'] = dict(
    desc='DIP-8 插座 / MCP6002-I/P', pads={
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
    desc='径向电容 2.54mm (CBB/瓷片/电解)', pads={
        '1': dict(dx=0, dy=0,    drill=0.8, pw=1.8, ph=1.8, shape='c'),
        '2': dict(dx=0, dy=2.54, drill=0.8, pw=1.8, ph=1.8, shape='c')},
    body=(-2.5, -0.3, 2.5, 2.84), ref_off=(3.4, 1.27), val_off=(-3.4, 1.27))

FP['do35'] = dict(
    desc='DO-35 二极管 (7.62mm)', pads={
        'A': dict(dx=0, dy=0, drill=0.8, pw=1.8, ph=1.8, shape='c'),
        'K': dict(dx=7.62, dy=0, drill=0.8, pw=1.8, ph=1.8, shape='c')},
    body=(1.9, -0.95, 5.72, 0.95), ref_off=(3.81, 2.6), val_off=(3.81, -2.7))

FP['tp'] = dict(
    desc='测试点 Φ1.8', pads={
        '1': dict(dx=0, dy=0, drill=0.9, pw=1.8, ph=1.8, shape='c')},
    body=(-1.3, -1.3, 1.3, 1.3), ref_off=(2.2, 1.4), val_off=(2.2, -0.9))

FP['mount'] = dict(
    desc='M3 安装孔 Φ3.2 (NPTH)', pads={
        'M': dict(dx=0, dy=0, drill=3.2, pw=0.0, ph=0.0, shape='c', npth=True)},
    body=(-3.2, -3.2, 3.2, 3.2), ref_off=(0, 0), val_off=(0, 0))

# ---------------------------------------------------------------- 元件放置
# 坐标单位 mm，板左下角为原点；rot: 0/90/180/270（逆时针）
PARTS = [
    # ---- 电压通道 ----
    dict(ref='J1',  val='V IN',    fp='term2',   x=12.0,  y=64.0,  rot=0),
    dict(ref='R1',  val='12k',     fp='axR',     x=18.0,  y=69.08, rot=0),
    dict(ref='R2',  val='12k',     fp='axR',     x=18.0,  y=58.0,  rot=0),
    dict(ref='T1',  val='SPT204A', fp='spt204a', x=38.0,  y=71.0,  rot=0),
    dict(ref='RB1', val='470R',    fp='axR',     x=56.0,  y=52.0,  rot=0),
    dict(ref='C1',  val='1uF',     fp='radC',    x=54.0,  y=45.0,  rot=0),
    # ---- 电流通道 ----
    dict(ref='J4',  val='CT IN',   fp='hdr1x2',  x=12.0,  y=16.0,  rot=90),
    dict(ref='RB2', val='390R',    fp='axR',     x=20.0,  y=16.0,  rot=0),
    dict(ref='C3',  val='1uF',     fp='radC',    x=50.0,  y=14.0,  rot=0),
    # ---- 运放 ----
    dict(ref='U1',  val='MCP6002', fp='dip8',    x=74.0,  y=50.0,  rot=0),
    dict(ref='R4',  val='1k',      fp='axR',     x=74.0,  y=56.0,  rot=90),
    dict(ref='C2',  val='33nF',    fp='radC',    x=84.0,  y=60.0,  rot=0),
    dict(ref='D1',  val='BAT85',   fp='do35',    x=90.0,  y=66.0,  rot=0),
    dict(ref='D2',  val='BAT85',   fp='do35',    x=90.0,  y=58.0,  rot=0),
    dict(ref='R6',  val='1k',      fp='axR',     x=84.0,  y=36.0,  rot=90),
    dict(ref='C4',  val='33nF',    fp='radC',    x=92.0,  y=32.0,  rot=0),
    dict(ref='D3',  val='BAT85',   fp='do35',    x=98.0,  y=40.0,  rot=0),
    dict(ref='D4',  val='BAT85',   fp='do35',    x=98.0,  y=28.0,  rot=0),
    # ---- 偏置 / 基准 ----
    dict(ref='R3',  val='1M',      fp='axR',     x=56.0,  y=36.0,  rot=0),
    dict(ref='R5',  val='1M',      fp='axR',     x=56.0,  y=24.0,  rot=0),
    dict(ref='R7',  val='10k',     fp='axR',     x=44.0,  y=28.0,  rot=90),
    dict(ref='R8',  val='10k',     fp='axR',     x=44.0,  y=14.0,  rot=90),
    dict(ref='C5',  val='100nF',   fp='radC',    x=36.0,  y=24.0,  rot=0),
    dict(ref='C6',  val='100nF',   fp='radC',    x=68.6,  y=52.0,  rot=0),
    dict(ref='C7',  val='1uF',     fp='radC',    x=68.6,  y=58.0,  rot=0),
    # ---- 调试测试点 ----
    dict(ref='TP1', val='ADCV',    fp='tp',      x=86.0,  y=72.0,  rot=0),
    dict(ref='TP2', val='ADCI',    fp='tp',      x=94.0,  y=22.0,  rot=0),
    dict(ref='TP3', val='VREF',    fp='tp',      x=36.0,  y=32.0,  rot=0),
    dict(ref='TP4', val='GND',     fp='tp',      x=30.0,  y=10.0,  rot=0),
    # ---- 输出排针 ----
    dict(ref='J3',  val='OUT',     fp='hdr1x4',  x=110.0, y=52.0,  rot=270),
    # ---- 安装孔 ----
    dict(ref='H1',  val='M3',      fp='mount',   x=4.0,   y=4.0,   rot=0),
    dict(ref='H2',  val='M3',      fp='mount',   x=116.0, y=4.0,   rot=0),
    dict(ref='H3',  val='M3',      fp='mount',   x=4.0,   y=76.0,  rot=0),
    dict(ref='H4',  val='M3',      fp='mount',   x=116.0, y=76.0,  rot=0),
]

PART_BY_REF = {p['ref']: p for p in PARTS}

# ---------------------------------------------------------------- 网络表
NETS = {
    # 电压通道一次侧
    'V_INP': ['J1.2', 'R1.1'],            # 副边 L
    'V_MID': ['R1.2', 'R2.1'],            # 24k 中点
    'V_PRI': ['R2.2', 'T1.IN2'],          # 限流后进 VT 一次侧
    'V_N':   ['J1.1', 'T1.IN1'],          # 副边 N
    # 电压通道二次侧
    'VB1':   ['T1.OUT1', 'RB1.1', 'C1.2'],
    'VOP':   ['C1.1', 'U1.3', 'R3.1'],
    'VOUT':  ['U1.1', 'U1.2', 'R4.1'],
    'ADCV':  ['R4.2', 'C2.2', 'D1.A', 'D2.K', 'TP1.1', 'J3.3'],
    # 电流通道（CT 二次侧经 J4 飞线）
    'CT1':   ['J4.1', 'RB2.1', 'C3.1'],
    'IOP':   ['C3.2', 'U1.5', 'R5.1'],
    'IOUT':  ['U1.7', 'U1.6', 'R6.2'],
    'ADCI':  ['R6.1', 'C4.2', 'D3.A', 'D4.K', 'TP2.1', 'J3.4'],
    # 基准 / 电源 / 地
    'VREF':  ['R3.2', 'R5.2', 'R7.1', 'R8.2', 'C5.2', 'TP3.1'],
    '3V3':   ['J3.1', 'U1.8', 'R7.2', 'D1.K', 'D3.K', 'C6.1', 'C7.1'],
    'GND':   ['J3.2', 'J4.2', 'U1.4', 'RB1.2', 'RB2.2', 'R8.1', 'C2.1', 'C4.1',
              'C5.1', 'C6.2', 'C7.2', 'D2.A', 'D4.A', 'T1.OUT2', 'TP4.1'],
}

# 网络属性
NET_CLASS = {
    'GND':  dict(width=0.5, pour=True),
    '3V3':  dict(width=0.5, pour=False),
    'VREF': dict(width=0.4, pour=False),
    'V_INP': dict(width=0.5), 'V_N': dict(width=0.5),
    'V_PRI': dict(width=0.5), 'V_MID': dict(width=0.5),
    'VB1': dict(width=0.4), 'CT1': dict(width=0.4),
}
DEFAULT_TRACK_W = 0.30

CLEARANCE = 0.25          # 铜皮间距（嘉立创 2 层工艺常规值）
PAD_CLEAR = 0.25          # 焊盘与走线间距
VIA_DRILL = 0.45
VIA_PAD = 0.90

# ---------------------------------------------------------------- 丝印文字（ASCII，5x7 笔画字体）
SILK_TEXT = [
    ('V IN  (0.5~50V)', 20.0, 62.4, 1.3, 0),
    ('T1  SPT204A',     44.0, 60.6, 1.2, 0),
    ('CT IN',           15.0, 12.6, 1.3, 0),
    ('J4  SCT254AK 2nd', 22.0, 12.2, 1.1, 0),
    ('U1  MCP6002',     76.5, 44.5, 1.1, 0),
    ('VREF 1.65V',      33.0, 28.6, 1.1, 0),
    ('3V3  GND  A0  A1', 100.0, 62.2, 1.2, 0),
    ('B  T  P  A 2026  FRONT-END V1', 33.0, 5.2, 1.6, 0),
    ('R5 1M',           58.0, 21.2, 1.0, 0),
]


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
    out = []
    for item in all_pads():
        if item[5] == net:
            out.append(item)
    return out


if __name__ == '__main__':
    # 自检：网络表引用的焊盘必须存在；焊盘不能重复分配
    seen = {}
    for net, pads in NETS.items():
        for spec in pads:
            assert spec not in seen, f'{spec} 重复分配: {seen[spec]} / {net}'
            seen[spec] = net
    for part in PARTS:
        for name, x, y, p in part_pads(part):
            if p.get('npth'):
                continue
            assert f"{part['ref']}.{name}" in seen, f"未分配网络: {part['ref']}.{name}"
    print('网络表自检通过，焊盘数 =', len(seen))
    print('元件数 =', len(PARTS))
