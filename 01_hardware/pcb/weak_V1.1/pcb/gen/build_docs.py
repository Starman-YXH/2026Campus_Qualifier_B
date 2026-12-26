# -*- coding: utf-8 -*-
"""生成打样/装配文档：PCB 布局图、1:1 核对图、BOM、Gerber 压缩包、说明文档
依赖 board.py / pcb_fab.py 的几何数据。
"""
import os
import sys
import csv
import math
import zipfile
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board as B
import pcb_fab as F

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.abspath(os.path.join(HERE, '..'))
HW = os.path.abspath(os.path.join(PCB, '..'))
DOC = os.path.join(PCB, 'doc')
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

FONT = "Microsoft YaHei, SimHei, sans-serif"
BW, BH = B.BOARD['w'], B.BOARD['h']


def run_router():
    r, failed = F.router_main()
    if failed:
        raise SystemExit('布线失败: %s' % failed)
    for k, t in enumerate(r.tracks):
        t['id'] = k
    errs = F.verify(F.PADS, r.tracks, r.vias)
    if errs:
        raise SystemExit('DRC 未通过: %s' % errs[:5])
    return r


def svg_items(tracks, vias, label_fs=2.6, stroke_scale=1.0):
    """返回以 mm 为坐标的元素列表（可直接放进外层 <g transform="scale()">）"""
    out = []

    def P(x, y):
        return (x, (BH - y))

    # 底层铺地
    pts = ' '.join('%.3f,%.3f' % P(x, y) for (x, y) in F.board_outline_pts(0.6))
    out.append(f'<polygon points="{pts}" fill="#cfe3f5" stroke="none"/>')
    # 底层走线
    for t in tracks:
        if t['layer'] != 1:
            continue
        p = ' '.join('%.3f,%.3f' % P(x, y) for (x, y) in t['pts'])
        out.append(f'<polyline points="{p}" fill="none" stroke="#3b7fc4" '
                   f'stroke-width="{t["w"]*stroke_scale}" stroke-linecap="round"/>')
    # 顶层走线
    for t in tracks:
        if t['layer'] != 0:
            continue
        p = ' '.join('%.3f,%.3f' % P(x, y) for (x, y) in t['pts'])
        out.append(f'<polyline points="{p}" fill="none" stroke="#c0392b" '
                   f'stroke-width="{t["w"]*stroke_scale}" stroke-linecap="round"/>')
    # 过孔
    for v in vias:
        cx, cy = P(v['x'], v['y'])
        out.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{B.VIA_PAD/2:.3f}" fill="#d9a066"/>')
        out.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{B.VIA_DRILL/2:.3f}" fill="#ffffff"/>')
    # 焊盘
    for (ref, name, x, y, p, net) in F.PADS:
        cx, cy = P(x, y)
        if p.get('npth'):
            out.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{p["drill"]/2:.3f}" '
                       f'fill="#ffffff" stroke="#111" stroke-width="0.2"/>')
            continue
        out.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{p["pw"]/2:.3f}" fill="#e8b64c" '
                   f'stroke="#8a6a1f" stroke-width="0.08"/>')
        out.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{p["drill"]/2:.3f}" fill="#ffffff"/>')
    # 元件外框 + 位号
    for part in B.PARTS:
        fp = B.FP[part['fp']]
        bx1, by1, bx2, by2 = fp['body']
        pts2 = []
        for (px, py) in [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2), (bx1, by1)]:
            dx, dy = B.rot_xy(px, py, part['rot'])
            pts2.append(P(part['x'] + dx, part['y'] + dy))
        d = ' '.join('%.3f,%.3f' % c for c in pts2)
        out.append(f'<polygon points="{d}" fill="none" stroke="#111" stroke-width="0.2"/>')
        lab = P(part['x'], part['y'] + 1.0)
        out.append(f'<text x="{lab[0]:.3f}" y="{lab[1]:.3f}" font-family="{FONT}" '
                   f'font-size="{label_fs:.2f}" text-anchor="middle" fill="#123">{part["ref"]}</text>')
    # 板框
    framing = F.board_outline_pts(0.0) + [F.board_outline_pts(0.0)[0]]
    p = ' '.join('%.3f,%.3f' % P(x, y) for (x, y) in framing)
    out.append(f'<polyline points="{p}" fill="none" stroke="#000" stroke-width="0.2"/>')
    return out


