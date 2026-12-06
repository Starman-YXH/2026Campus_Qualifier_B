# -*- coding: utf-8 -*-
"""生成 KiCad 7 的 .kicad_pcb（可单独导入嘉立创EDA专业版：文件→导入→KiCad，选 zip）
   同时也产出可被 KiCad 直接打开的工程文件。
   数据来源：board.py（封装/放置/网络）+ pcb_fab.py（自动布线结果）
"""
import os
import uuid
import json
import zipfile

import board as B
import pcb_fab as F

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..', 'kicad'))
PROJ = '前端板V1'


def U():
    return str(uuid.uuid4())


def build_pcb():
    r, failed = F.router_main()
    if failed:
        raise SystemExit('布线失败: %s' % failed)
    for k, t in enumerate(r.tracks):
        t['id'] = k
    errs = F.verify(F.PADS, r.tracks, r.vias)
    if errs:
        raise SystemExit('DRC 未通过: %s' % errs[:3])

    # 网络编号
    netnames = ['GND'] + [n for n in B.NETS if n != 'GND']
    netid = {n: i + 1 for i, n in enumerate(netnames)}

    bw, bh = B.BOARD['w'], B.BOARD['h']

    def P(x, y):
        """板坐标(左下原点,y向上) → KiCad 坐标(中心原点,y向下)"""
        return (round(x - bw / 2.0, 4), round(-(y - bh / 2.0), 4))

    out = []
    out.append('(kicad_pcb (version 20221018) (generator pcbnew)')
    out.append('  (general (thickness 1.6))')
    out.append('  (paper "A3")')
    out.append('  (title_block (title "%s - 模拟前端板 V1") (date "2026-11-23") (rev "A") '
               '(company "2026 电赛校赛 B 题"))' % PROJ)
    out.append('  (layers')
    out.append('    (0 "F.Cu" signal)')
    out.append('    (31 "B.Cu" signal)')
    out.append('    (36 "B.SilkS" user "B.Silkscreen")')
    out.append('    (37 "F.SilkS" user "F.Silkscreen")')
    out.append('    (38 "B.Mask" user)')
    out.append('    (39 "F.Mask" user)')
    out.append('    (44 "Edge.Cuts" user)')
    out.append('    (45 "Margin" user)')
    out.append('  )')
    out.append('  (setup (pad_to_mask_clearance 0) (grid_origin 0 0))')
    out.append('  (net 0 "")')
    for n in netnames:
        out.append('  (net %d "%s")' % (netid[n], n))

    # ---------- 封装库（内联生成） ----------
    def add_footprint(part):
        fp = B.FP[part['fp']]
        ref, val = part['ref'], part['val']
        px, py = P(part['x'], part['y'])
        lines = []
        lines.append('  (footprint "2026CUP:%s" (layer "F.Cu") (tstamp %s) (at %.4f %.4f)'
                     % (part['fp'], U(), px, py))
        # 位号 / 值
        rox, roy = fp['ref_off']
        rdx, rdy = B.rot_xy(rox, roy, part['rot'])
        rx, ry = P(part['x'] + rdx, part['y'] + rdy)
        lines.append('    (fp_text reference "%s" (at %.4f %.4f) (layer "F.SilkS") '
                     '(effects (font (size 1 1) (thickness 0.15))))' % (ref, rx, ry))
        vox, voy = fp['val_off']
        vdx, vdy = B.rot_xy(vox, voy, part['rot'])
        vx, vy = P(part['x'] + vdx, part['y'] + vdy)
        lines.append('    (fp_text value "%s" (at %.4f %.4f) (layer "F.Fab") '
                     '(effects (font (size 1 1) (thickness 0.15))))' % (val, vx, vy))
        # 丝印外框
        bx1, by1, bx2, by2 = fp['body']
        corners = [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2), (bx1, by1)]
        pts = []
        for (cx, cy) in corners:
            dx, dy = B.rot_xy(cx, cy, part['rot'])
            pts.append((part['x'] + dx, part['y'] + dy))
        for i in range(4):
            x1, y1 = P(*pts[i])
            x2, y2 = P(*pts[i + 1])
            lines.append('    (fp_line (start %.4f %.4f) (end %.4f %.4f) '
                         '(stroke (width 0.12) (type solid)) (layer "F.SilkS"))'
                         % (x1, y1, x2, y2))
        # 焊盘
        for (pname, ax, ay, p) in B.part_pads(part):
            lx = round(ax - part['x'], 4)
            ly = round(-(ay - part['y']), 4)
            if p.get('npth'):
                lines.append('    (pad "" np_thru_hole circle (at %.4f %.4f) (size %.3f %.3f) '
                             '(drill %.3f) (layers "*.Cu" "*.Mask"))'
                             % (lx, ly, p['drill'], p['drill'], p['drill']))
                continue
            net = B.pad_net(part['ref'], pname)
            lines.append('    (pad "%s" thru_hole circle (at %.4f %.4f) (size %.3f %.3f) '
                         '(drill %.3f) (layers "*.Cu" "*.Mask") (net %d "%s"))'
                         % (pname, lx, ly, p['pw'], p['ph'], p['drill'], netid[net], net))
        lines.append('  )')
        return '\n'.join(lines)

    for part in B.PARTS:
        out.append(add_footprint(part))

    # ---------- 板框 ----------
    outline = F.board_outline_pts(0.0) + [F.board_outline_pts(0.0)[0]]
    for i in range(len(outline) - 1):
        x1, y1 = P(*outline[i])
        x2, y2 = P(*outline[i + 1])
        out.append('  (gr_line (start %.4f %.4f) (end %.4f %.4f) '
                   '(stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (tstamp %s))'
                   % (x1, y1, x2, y2, U()))

    # ---------- 走线 / 过孔 ----------
    for t in r.tracks:
        layer = 'F.Cu' if t['layer'] == 0 else 'B.Cu'
        pts = t['pts']
        for i in range(len(pts) - 1):
            x1, y1 = P(*pts[i])
            x2, y2 = P(*pts[i + 1])
            if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
                continue
            out.append('  (segment (start %.4f %.4f) (end %.4f %.4f) (width %.3f) '
                       '(layer "%s") (net %d) (tstamp %s))'
                       % (x1, y1, x2, y2, t['w'], layer, netid[t['net']], U()))
    for v in r.vias:
        x1, y1 = P(v['x'], v['y'])
        out.append('  (via (at %.4f %.4f) (size %.2f) (drill %.2f) (layers "F.Cu" "B.Cu") '
                   '(net %d) (tstamp %s))' % (x1, y1, B.VIA_PAD, B.VIA_DRILL,
                                              netid[v['net']], U()))

    # ---------- 底层 GND 铺铜 ----------
    poly = F.board_outline_pts(0.6)
    pts_s = ' '.join('(xy %.4f %.4f)' % P(*p) for p in poly)
    out.append('  (zone (net %d) (net_name "GND") (layer "B.Cu") (tstamp %s) (hatch edge 0.508) '
               '(connect_pads (clearance 0.25)) (min_thickness 0.25) (filled_areas_thickness no) '
               '(fill yes (thermal_gap 0.3) (thermal_bridge_width 0.3)) '
               '(polygon (pts %s)))' % (netid['GND'], U(), pts_s))
    out.append(')')
    return '\n'.join(out), netid, r


