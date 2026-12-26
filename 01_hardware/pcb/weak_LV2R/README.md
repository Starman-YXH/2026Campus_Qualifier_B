# LV2R · 单相功率分析仪弱电板

[项目首页](../../../README.md) · [全部 PCB 版本](../README.md) · [弱电板 V1.1](../weak_V1.1/README.md) · [本版复核报告](LV2R_docs/README.md)

**设计复核版，尚未制板或实测。** 板框 100 × 80 mm，双层。J5p 只接隔离且已接好负载的差分小信号。各对额定 0.200 Vrms，峰值上限 0.600 V。接线前请核对[接口与输入条件](LV2R_docs/Analog.md)和[引脚表](03_data/Pins.csv)。

## 打开工程

1. 克隆仓库或从 GitHub 的 Code 菜单下载 ZIP 并解压。保留 [LV2R](LV2R/) 内的全部文件和子目录。
2. 用嘉立创 EDA 专业版打开 [LV2R/LV2R.eprj3](LV2R/LV2R.eprj3)。工程由专业版 4.1.128 复核。单独下载索引文件无法打开完整工程。
3. 在工程树中打开 [原理图](LV2R/sch/LV2R/LV2R.esch2) 或 [PCB](LV2R/pcb/LV2R.epcb2)。板上仍有 v2.0 字样，请按目录区分版本。V1.1 的线束和物料表请勿直接套用。

[![LV2R 顶层预览](01_project/PCB.png)](01_project/PCB.png)

[底层预览](01_project/Bottom.png) · [原理图预览](01_project/Schematic.png) · [LV2 与 LV2R 布线对照](LV2R_docs/Compare.html)

## 装配和复核

| 任务 | 资料 |
| --- | --- |
| 选料与装配 | [装配表及采购链接](01_project/Assembly.md) · [采购 BOM](03_data/BOM.csv) · [EDA 原生 BOM](03_data/EDA_BOM.csv) |
| 核对孔径与尺寸 | [封装依据和公差](LV2R_docs/Mechanical.md) · [逐孔数据](03_data/cam/DrillAudit.csv) · [1∶1 试配纸样](01_project/Fit.html) |
| 检查电路与量程 | [设计预算](LV2R_docs/Analog.md) · [理想小信号计算](03_data/circuit/Ideal_AC.csv) |
| 检查制造数据 | [重开后 DRC](03_data/DRC.json) · [CAM 复核](03_data/cam/CAM_check.json) · [Gerber 和钻孔，仅供复核](03_data/cam/LV2R_Gerber_REVIEW_ONLY.zip) |
| 低压联调与标定 | [验收计划](LV2R_docs/Acceptance.md) · [空白记录表](03_data/TestLog.csv) |

HTML 资料请在本地用浏览器打开。试配纸样打印时选择实际大小，先检查标尺。板厂孔公差、蓝丸排母及电池插头仍需实物确认。

## 本次入库记录

原始保存稿在 KEY1 和顶层 GND 铺铜间有 [2 项间距违规](03_data/history/Before_repour.json)。仅重建已有铺铜、保存并重开后，原理图检查 0 条，PCB DRC 0 项违规。对照的 419 个走线段、65 个过孔和 233 个器件焊盘均已核对。KEY1 还保留两条极短线段，位置见[布线复核报告](LV2R_docs/README.md)。电气性能、隔离以及整机功耗仍待验证。

工程文件与配套资料的 [SHA-256 校验表](LV2R_docs/SHA256.txt) 以本目录为基准。第一次提交保留原始保存稿，第二次提交包含重建的铜区、更新的工程索引和相应报告。
