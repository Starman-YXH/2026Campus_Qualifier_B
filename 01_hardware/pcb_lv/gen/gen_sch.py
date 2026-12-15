# -*- coding: utf-8 -*-
"""
弱电（低压）板 V1 原理图（A3）：接线图 + 引脚图 + 网络表
严格对应 board.py 的网络表，供装配/接线核对。
"""
import os
import board as B

FONT = "Microsoft YaHei, SimHei, sans-serif"
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'schematic'))
W, H = 420.0, 297.0
CONNECTED = {s: n for n, pads in B.NETS.items() for s in pads}


class Svg:
    def __init__(self):
        self.el = []

    def rect(self, x, y, w, h, fill='#fff', stroke='#123', sw=0.25, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        self.el.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" '
                       f'stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def line(self, x1, y1, x2, y2, stroke='#123', sw=0.2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        self.el.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
                       f'stroke-width="{sw}"{d}/>')

    def text(self, x, y, s, size=2.2, fill='#123', anchor='start', bold=False):
        s = s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        b = ' font-weight="bold"' if bold else ''
        self.el.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
                       f'text-anchor="{anchor}"{b}>{s}</text>')

    def dot(self, x, y, r=0.4, fill='#123'):
        self.el.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')

    def ground(self, x, y, label, color):
        self.line(x, y, x, y + 3.0, sw=0.3)
        self.line(x - 2.0, y + 3.0, x + 2.0, y + 3.0, sw=0.3)
        self.line(x - 1.3, y + 4.1, x + 1.3, y + 4.1, sw=0.3)
        self.line(x - 0.6, y + 5.2, x + 0.6, y + 5.2, sw=0.3)
        self.text(x + 2.6, y + 4.8, label, 1.8, color)

    def svg(self):
        body = '\n'.join(self.el)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" '
                f'viewBox="0 0 {W} {H}">\n<rect x="0" y="0" width="{W}" height="{H}" fill="#fff"/>\n'
                f'{body}\n</svg>')


def net_color(net):
    if net == 'AGND':
        return '#0b6b3a'
    if net == 'DGND':
        return '#444'
    if net in ('5V', '3V3', 'VIN', 'SW'):
        return '#a03000'
    if net and net.startswith('ADC'):
        return '#004a9f'
    return '#123'


def block(g, x, y, w, h, title):
    g.rect(x, y, w, h, fill='#f8fbff')
    g.rect(x, y, w, 6.6, fill='#dceaf7')
    g.text(x + 2, y + 4.7, title, 2.4, '#0b2b4a', bold=True)


def pin_row(g, x, y, name, num, net, side='l'):
    col = net_color(net) if net else '#c00'
    if side == 'l':
        g.dot(x, y)
        g.line(x, y, x + 3.0, y, stroke=col, sw=0.22)
        g.text(x + 3.8, y + 0.75, name, 1.75, '#333')
        g.text(x + 13.5, y + 0.75, num, 1.3, '#999')
        g.text(x + 19.0, y + 0.75, net or 'NC', 1.7, col)
    else:
        g.dot(x, y)
        g.line(x - 3.0, y, x, y, stroke=col, sw=0.22)
        g.text(x - 3.8, y + 0.75, name, 1.75, '#333', anchor='end')
        g.text(x - 13.5, y + 0.75, num, 1.3, '#999', anchor='end')
        g.text(x - 19.0, y + 0.75, net or 'NC', 1.7, col, anchor='end')


