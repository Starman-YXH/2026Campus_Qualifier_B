# -*- coding: utf-8 -*-
"""原理图生成器（按用户手绘草图版本）：输出 SVG / HTML(A3) ; 由 build_docs.py 转 PDF"""
import os

FONT = "Microsoft YaHei, SimHei, sans-serif"
WIRE = '#0e5c33'
SYM = '#111111'
TXT = '#111111'
NETC = '#0b4f9c'
PIN = '#b00020'
RED = '#c0392b'

S = 420.0   # A3 宽 mm
H = 297.0


class Sch:
    def __init__(self):
        self.items = []

    def raw(self, s):
        self.items.append(s)

    def line(self, x1, y1, x2, y2, w=0.35, color=WIRE):
        self.raw(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                 f'stroke="{color}" stroke-width="{w}" stroke-linecap="round"/>')

    def poly(self, pts, w=0.35, color=WIRE, close=False):
        d = ' '.join(f'{x:.2f},{y:.2f}' for (x, y) in pts)
        tag = 'polygon' if close else 'polyline'
        self.raw(f'<{tag} points="{d}" fill="none" stroke="{color}" stroke-width="{w}" '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')

    def rect(self, x, y, w, h, color=SYM, sw=0.4, fill='none'):
        self.raw(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
                 f'fill="{fill}" stroke="{color}" stroke-width="{sw}"/>')

    def rect_dash(self, x, y, w, h, color=SYM, sw=0.4, dash='2.2,1.4', fill='none'):
        self.raw(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
                 f'fill="{fill}" stroke="{color}" stroke-width="{sw}" stroke-dasharray="{dash}"/>')

    def circle(self, cx, cy, r, color=SYM, sw=0.4, fill='none'):
        self.raw(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{fill}" '
                 f'stroke="{color}" stroke-width="{sw}"/>')

    def circle_dash(self, cx, cy, r, color=SYM, sw=0.4, dash='1.8,1.2'):
        self.raw(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="none" '
                 f'stroke="{color}" stroke-width="{sw}" stroke-dasharray="{dash}"/>')

    def dot(self, x, y, r=0.7, color=WIRE):
        self.raw(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{color}"/>')

    def text(self, x, y, s, size=2.6, color=TXT, anchor='start', weight='normal', rot=0):
        tr = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot else ''
        self.raw(f'<text x="{x:.2f}" y="{y:.2f}" font-family="{FONT}" font-size="{size}" '
                 f'fill="{color}" text-anchor="{anchor}" font-weight="{weight}"{tr}>{s}</text>')

    def netlabel(self, x, y, s, anchor='start'):
        self.text(x, y, s, 2.5, NETC, anchor, 'bold')
        if anchor == 'start':
            self.line(x, y + 0.8, x + len(s) * 1.55, y + 0.8, 0.15, NETC)
        elif anchor == 'end':
            self.line(x - len(s) * 1.55, y + 0.8, x, y + 0.8, 0.15, NETC)

    def junction(self, x, y):
        self.dot(x, y, 0.75)

    # ---------- 符号 ----------
    def res_h(self, cx, cy, ref, val):
        self.rect(cx - 2.5, cy - 1.0, 5.0, 2.0)
        self.line(cx - 5.08, cy, cx - 2.5, cy)
        self.line(cx + 2.5, cy, cx + 5.08, cy)
        self.text(cx, cy - 2.6, ref, 2.4, PIN, 'middle', 'bold')
        self.text(cx, cy + 4.4, val, 2.2, TXT, 'middle')

    def res_v(self, cx, cy, ref, val):
        self.rect(cx - 1.0, cy - 2.5, 2.0, 5.0)
        self.line(cx, cy - 5.08, cx, cy - 2.5)
        self.line(cx, cy + 2.5, cx, cy + 5.08)
        self.text(cx + 3.2, cy + 0.9, ref, 2.4, PIN, 'start', 'bold')
        self.text(cx + 3.2, cy + 3.6, val, 2.2, TXT, 'start')

    def cap_h(self, cx, cy, ref, val):
        self.line(cx - 0.5, cy - 2.2, cx - 0.5, cy + 2.2, 0.55)
        self.line(cx + 0.5, cy - 2.2, cx + 0.5, cy + 2.2, 0.55)
        self.line(cx - 3.81, cy, cx - 0.5, cy)
        self.line(cx + 0.5, cy, cx + 3.81, cy)
        self.text(cx, cy - 3.2, ref, 2.4, PIN, 'middle', 'bold')
        self.text(cx, cy + 4.6, val, 2.2, TXT, 'middle')

    def gnd(self, x, y):
        self.line(x, y, x, y + 2.2, 0.35, SYM)
        self.line(x - 2.6, y + 2.2, x + 2.6, y + 2.2, 0.5, SYM)
        self.line(x - 1.5, y + 3.3, x + 1.5, y + 3.3, 0.5, SYM)
        self.line(x - 0.6, y + 4.4, x + 0.6, y + 4.4, 0.5, SYM)

    def vcc(self, x, y, label='3V3'):
        self.line(x, y, x, y - 2.2)
        self.line(x - 1.8, y - 2.2, x + 1.8, y - 2.2, 0.5, SYM)
        self.text(x, y - 3.6, label, 2.4, NETC, 'middle', 'bold')

    def term2(self, x, y, ref, name):
        """接线端子：x,y=左上角；返回 {'1': 下引脚, '2': 上引脚}（与封装一致：pad1 在 y、pad2 在 y+5.08）"""
        self.rect(x, y, 9.0, 20.0, SYM, 0.5)
        self.circle(x + 4.5, y + 4.0, 1.1)     # 上 = pad2
        self.circle(x + 4.5, y + 14.0, 1.1)    # 下 = pad1
        self.text(x - 1.4, y - 1.0, ref, 2.5, PIN, 'start', 'bold')
        self.text(x + 4.5, y + 24.0, name, 2.2, TXT, 'middle')
        self.line(x + 9, y + 4.0, x + 13, y + 4.0)
        self.line(x + 9, y + 14.0, x + 13, y + 14.0)
        self.text(x + 9.2, y + 2.4, '2', 2.0, PIN, 'start')
        self.text(x + 9.2, y + 12.4, '1', 2.0, PIN, 'start')
        return {'1': (x + 13, y + 14.0), '2': (x + 13, y + 4.0)}

    def svg(self):
        body = '\n'.join(self.items)
        return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{S}mm" height="{H}mm" viewBox="0 0 {S} {H}">
<rect x="0" y="0" width="{S}" height="{H}" fill="#ffffff"/>
<rect x="6" y="6" width="{S-12}" height="{H-12}" fill="none" stroke="#333" stroke-width="0.5"/>
<rect x="8" y="8" width="{S-16}" height="{H-16}" fill="none" stroke="#999" stroke-width="0.2"/>
{body}
</svg>'''


def build():
    s = Sch()
    # ---------------- 标题 ----------------
    s.text(14, 16.5, '2026 电赛校赛 B 题 · 单相功率分析仪 · 模拟前端板 V1（按手绘草图）原理图', 4.4, '#0b2b4a', 'start', 'bold')
    s.text(14, 21.0, 'Sheet 1/1    Rev.A    2026-11-23    严格按草图：无运放 / 无钳位 / 无额外滤波；U1 为 DIP-8 留位', 2.1, '#555')
    s.line(14, 23, 406, 23, 0.3, '#888')

    # ================= ① 电压通道 =================
    s.text(16, 31, '① 电压通道（副边 AC 0.5~50V）', 3.2, '#8a2b00', 'start', 'bold')
    j1 = s.term2(16, 36, 'J1', 'V IN 0.5~50V')
    v_l = j1['2']    # 上 = J1.2 → C104
    v_n = j1['1']    # 下 = J1.1 → T1.IN2
    # J1.2 → C104 → R1
    s.line(v_l[0], v_l[1], 38.19, v_l[1])
    s.cap_h(42.0, v_l[1], 'C104', '0.1uF')
    s.line(45.81, v_l[1], 54.92, v_l[1])
    s.res_h(60.0, v_l[1], 'R1', '1k')
    s.text(44.0, v_l[1] + 15.2, 'C104 串在一次回路（草图的"滤波"）', 1.8, '#666', 'middle')
    # T1
    s.rect(78, 32, 30, 30, SYM, 0.5)
    s.text(93, 30.2, 'T1  SPT204A  2mA/2mA', 2.4, PIN, 'middle', 'bold')
    s.text(93, 46.0, '电压互感器', 2.2, '#555', 'middle')
    s.text(93, 49.4, '1:1 电流型', 2.0, '#555', 'middle')
    for (px, py, name, is_left) in [(78, 38, 'IN1', True), (78, 56, 'IN2', True),
                                    (108, 38, 'OUT2', False), (108, 56, 'OUT1', False)]:
        if is_left:
            s.line(px - 6, py, px, py)
            s.text(px + 1.2, py - 1.0, name, 1.9, '#666')
        else:
            s.line(px, py, px + 6, py)
            s.text(px - 1.2, py - 1.0, name, 1.9, '#666', 'end')
    # V_PRI：R1.2 → T1.IN1（上）
    s.poly([(65.08, v_l[1]), (74.0, v_l[1]), (74.0, 38.0), (72.0, 38.0)])
    # V_N：J1.1 → T1.IN2（下）
    s.poly([(v_n[0], v_n[1]), (68.0, v_n[1]), (68.0, 56.0), (72.0, 56.0)])
    # 二次侧：OUT2 → GND
    s.line(114, 38, 120, 38); s.gnd(120, 38)
    s.text(124.5, 40.4, 'OUT2 → GND', 1.8, '#666')
    # OUT1 → RC → GND，并引 VSIG
    s.line(114, 56, 129.92, 56)
    s.res_h(135.0, 56, 'RC', '510R')
    s.line(140.08, 56, 146, 56); s.gnd(146, 56)
    s.junction(120, 56)
    s.line(120, 56, 120, 66)
    s.line(120, 66, 126, 66)
    s.netlabel(127.0, 67.2, 'VSIG')
    s.text(134.0, 64.0, 'RC = 510Ω burden（草图 RC）', 1.9, '#666')

    # ================= ② 电流通道 =================
    s.text(16, 96, '② 电流通道（负载电流穿过 CT 的 Φ5 穿心孔）', 3.2, '#8a2b00', 'start', 'bold')
    j2 = s.term2(16, 102, 'J2', 'I IN（负载回路）')
    loop1 = j2['1']   # 下 = J2.1 → P1
    loop2 = j2['2']   # 上 = J2.2 → P2
    # I_LOOP1：J2.1 → P1
    s.line(loop1[0], loop1[1], 44.0, loop1[1])
    s.netlabel(31.0, loop1[1] - 1.6, 'I_LOOP1')
    s.circle(45.5, loop1[1], 1.6, PIN, 0.5)
    s.text(45.5, loop1[1] - 3.0, 'P1', 2.4, PIN, 'middle', 'bold')

    # I_LOOP2：J2.2 → P2
    s.line(loop2[0], loop2[1], 44.0, loop2[1])
    s.netlabel(31.0, loop2[1] - 1.6, 'I_LOOP2')
    s.circle(45.5, loop2[1], 1.6, PIN, 0.5)
    s.text(45.5, loop2[1] - 3.0, 'P2', 2.4, PIN, 'middle', 'bold')

    # T2 CT 符号
    s.rect(98, 98, 34, 38, SYM, 0.5)
    s.text(115, 96.2, 'T2  SCT254AK  5A/2.5mA', 2.3, PIN, 'middle', 'bold')
    s.circle_dash(115, 117, 5.0)
    s.line(115, 111.0, 115, 108.6, 0.5, RED)
    s.poly([(113.8, 109.8), (115.0, 108.4), (116.2, 109.8)], 0.5, RED)
    s.text(115, 126.4, 'Φ5 穿心孔', 1.8, RED, 'middle')
    for (px, py, name, is_left) in [(98, 104, 'NC1', True), (98, 130, 'NC2', True),
                                    (132, 104, 'OUT1', False), (132, 130, 'OUT2', False)]:
        if is_left:
            s.line(px - 6, py, px, py)
            s.text(px + 1.2, py - 1.0, name, 1.9, '#666')
        else:
            s.line(px, py, px + 6, py)
            s.text(px - 1.2, py - 1.0, name, 1.9, '#666', 'end')
    s.text(90.4, 102.6, 'NC', 1.7, '#999', 'end')
    s.text(90.4, 128.6, 'NC', 1.7, '#999', 'end')
    # 负载电流线穿心示意（箭头标注）
    s.text(115.0, 147.6, '负载电流线：P1 → 穿过 T2 的 Φ5 孔 → P2', 1.9, RED, 'middle')
    s.line(115, 145.8, 115, 137.4, 0.4, RED)
    s.poly([(113.8, 138.8), (115.0, 137.2), (116.2, 138.8)], 0.4, RED)
    # 二次侧：OUT1 → RD → GND，并引 CT1
    s.line(138, 104, 150.92, 104)
    s.res_h(156.0, 104, 'RD', '510R')
    s.line(161.08, 104, 166, 104); s.gnd(166, 104)
    s.junction(144, 104)
    s.line(144, 104, 144, 114)
    s.netlabel(144.0, 116.4, 'CT1')
    s.text(150.0, 121.0, 'RD = 510Ω burden（草图 RD）', 1.9, '#666')
    s.line(138, 130, 144, 130); s.gnd(144, 130)
    s.text(146.0, 131.2, 'OUT2 → GND', 1.8, '#666')

    # ================= ③ 偏置 =================
    s.text(196, 31, '③ 1.65V 偏置（草图 RA/RB）', 3.0, '#8a2b00', 'start', 'bold')
    s.vcc(206, 38)
    s.line(206, 38, 206, 42.92)
    s.res_v(206, 48, 'RA', '10k')
    s.line(206, 53.08, 206, 64.92)
    s.res_v(206, 70, 'RB', '10k')
    s.line(206, 75.08, 206, 80); s.gnd(206, 80)
    s.junction(206, 58)
    s.line(206, 58, 228, 58)
    s.netlabel(230.0, 59.4, 'BIAS')
    s.text(210, 55.0, '1.65V = 3V3 / 2', 1.9, '#666')

    # ================= ④ U1 DIP-8 留位 =================
    s.text(196, 96, '④ U1 DIP-8 留位（不装件）', 3.0, '#8a2b00', 'start', 'bold')
    s.rect_dash(232, 104, 44, 46, '#7a7a7a', 0.45)
    s.text(254, 126, 'U1', 3.4, '#7a7a7a', 'middle', 'bold')
    s.text(254, 131, 'DIP-8', 2.2, '#7a7a7a', 'middle')
    s.text(254, 135, 'LM358 留位', 1.9, '#7a7a7a', 'middle')
    lefts = [(1, 112, 'OUTA'), (2, 120, 'INA-'), (3, 128, 'INA+'), (4, 136, 'GND')]
    rights = [(8, 112, 'VCC'), (7, 120, 'OUTB'), (6, 128, 'INB-'), (5, 136, 'INB+')]
    for (num, py, name) in lefts:
        s.line(224, py, 232, py)
        s.text(223.2, py - 1.0, str(num), 2.0, PIN, 'end')
        s.text(233.2, py - 1.0, name, 1.8, '#666')
    for (num, py, name) in rights:
        s.line(276, py, 284, py)
        s.text(284.8, py - 1.0, str(num), 2.0, PIN, 'start')
        s.text(275.0, py - 1.0, name, 1.8, '#666', 'end')
    # 只接 4=GND、8=3V3、3=BIAS
    s.line(224, 136, 218, 136); s.gnd(218, 136)
    s.line(284, 112, 290, 112); s.vcc(290, 112)
    s.line(224, 128, 218, 128)
    s.netlabel(216.0, 129.4, 'BIAS', 'end')
    # 其余脚明确不接
    for py in (112, 120):
        s.text(216.4, py - 1.0, 'NC', 1.7, '#999', 'end')
    for py in (120, 128, 136):
        s.text(291.2, py - 1.0, 'NC', 1.7, '#999')
    s.text(232, 156.4, '仅 3=BIAS、4=GND、8=3V3；其余 5 脚不接网络', 1.9, '#666')
    s.text(232, 160.8, '以后装 LM358 时：A0/A1 改接运放输出（飞线），按机理图接线', 1.9, '#666')

    # ================= ⑤ J3 排针 =================
    s.text(330, 40, '⑤ 接 F103 板', 3.0, '#8a2b00', 'start', 'bold')
    s.rect(348, 46, 16, 40, SYM, 0.5)
    s.text(356, 44.2, 'J3', 2.4, PIN, 'middle', 'bold')
    rows = [('1', '3V3'), ('2', 'GND'), ('3', 'CT1'), ('4', 'VSIG')]
    for k, (num, name) in enumerate(rows):
        y = 54 + k * 10
        s.line(348, y, 342, y)
        s.text(347.2, y - 1.0, num, 2.0, PIN, 'end')
        if name == '3V3':
            s.line(342, y, 336, y); s.vcc(336, y)
        elif name == 'GND':
            s.gnd(342, y)
        else:
            s.netlabel(338.0, y + 1.2, name, 'end')
        s.text(366, y + 1.0, {'1': '3V3', '2': 'GND', '3': 'A0（电流）', '4': 'A1（电压）'}[num], 2.2, TXT)
    s.text(330.0, 94.0, '3V3 / GND / A0 / A1（A0=电流、A1=电压）', 1.9, '#666')

    # ================= 说明 =================
    s.line(14, 168, 406, 168, 0.25, '#bbb')
    notes = [
        ('按图说明（本版严格按手绘草图，不额外加元件）', 2.9, True),
        ('1. 电压通道：J1（AC 0.5~50V）→ C104（0.1µF，串在一次回路）→ R1（1kΩ）→ T1（SPT204A 一次侧）；二次侧 OUT1 → RC（510Ω）→ GND，OUT1 直接引到 J3 引脚 4（A1）。', 2.0, False),
        ('2. 电流通道：J2（负载回路）→ P1 / P2 两个大焊盘；被测电流线从 P1 出发，穿过 T2（SCT254AK）中心 Φ5 孔后焊到 P2；T2 二次侧 OUT1 → RD（510Ω）→ GND，OUT1 直接引到 J3 引脚 3（A0）。', 2.0, False),
        ('3. 偏置：RA / RB = 10kΩ / 10kΩ 从 3V3 与 GND 分压得 1.65V，中点 BIAS 引到 U1 的同相输入（引脚 3）。', 2.0, False),
        ('4. U1：DIP-8 焊盘留位、不装件；只把 3 脚接 BIAS、4 脚接 GND、8 脚接 3V3，其余 5 脚不接任何网络。', 2.0, False),
        ('5. J3：1x4 排针，依次 3V3 / GND / A0（电流）/ A1（电压）。', 2.0, False),
        ('6. T1 二次侧 OUT2、T2 二次侧 OUT2、RC 下端、RD 下端、RB 下端、U1 的 4 脚均接 GND。', 2.0, False),
        ('7. A0 / A1 直接取自 510Ω burden 上端，本版没有叠加偏置（BIAS 只引到 U1 留位焊盘）。', 2.0, False),
    ]
    y = 175
    for (t, sz, bold) in notes:
        s.text(16, y, t, sz, '#222' if bold else '#333', 'start', 'bold' if bold else 'normal')
        y += 3.9 if bold else 3.5

    # ================= 标题栏 =================
    s.rect(250, 256, 156, 33, '#333', 0.5)
    s.line(250, 264, 406, 264, 0.3, '#333')
    s.line(328, 264, 328, 289, 0.3, '#333')
    s.text(254, 261.6, '2026 电赛校赛 B 题 · 单相功率分析仪', 2.6, '#111', 'start', 'bold')
    s.text(254, 269.4, '模拟前端板 V1（按手绘草图）', 2.1, '#333')
    s.text(254, 274.4, '器件：SPT204A / SCT254AK / 0.1µF / 1kΩ / 510Ω×2 / 10kΩ×2 / DIP-8 留位', 2.0, '#333')
    s.text(254, 279.4, '量程：0.5~50V RMS / 0.1~4A RMS（0~200VA）', 2.0, '#333')
    s.text(254, 284.4, 'PCB：100×70mm 2层 1.6mm 1oz，见 01_hardware/pcb/', 2.0, '#333')
    s.text(331, 269.4, 'Rev.A', 2.4, '#111', 'start', 'bold')
    s.text(331, 274.4, '2026-11-23', 2.1, '#333')
    s.text(331, 279.4, '硬件组', 2.1, '#333')
    s.text(331, 284.4, 'Sheet 1/1', 2.1, '#333')
    s.text(252, 292.5, '本图与 board.py 网络表一致；Gerber / BOM / 布局图见同一目录。', 1.8, '#666')
    return s


def main():
    outdir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'schematic'))
    os.makedirs(outdir, exist_ok=True)
    s = build()
    svg = s.svg()
    svg_path = os.path.join(outdir, '原理图_模拟前端板V1.svg')
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(svg)
    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
@page {{ size: 420mm 297mm; margin: 0; }}
html,body {{ margin:0; padding:0; background:#fff; }}
svg {{ display:block; width:420mm; height:297mm; }}
</style></head><body>{svg}</body></html>'''
    html_path = os.path.join(outdir, '原理图_模拟前端板V1.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print('SVG:', svg_path)
    print('HTML:', html_path)


if __name__ == '__main__':
    main()