def check_sexpr(text):
    depth = 0
    instr = False
    esc = False
    for ch in text:
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth < 0:
                return False, '括号提前闭合'
    return depth == 0 and not instr, 'depth=%d' % depth


def main():
    os.makedirs(OUT, exist_ok=True)
    pcb, netid, r = build_pcb()
    ok, msg = check_sexpr(pcb)
    if not ok:
        raise SystemExit('生成的 kicad_pcb 括号不配平: %s' % msg)
    pcb_path = os.path.join(OUT, PROJ + '.kicad_pcb')
    with open(pcb_path, 'w', encoding='utf-8') as f:
        f.write(pcb)
    # 工程文件（最小合法 JSON）
    pro = {
        "board": {"design_settings": {}, "layer_presets": [], "viewports": []},
        "boards": [], "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": PROJ + ".kicad_pro", "version": 1},
        "net_settings": {"classes": [{"name": "Default", "clearance": 0.25,
                                      "track_width": 0.3, "via_diameter": 0.9,
                                      "via_drill": 0.45}], "meta": {"version": 3}},
        "pcbnew": {"last_paths": {"gencad": "", "idf": "", "netlist": "", "specctra_dsn": "",
                                  "step": "", "vrml": ""}, "page_layout_descr_file": ""},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [], "text_variables": {}
    }
    pro_path = os.path.join(OUT, PROJ + '.kicad_pro')
    with open(pro_path, 'w', encoding='utf-8') as f:
        json.dump(pro, f, ensure_ascii=False, indent=2)

    # 打包 ZIP（官方导入要求：把工程文件压成 zip 再导入）
    zip_path = os.path.join(OUT, PROJ + '_KiCad导入包.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(pcb_path, PROJ + '/' + PROJ + '.kicad_pcb')
        z.write(pro_path, PROJ + '/' + PROJ + '.kicad_pro')
        readme = os.path.join(OUT, '导入说明.md')
        if os.path.exists(readme):
            z.write(readme, PROJ + '/导入说明.md')

    # 统计
    n_seg = sum(1 for line in pcb.splitlines() if line.strip().startswith('(segment'))
    n_via = sum(1 for line in pcb.splitlines() if line.strip().startswith('(via'))
    print('kicad_pcb 已生成: %s (%d 字节)' % (pcb_path, os.path.getsize(pcb_path)))
    print('  元件 %d 个, 走线段 %d, 过孔 %d, 网络 %d' % (len(B.PARTS), n_seg, n_via, len(netid)))
    print('kicad_pro 已生成: %s' % pro_path)
    print('导入包: %s (%d 字节)' % (zip_path, os.path.getsize(zip_path)))
    print('括号检查:', msg)


if __name__ == '__main__':
    main()