def page_html(svg, title, size='420mm 297mm', extra_css=''):
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@page {{ size: {size}; margin: 0; }}
html,body {{ margin:0; padding:0; background:#fff; }}
svg {{ display:block; }}
{extra_css}
</style></head><body>{svg}</body></html>'''


def print_pdf(html_path, pdf_path):
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    cmd = [EDGE, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
           '--print-to-pdf=' + pdf_path, '--virtual-time-budget=5000',
           'file:///' + html_path.replace('\\', '/')]
    subprocess.run(cmd, capture_output=True, timeout=120)


def drill_rows(n_vias):
    """按实际封装统计钻孔表"""
    from collections import Counter
    cnt = Counter()
    for (ref, name, x, y, p, net) in F.PADS:
        cnt[round(p['drill'], 3)] += 1
    cnt[round(B.VIA_DRILL, 3)] += n_vias
    desc = {
        0.40: '过孔（F↔B，已盖油）',
        0.75: 'LM2596 TO-220-5',
        0.80: '电阻 / 瓷片电容',
        0.90: 'DIP-8 / 电解电容 / 测试盘',
        1.00: '排母 / 排针 / 蓝丸座 / OLED',
        1.40: '电池接线端子 J8',
        3.20: '安装孔 M3（NPTH）',
    }
    rows = []
    for d in sorted(cnt):
        rows.append('Φ%.2f  %s  ×%d' % (d, desc.get(round(d, 2), ''), cnt[d]))
    return rows


def layout_page(tracks, vias):
    """A3 布局图：放大视图 + 尺寸 + 说明"""
    scale = 2.2
    w, h = BW * scale, BH * scale          # 220 × 154
    ox, oy = 26, 88
    items = svg_items(tracks, vias, label_fs=2.4, stroke_scale=1.0)

    el = []
    # 标题与说明
    el.append(f'<text x="26" y="14" font-family="{FONT}" font-size="5" fill="#0b2b4a">'
              f'2026 电赛校赛 B 题 · 单相功率分析仪 · 弱电（低压）板 V1 — PCB 布局图</text>')
    notes = [
        '板框 100 × 80 mm ｜ 2 层 ｜ 板厚 1.6 mm ｜ 铜厚 1 oz ｜ 绿油白字 ｜ 有铅喷锡 ｜ 4 × M3 安装孔（Φ3.2 非金属化）',
        '顶层（红）：焊盘 + 信号走线；底层（蓝）：分区铺铜（AGND 浅 / DGND 深）；黄圈：PTH 焊盘；白心：钻孔',
        '线宽：信号 0.30 mm / 5V·3V3·VIN 0.60 mm；最小间距 0.25 mm；过孔 0.40 钻 / 0.80 盘（盖油）',
        'J5p = 2×5 排母接强电板；U0 = 蓝丸 2×20 排母（排距 17.78）；U2 = LM2596-5.0 离散电路；OLED 1×4 排母',
        'AGND（左侧模拟区）与 DGND（其余）只在 P_LINK（0Ω）处单点相连，两块地勿自行短接',
        '打样前先用《1比1核对图》核对蓝丸排母 17.78/2.54、LM2596 脚距 1.7 mm 与实物，再下单',
    ]
    y = 21
    for t in notes:
        el.append(f'<text x="26" y="{y}" font-family="{FONT}" font-size="2.9" fill="#333">{t}</text>')
        y += 4.6
    # 尺寸线
    el.append(f'<line x1="{ox}" y1="{oy-9}" x2="{ox+w}" y2="{oy-9}" stroke="#000" stroke-width="0.3" '
              f'marker-start="url(#ar)" marker-end="url(#ar)"/>')
    el.append(f'<text x="{ox+w/2}" y="{oy-11}" font-family="{FONT}" font-size="3.6" '
              f'text-anchor="middle" fill="#000">%.1f mm</text>' % BW)
    el.append(f'<line x1="{ox-9}" y1="{oy}" x2="{ox-9}" y2="{oy+h}" stroke="#000" stroke-width="0.3" '
              f'marker-start="url(#ar)" marker-end="url(#ar)"/>')
    el.append(f'<text x="{ox-11}" y="{oy+h/2}" font-family="{FONT}" font-size="3.6" text-anchor="middle" '
              f'fill="#000" transform="rotate(-90 {ox-11} {oy+h/2})">%.1f mm</text>' % BH)
    # 右侧信息栏
    bx = 306
    el.append(f'<rect x="{bx}" y="80" width="104" height="180" fill="none" stroke="#999" stroke-width="0.25"/>')
    rows = [('层叠', ''),
            ('Top  → F.Cu（信号）', ''),
            ('Bottom → B.Cu（AGND/DGND 分区铺铜）', ''),
            ('', ''),
            ('钻孔统计', '')]
    for r in drill_rows(len(vias)):
        rows.append((r, ''))
    rows += [('', ''),
             ('装配顺序', ''),
             ('1. 先焊 P_LINK(0Ω)、R6/R7、C4', ''),
             ('2. 再焊 C1/C2/C3（注意 + 极性）', ''),
             ('3. 焊 DIP-8 座、各排针排母、J8', ''),
             ('4. 焊 L1、D9（阴极朝 U2 的 SW 脚）、U2', ''),
             ('5. 最后插蓝丸；J7 的 PA13/PA14 需飞线', ''),
             ('', ''),
             ('测试提醒', ''),
             ('上电先测 TP1=5V、TP2=3V3', ''),
             ('TP3/TP4=1.65V；PA4~PA7 静态≈1.65V', '')]
    yy = 88
    for (a, b) in rows:
        if a == '':
            yy += 2.6
            continue
        bold = a in ('层叠', '钻孔统计', '装配顺序', '测试提醒')
        el.append(f'<text x="{bx+4}" y="{yy}" font-family="{FONT}" font-size="3.0" '
                  f'fill="{"#0b2b4a" if bold else "#333"}" font-weight="{"bold" if bold else "normal"}">{a}</text>')
        yy += 5.2
    body = f'''<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" viewBox="0 0 420 297">
<defs><marker id="ar" markerWidth="6" markerHeight="6" refX="3" refY="3" orient="auto">
<path d="M0,0 L6,3 L0,6 z" fill="#000"/></marker></defs>
<rect x="0" y="0" width="420" height="297" fill="#fff"/>
{''.join(el)}
<g transform="translate({ox},{oy}) scale({scale})">{''.join(items)}</g>
</svg>'''
    return body


def check_1to1_page():
    """A4 横向 1:1 核对图"""
    off_x, off_y = 98, 76
    items = svg_items([], [], label_fs=1.6)
    notes = [
        ('1:1 核对图 —— 打印时务必选择「实际大小 / 100%」，不要把页面缩放到适合纸张！', 4.0, '#0b2b4a'),
        ('核对 U0（蓝丸 2×20 排母）：排距 17.78 mm、针距 2.54 mm、单排 20 针；把蓝丸放上去应能直接插入', 2.5, '#333'),
        ('核对 U2（LM2596 TO-220-5）：5 个引脚间距 1.7 mm（如实物是 2.54 mm 间距版本，先别打样！）', 2.5, '#333'),
        ('核对 J5p：2×5 排母 2.54 mm；OLED/J6/J7/JP2/JP3：2.54 mm 排针；J8：5.08 mm 端子', 2.5, '#333'),
        ('用卡尺实测实物引脚相对位置；若与图上尺寸不符，先别打样，改封装后重新出图！', 2.5, '#8a2b00'),
        ('板框 100 × 80 mm；四角 Φ3.2 非金属化安装孔；黄圈为金属化焊盘，白心为钻孔', 2.2, '#555'),
    ]
    txt = []
    y = 14
    for (t, sz, c) in notes:
        txt.append(f'<text x="14" y="{y}" font-family="{FONT}" font-size="{sz}" fill="{c}">{t}</text>')
        y += sz + 2.2
    body = f'''<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210">
<rect x="0" y="0" width="297" height="210" fill="#fff"/>
{''.join(txt)}
<g transform="translate({off_x},{off_y})">{''.join(items)}</g>
</svg>'''
    return body


def bom_xlsx(rows):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill
    except Exception:
        return None
    wb = Workbook()
    ws = wb.active
    ws.title = 'BOM'
    headers = ['位号', '型号/值', '封装', '数量', '备注']
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='305496')
        c.alignment = Alignment(horizontal='center')
    for r in rows:
        ws.append([r['位号'], r['型号值'], r['封装'], r['数量'], r['备注']])
    widths = [10, 14, 34, 8, 46]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    path = os.path.join(HW, 'bom_lv', 'BOM_弱电板V1.xlsx')
    wb.save(path)
    return path


def zip_gerber():
    src = os.path.join(PCB, 'gerber')
    dst = os.path.join(PCB, 'Gerber_弱电板V1_嘉立创.zip')
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(src)):
            z.write(os.path.join(src, fn), fn)
    return dst


def screenshot(html_path, png_path, w=2100, h=1485):
    cmd = [EDGE, '--headless=new', '--disable-gpu', '--hide-scrollbars',
           '--screenshot=' + png_path, '--window-size=%d,%d' % (w, h),
           '--allow-file-access-from-files',
           'file:///' + html_path.replace('\\', '/')]
    subprocess.run(cmd, capture_output=True, timeout=120)


def main():
    os.makedirs(DOC, exist_ok=True)
    os.makedirs(os.path.join(HW, 'bom_lv'), exist_ok=True)
    r = run_router()
    print('布线通过：%d 段走线，%d 个过孔' % (len(r.tracks), len(r.vias)))
    # Gerber 重新生成（确保与本次布线一致）
    F.gen_gerbers(F.PADS, r.tracks, r.vias)
    F.render(F.PADS, r.tracks, r.vias)
    rows, bom_csv = F.gen_bom()

    # 布局图
    lay = layout_page(r.tracks, r.vias)
    lay_html = os.path.join(DOC, '_layout.html')
    with open(lay_html, 'w', encoding='utf-8') as f:
        f.write(page_html(lay, 'layout', '420mm 297mm'))
    screenshot(lay_html, os.path.join(PCB, 'render', 'layout_preview.png'), 1587, 1123)
    lay_pdf = os.path.join(DOC, 'PCB布局图_弱电板V1.pdf')
    print_pdf(lay_html, lay_pdf)

    # 1:1 核对图
    chk = check_1to1_page()
    chk_html = os.path.join(DOC, '_check11.html')
    with open(chk_html, 'w', encoding='utf-8') as f:
        f.write(page_html(chk, 'check', '297mm 210mm'))
    screenshot(chk_html, os.path.join(PCB, 'render', 'check_preview.png'), 1123, 794)
    chk_pdf = os.path.join(DOC, '1比1核对图_弱电板V1.pdf')
    print_pdf(chk_html, chk_pdf)

    # 原理图 PDF（A3）
    sch_dir = os.path.join(HW, 'schematic')
    sch_html = os.path.join(sch_dir, '原理图_弱电板V1.html')
    sch_pdf = os.path.join(sch_dir, '原理图_弱电板V1.pdf')
    if os.path.exists(sch_html):
        print_pdf(sch_html, sch_pdf)
        screenshot(sch_html, os.path.join(PCB, 'render', 'sch_preview.png'), 1587, 1123)
        print('原理图 PDF:', os.path.exists(sch_pdf))

    # BOM
    xlsx = bom_xlsx(rows)
    # Gerber zip
    z = zip_gerber()

    # 清理中间 html
    for p in (lay_html, chk_html):
        try:
            os.remove(p)
        except OSError:
            pass

    print('布局图:', lay_pdf, os.path.exists(lay_pdf))
    print('1:1 图:', chk_pdf, os.path.exists(chk_pdf))
    print('BOM:', bom_csv, xlsx)
    print('Gerber ZIP:', z, os.path.getsize(z), 'bytes')


if __name__ == '__main__':
    main()
