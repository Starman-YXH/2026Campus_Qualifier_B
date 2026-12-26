# PCB 版本索引

[项目首页](../../README.md) · [硬件总览](../README.md) · **[打开当前弱电板 LV2R](weak_LV2R/README.md)**

| 板型与版本 | 用途 | 板框 | 工程与资料 |
| --- | --- | --- | --- |
| [弱电板 LV2R](weak_LV2R/) | 当前设计复核版 | 100 × 80 mm | [嘉立创 EDA 专业版工程](weak_LV2R/LV2R/) · [BOM](weak_LV2R/LV2R_docs/BOM.csv) · [复核报告](weak_LV2R/LV2R_docs/README.md) |
| [强电板 20261227](strong_20261227/) | 待修订，禁止投板、上电或直连 LV2R | 80 × 80 mm | [原工程与复核记录](strong_20261227/README.md) · [定位图](strong_20261227/02_review/Review.svg) · [J5 接口](strong_20261227/03_data/Interface.csv) |
| [弱电板 V1.1](weak_V1.1/) | 历史版 | 100 × 80 mm | [KiCad 7 与导入包](weak_V1.1/pcb/kicad/) · [BOM](weak_V1.1/bom_lv/) · [原理图](weak_V1.1/schematic/原理图_弱电板V1.pdf) |
| [模拟前端板 V1](#frontend-v1) | 早期单板方案 | 100 × 70 mm | [KiCad 7](kicad/) · [迁移工程](TI_B_Instrumentation%20%282%29/) · [BOM](../bom/) |

## 如何区分两版弱电板

- **LV2R** 使用 15.24 mm 蓝丸排距，板上有三个双运放和一个中点缓冲运放。保留整个 [LV2R 工程文件夹](weak_LV2R/LV2R/)，在专业版打开 `LV2R.eprj3`。丝印中保留的 `v2.0` 对应这套工程，布线对照页中的 LV2 仅作对照。
- **V1.1** 使用 17.78 mm 蓝丸排距，原设计包含 LM358 和 LM2596。历史文件名里的 `弱电板V1` 属于 V1.1 这套交付物。更早的 [V1.0 快照](https://github.com/Starman-YXH/2026Campus_Qualifier_B/tree/59e1aca/01_hardware/pcb_lv) 只在 Git 历史中查阅。
- 两版的排母、供电和接口不同。装配时请按同一行选取 PCB、原理图及 BOM。LV2R 的 [DRC](weak_LV2R/LV2R_docs/DRC.json) 仅覆盖软件检查，实物配合与测量精度待验证。

## 当前版常用入口

[PCB 顶层](weak_LV2R/LV2R_docs/PCB.png) · [底层](weak_LV2R/LV2R_docs/Bottom.png) · [原理图](weak_LV2R/LV2R_docs/Schematic.png) · [装配表](weak_LV2R/LV2R_docs/Assembly.md) · [引脚表](weak_LV2R/LV2R_docs/Pins.csv) · [验收计划](weak_LV2R/LV2R_docs/Acceptance.md)

---

<a id="frontend-v1"></a>

## 模拟前端板 V1 · 早期单板方案

本目录中原有的 `doc/`、`gen/`、`gerber/`、`kicad/`、`render/` 和 `TI_B_Instrumentation (2)/` 属于前端板资料。下文保留原版记录。

### 目录内容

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

### 怎么改设计

设计数据集中在 `gen/board.py`（板框 / 封装库 / 元件放置 / 网络表 / 手动大电流走线），改完执行：

```bash
python gen/pcb_fab.py      # 自动布线 + DRC/连通性自检 + Gerber/渲染/BOM
python gen/build_docs.py   # 布局图 PDF、1:1 核对图 PDF、BOM xlsx、Gerber ZIP
python gen/gen_sch.py      # 原理图 SVG/HTML（build_docs 会把 HTML 打印成 PDF）
python gen/gen_kicad.py    # KiCad 7 工程（sch/pcb/pro）+ 嘉立创EDA导入 ZIP
```

依赖：Python 3 + Pillow + openpyxl；PDF 由 Edge/Chrome 无头打印生成。

### 设计参数

- 板框 **100 × 70 mm**，2 层，板厚 1.6 mm，铜厚 1 oz，全 THT（手焊），四角 2 mm 倒角
- 线宽：信号 0.30 mm / 3V3 0.50 mm / **负载电流 I_LOOP 2.50 mm**（手动布线）
- 最小间距 0.25 mm；过孔 0.45 mm 钻 / 0.90 mm 盘
- 安装孔 4 × Φ3.2 mm 非金属化（M3）；**CT 中心 Φ5 非金属化穿线孔**
- 连接器：J1 电压 AC 输入；J2 电流负载回路；J3 = 3V3 / GND / A0（电流）/ A1（电压）
- **P1 / P2**：Φ3.0 盘 / Φ1.2 孔的电流线大焊盘（被测电流线穿 CT 后焊在此）
- **U1**：DIP-8 焊盘留位，**不装件**（只接 4=GND、8=3V3，其余 6 脚不接网络）

### 自检结论（生成时自动执行）

- DRC：连通性 + 间距（走线-走线 / 走线-焊盘 / 焊盘-焊盘 / 过孔）= **0 违规**
- 网络：11 个网络（GND 由底层铺铜连接）；GND 铺铜连通全部 GND 焊盘、无短路
- 位号 14 个（J1/J2/J3、C104、R1、RC/RD、RA/RB、T1/T2、U1、P1/P2）+ 4 个安装孔
- 钻孔坐标、焊盘、丝印、板框全部由同一份 board.py 数据生成，天然一致
