# PCB 目录说明 · 前端板 V1（按手绘草图）

## 目录内容

| 路径 | 内容 |
| --- | --- |
| `Gerber_前端板V1_嘉立创.zip` | **打样用压缩包**（直接上传嘉立创） |
| `gerber/` | Gerber 各层 + 钻孔文件（PTH / NPTH） |
| `doc/PCB布局图_前端板V1.pdf` | A3 布局图（层叠、钻孔统计、装配顺序、测试提醒） |
| `doc/1比1核对图_封装尺寸.pdf` | A4 1:1 打印页，用实物核对 T1/T2 脚距 |
| `render/PCB_top.png` | 顶层/底层合成预览（走线 + 铺铜 + 丝印） |
| `render/PCB_assembly.png` | 装配图（位号 + 值） |
| `render/layout_preview.png` | 布局图预览 |
| `gen/` | **设计源文件（Python）**，可修改并一键重生成全部生产文件 |
| `kicad/` | **KiCad 7 工程**（原理图 `.kicad_sch` + PCB `.kicad_pcb` + `.kicad_pro`）与**嘉立创EDA专业版导入 ZIP** |
| `../bom/BOM_前端板V1.xlsx / .csv` | 元件清单（14 个位号） |

## 怎么改设计

设计数据集中在 `gen/board.py`（板框 / 封装库 / 元件放置 / 网络表 / 手动大电流走线），改完执行：

```bash
python gen/pcb_fab.py      # 自动布线 + DRC/连通性自检 + Gerber/渲染/BOM
python gen/build_docs.py   # 布局图 PDF、1:1 核对图 PDF、BOM xlsx、Gerber ZIP
python gen/gen_sch.py      # 原理图 SVG/HTML（build_docs 会把 HTML 打印成 PDF）
python gen/gen_kicad.py    # KiCad 7 工程（sch/pcb/pro）+ 嘉立创EDA导入 ZIP
```

依赖：Python 3 + Pillow + openpyxl；PDF 由 Edge/Chrome 无头打印生成。

## 设计参数

- 板框 **100 × 70 mm**，2 层，板厚 1.6 mm，铜厚 1 oz，全 THT（手焊），四角 2 mm 倒角
- 线宽：信号 0.30 mm / 3V3 0.50 mm / **负载电流 I_LOOP 2.50 mm**（手动布线）
- 最小间距 0.25 mm；过孔 0.45 mm 钻 / 0.90 mm 盘
- 安装孔 4 × Φ3.2 mm 非金属化（M3）；**CT 中心 Φ5 非金属化穿线孔**
- 连接器：J1 电压 AC 输入；J2 电流负载回路；J3 = 3V3 / GND / A0（电流）/ A1（电压）
- **P1 / P2**：Φ3.0 盘 / Φ1.2 孔的电流线大焊盘（被测电流线穿 CT 后焊在此）
- **U1**：DIP-8 焊盘留位，**不装件**（只接 4=GND、8=3V3，其余 6 脚不接网络）

## 自检结论（生成时自动执行）

- DRC：连通性 + 间距（走线-走线 / 走线-焊盘 / 焊盘-焊盘 / 过孔）= **0 违规**
- 网络：11 个网络（GND 由底层铺铜连接）；GND 铺铜连通全部 GND 焊盘、无短路
- 位号 14 个（J1/J2/J3、C104、R1、RC/RD、RA/RB、T1/T2、U1、P1/P2）+ 4 个安装孔
- 钻孔坐标、焊盘、丝印、板框全部由同一份 board.py 数据生成，天然一致