def build():
    g = Svg()

    g.text(12, 11, '2026 电赛校赛 B 题 · 单相功率分析仪 · 弱电（低压）板 V1.1 — 原理图 / 接线图',
           4.8, '#0b2b4a', bold=True)
    g.text(12, 17.5, '板框 100×80mm ｜ 2 层 ｜ 1.6mm ｜ 蓝丸 STM32F103C8T6 + LM358 偏置 + LM2596-5.0 离散电源 ｜ 依据《PCB 设计指南》第 5 节',
           2.1, '#555')

    # ---------- J5p ----------
    jx, jy, jw = 12, 26, 92
    block(g, jx, jy, jw, 50, 'J5p  2×5 排母（接强电板）')
    names = [('1', 'V1P'), ('3', 'I1P'), ('5', 'V2P'), ('7', 'I2P'), ('9', 'NC'),
             ('2', 'VBIAS'), ('4', 'VBIAS'), ('6', 'VBIAS'), ('8', 'VBIAS'), ('10', 'NC')]
    for k, (pn, note) in enumerate(names):
        col, row = k // 5, k % 5
        px, py = jx + 6 + col * 36, jy + 13 + row * 6.4
        net = CONNECTED.get('J5p.' + pn)
        g.dot(px, py)
        g.text(px + 1.6, py + 0.75, pn, 1.65, '#999')
        g.line(px, py, px + 7, py, stroke=net_color(net), sw=0.22)
        g.text(px + 8, py + 0.75, net or note, 1.7, net_color(net))
    g.text(jx + 2, jy + 44, 'P 端→ADC；N 端=VBIAS(1.65V 星形)；9/10 空', 1.7, '#666')

    # ---------- U1 ----------
    ux, uy, uw = 12, 82, 92
    block(g, ux, uy, uw, 44, 'U1  LM358（5V / VBIAS 跟随器）')
    fn = {'1': 'OUT1', '2': 'IN1−', '3': 'IN1+', '4': 'GND'}
    for k, pn in enumerate(['1', '2', '3', '4']):
        py = uy + 13 + k * 6.2
        net = CONNECTED.get('U1.' + pn)
        g.dot(ux + 6, py)
        g.text(ux + 4.6, py + 0.75, pn, 1.65, '#999', anchor='end')
        g.line(ux + 6, py, ux + 24, py, stroke=net_color(net), sw=0.22)
        g.text(ux + 25, py + 0.75, net, 1.75, net_color(net))
        g.text(ux + 45, py + 0.75, fn[pn], 1.6, '#888')
    g.text(ux + 2, uy + 38, '5/6/7 脚（第二运放）不接；8 脚接 5V', 1.7, '#666')

    # ---------- 偏置 ----------
    dx0, dy0, dw = 12, 132, 92
    block(g, dx0, dy0, dw, 44, '偏置：3V3 → R6 → DIV → R7 → AGND')
    g.text(dx0 + 3, dy0 + 13, 'R6 10k ｜ R7 10k', 1.8, '#333')
    g.text(dx0 + 3, dy0 + 18.5, 'C3 10µF(+) ‖ C4 100nF', 1.8, '#333')
    g.line(dx0 + 3, dy0 + 24, dx0 + 45, dy0 + 24, stroke='#004a9f', sw=0.3)
    g.text(dx0 + 46, dy0 + 25, 'DIV = 1.65V', 1.8, '#004a9f')
    g.text(dx0 + 3, dy0 + 30, 'DIV → U1 脚3（IN1+）与 TP3', 1.7, '#004a9f')
    g.text(dx0 + 3, dy0 + 35, 'VBIAS = U1 脚1=脚2 → J5p 2/4/6/8、TP4', 1.7, '#0b6b3a')
    g.text(dx0 + 3, dy0 + 40, 'C3 正极接 DIV、负极接 AGND（有极性）', 1.7, '#8a2b00')

    # ---------- J6 ----------
    j6x, j6y, j6w = 12, 182, 92
    block(g, j6x, j6y, j6w, 40, 'J6  UART（1×4 排针）')
    j6fn = {'1': '3V3', '2': 'PA9', '3': 'PA10', '4': 'DGND'}
    for k, pn in enumerate(['1', '2', '3', '4']):
        py = j6y + 12 + k * 6.4
        net = CONNECTED.get('J6.' + pn)
        g.dot(j6x + 6, py)
        g.text(j6x + 4.6, py + 0.75, pn, 1.65, '#999', anchor='end')
        g.line(j6x + 6, py, j6x + 22, py, stroke=net_color(net), sw=0.22)
        g.text(j6x + 23, py + 0.75, net, 1.75, net_color(net))
        g.text(j6x + 42, py + 0.75, j6fn[pn], 1.55, '#888')
    g.text(j6x + 2, j6y + 35.5, '115200 8N1，TX/RX 交叉接 USB-TTL', 1.65, '#666')

    # ---------- U0 ----------
    bx, by, bw = 112, 26, 160
    rows = 5.35
    block(g, bx, by, bw, 15 + 20 * rows, 'U0  蓝丸 STM32F103C8T6（2×20 排母，排距 17.78 / 针距 2.54）')
    g.text(bx + 6, by + 11.5, '左排 1→20（从上到下）', 1.7, '#0b6b3a')
    g.text(bx + bw - 6, by + 11.5, '右排 1→20（从上到下）', 1.7, '#0b6b3a', anchor='end')
    left = ['PB12', 'PB13', 'PB14', 'PB15', 'PA8', 'PA9', 'PA10', 'PA11', 'PA12', 'PA15',
            'PB3', 'PB4', 'PB5', 'PB6', 'PB7', 'PB8', 'PB9', '5V', 'GND', '3V3']
    right = ['GND', 'GND', '3V3', 'NRST', 'PB11', 'PB10', 'PB1', 'PB0', 'PA7', 'PA6',
             'PA5', 'PA4', 'PA3', 'PA2', 'PA1', 'PA0', 'PC15', 'PC14', 'PC13', 'VBAT']
    for i in range(20):
        yy = by + 17 + i * rows
        ln = CONNECTED.get('U0.L%d' % (i + 1))
        rn = CONNECTED.get('U0.R%d' % (i + 1))
        pin_row(g, bx + 3, yy, left[i], 'L%d' % (i + 1), ln, 'l')
        pin_row(g, bx + bw - 3, yy, right[i], 'R%d' % (i + 1), rn, 'r')
        g.line(bx + 44, yy, bx + bw - 44, yy, stroke='#e4e8ee', sw=0.12)

    # ---------- OLED ----------
    ox, oy, ow = 112, 156, 74
    block(g, ox, oy, ow, 40, 'OLED（1×4 排母）')
    ofn = {'1': 'DGND', '2': '3V3', '3': 'PB8', '4': 'PB9'}
    for k, pn in enumerate(['1', '2', '3', '4']):
        py = oy + 12 + k * 6.4
        net = CONNECTED.get('OLED.' + pn)
        g.dot(ox + 6, py)
        g.text(ox + 4.6, py + 0.75, pn, 1.65, '#999', anchor='end')
        g.line(ox + 6, py, ox + 20, py, stroke=net_color(net), sw=0.22)
        g.text(ox + 21, py + 0.75, net, 1.75, net_color(net))
        g.text(ox + 40, py + 0.75, ofn[pn], 1.55, '#888')

    # ---------- J7 ----------
    j7x, j7y, j7w = 190, 156, 82
    block(g, j7x, j7y, j7w, 40, 'J7  SWD（1×4 排针）')
    j7fn = {'1': '3V3', '2': 'PA13', '3': 'PA14', '4': 'DGND'}
    for k, pn in enumerate(['1', '2', '3', '4']):
        py = j7y + 12 + k * 6.4
        net = CONNECTED.get('J7.' + pn)
        col = net_color(net) if net else '#c00'
        g.dot(j7x + 6, py)
        g.text(j7x + 4.6, py + 0.75, pn, 1.65, '#999', anchor='end')
        g.line(j7x + 6, py, j7x + 20, py, stroke=col, sw=0.22)
        g.text(j7x + 21, py + 0.75, net or ('PA13/PA14 悬空'), 1.75, col)
    g.text(j7x + 2, j7y + 33, 'PA13/PA14 焊盘不连板内网 →', 1.65, '#c00')
    g.text(j7x + 2, j7y + 37, '装好后飞 2 根线到蓝丸底部 4 针', 1.65, '#c00')

    # ---------- 电源 ----------
    px0, py0, pw = 280, 26, 128
    block(g, px0, py0, pw, 84, '电源：J8(7.4V) → LM2596-5.0 → 5V')
    chain = [
        ('J8', 'KF301-2P  1=+VIN  2=DGND'),
        ('C1', '220µF/25V  (+ 接 VIN)'),
        ('U2', 'LM2596-5.0 TO-220-5  1=VIN 2=SW 3=GND 4=FB 5=ON/OFF'),
        ('L1', '100µH  SW → 5V'),
        ('C2', '220µF/10V  (+ 接 5V)'),
        ('D9', 'SS34  阳极=DGND，阴极=SW'),
    ]
    y = py0 + 14
    for (ref, desc) in chain:
        g.rect(px0 + 3, y - 4.6, pw - 6, 8.2, fill='#fff8ee', stroke='#c96', sw=0.25)
        g.text(px0 + 5, y + 0.8, ref, 2.2, '#a03000', bold=True)
        g.text(px0 + 17, y + 0.8, desc, 1.5, '#333')
        y += 9.9
    g.text(px0 + 3, py0 + 74, '5V → 蓝丸 L18 / U1 脚8 / OLED VDD / TP1', 1.6, '#a03000')
    g.text(px0 + 3, py0 + 78.5, '3V3 由蓝丸板载 LDO；开关回路面积要小、远离模拟区', 1.6, '#666')

    # ---------- 档位 ----------
    gx, gy, gw = 280, 116, 128
    block(g, gx, gy, gw, 50, '档位跳线 JP2 / JP3')
    for k, (ref, pn) in enumerate([('JP2', '1'), ('JP2', '2'), ('JP2', '3'),
                                   ('JP3', '1'), ('JP3', '2'), ('JP3', '3')]):
        py = gy + 12 + k * 5.3
        net = CONNECTED.get(ref + '.' + pn)
        g.text(gx + 3, py + 0.75, '%s-%s' % (ref, pn), 1.65, '#333')
        g.line(gx + 14, py, gx + 24, py, stroke=net_color(net), sw=0.22)
        g.text(gx + 25, py + 0.75, net, 1.7, net_color(net))
    g.text(gx + 3, gy + 45, '00=50V / 01=5V / 10=220V；换档必须断电', 1.65, '#666')

    # ---------- 电池 ----------
    bx8, by8, bw8 = 280, 172, 128
    block(g, bx8, by8, bw8, 26, 'J8  电池（KF301-2P）')
    for k, pn in enumerate(['1', '2']):
        py = by8 + 12 + k * 6.4
        net = CONNECTED.get('J8.' + pn)
        g.dot(bx8 + 6, py)
        g.text(bx8 + 4.6, py + 0.75, pn, 1.65, '#999', anchor='end')
        g.line(bx8 + 6, py, bx8 + 22, py, stroke=net_color(net), sw=0.22)
        g.text(bx8 + 23, py + 0.75, net, 1.75, net_color(net))

    # ---------- 测试点 ----------
    tx, ty, tw = 280, 204, 128
    block(g, tx, ty, tw, 44, '测试盘 TP1~TP7（Φ1.8 裸铜）')
    tps = [('TP1', '5V'), ('TP2', '3V3'), ('TP3', 'DIV'), ('TP4', 'VBIAS'),
           ('TP5', 'PA4/ADC0'), ('TP6', 'PA5/ADC1'), ('TP7', 'AGND')]
    for k, (ref, nm) in enumerate(tps):
        col, row = k % 4, k // 4
        px, py = tx + 6 + col * 30, ty + 14 + row * 9.5
        g.dot(px, py, 1.0, '#c60')
        g.text(px + 2, py + 0.75, '%s=%s' % (ref, nm), 1.65, '#333')
    g.text(tx + 3, ty + 38, '上电自检：5V≈5.0V、3V3≈3.3V、DIV/VBIAS≈1.65V、PA4~PA7 静态≈1.65V',
           1.55, '#555')

    # ---------- 地说明 ----------
    yx, yy, yw = 12, 228, 290
    block(g, yx, yy, yw, 34, '地：AGND 与 DGND 仅在 P_LINK（0Ω）单点相连')
    g.text(yx + 3, yy + 12, 'AGND（左侧模拟区铺铜）：R7 下端、C3−、C4.2、U1 脚4、TP7、P_LINK-1', 1.7, '#0b6b3a')
    g.text(yx + 3, yy + 17, 'DGND（其余铺铜）：蓝丸 GND、OLED GND、J6/J7 GND、J8-2、C1−、C2−、D9 阳极、U2-3/5、JP2-3、JP3-3、P_LINK-2', 1.6, '#444')
    g.text(yx + 3, yy + 22, 'P_LINK 必须装 0Ω；未装时两块地不通、ADC 读数会漂。底层铺铜已按此分区，勿自己短接！', 1.7, '#8a2b00')
    g.text(yx + 3, yy + 27, '四路 ADC（PA4~PA7）走线尽量短；I2C（PB8/PB9）走底层，不穿模拟区。', 1.65, '#555')
    g.text(yx + 3, yy + 31.5, '线宽：信号 0.30mm；5V/3V3/VIN 0.60mm；地 0.80mm（铺铜）；过孔 0.40/0.80 盖油。V1.1：孔到孔/铜到板边≥0.30mm；原理图网表与 PCB 逐字一致。', 1.5, '#555')
    g.ground(yx + 254, yy + 9, 'AGND', '#0b6b3a')
    g.ground(yx + 274, yy + 9, 'DGND', '#444')

    # ---------- 网络表 ----------
    nx, ny, nw = 12, 266, 290
    g.rect(nx, ny, nw, 26, fill='#fcfdff')
    g.rect(nx, ny, nw, 6.6, fill='#dceaf7')
    g.text(nx + 2, ny + 4.7, '网络表（与 board.py 一致，装配核对用）', 2.3, '#0b2b4a', bold=True)
    items = list(B.NETS.items())
    half = (len(items) + 1) // 2
    for idx, (net, pads) in enumerate(items):
        col, row = idx // half, idx % half
        px, py = nx + 3 + col * 146, ny + 11 + row * 1.85
        g.text(px, py, net, 1.5, net_color(net), bold=True)
        g.text(px + 13, py, ', '.join(pads), 1.3, '#333')

    # ---------- 图签 ----------
    g.rect(308, 266, 100, 26, fill='#fcfdff')
    g.rect(308, 266, 100, 6.6, fill='#dceaf7')
    g.text(310, 270.7, '图签', 2.2, '#0b2b4a', bold=True)
    meta = [('图名', '弱电板 V1.1 原理图/接线图', '版本', 'V1.1'),
            ('板框', '100×80mm 2层 1.6mm', '图号', 'B-LV-01'),
            ('主控', '江协板蓝丸 F103C8T6', '依据', '指南第5节')]
    for k, (a, b, c, d) in enumerate(meta):
        py = 276 + k * 5.2
        g.text(310, py, a, 1.55, '#666')
        g.text(319, py, b, 1.55, '#123')
        g.text(370, py, c, 1.55, '#666')
        g.text(380, py, d, 1.55, '#123')

    return g


def main():
    os.makedirs(OUT, exist_ok=True)
    svg = build().svg()
    svg_path = os.path.join(OUT, '原理图_弱电板V1.svg')
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(svg)
    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
@page {{ size: 420mm 297mm; margin: 0; }}
html,body {{ margin:0; padding:0; background:#fff; }}
svg {{ display:block; width:420mm; height:297mm; }}
</style></head><body>{svg}</body></html>'''
    html_path = os.path.join(OUT, '原理图_弱电板V1.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print('SVG:', svg_path)
    print('HTML:', html_path)


if __name__ == '__main__':
    main()
