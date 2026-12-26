# LV2R · 单相功率分析仪弱电板

[项目首页](../../../README.md) · [PCB 版本索引](../README.md) · [弱电板 V1.1](../weak_V1.1/README.md) · [强电板复核](../strong_20261227/README.md)

**设计复核版，100 × 80 mm，双层。尚未制板、试装或实测。** J5p 只接已隔离、已永久端接的浮地差分小信号。每对额定 0.200 Vrms，差分峰值上限 0.600 V。强电板当前快照禁止直连 LV2R。请先核对[输入条件](02_review/Analog.md)和[引脚表](03_data/Pins.csv)。

## 打开工程

保留完整的 [LV2R 文件夹](LV2R/)，用嘉立创 EDA 专业版打开 [LV2R.eprj3](LV2R/LV2R.eprj3)。工程索引、原理图、配置和 PCB 均在原路径。不能只下载索引文件。板面仍有 v2.0 字样，请按工程名识别版本，勿套用 V1.1 的线束和物料表。

| 目录 | 常用资料 |
| --- | --- |
| [01_project · 工程入口与装配](01_project/) | [原理图](01_project/Schematic.png) · [顶层](01_project/PCB.png) · [底层](01_project/Bottom.png) · [装配表](01_project/Assembly.md) · [1∶1 试配](01_project/Fit.html) |
| [02_review · 设计复核](02_review/) | [布线对照](02_review/Compare.html) · [封装与孔径](02_review/Mechanical.md) · [电路与精度预算](02_review/Analog.md) · [验收计划](02_review/Acceptance.md) |
| [03_data · 检查数据](03_data/) | [BOM](03_data/BOM.csv) · [逐孔表](03_data/cam/DrillAudit.csv) · [DRC](03_data/DRC.json) · [测试记录表](03_data/TestLog.csv) · [SHA-256](03_data/SHA256.txt) |

HTML 文件请保留目录结构并在本地浏览器打开。试配纸样按实际大小打印，先检查标尺。板厂成品孔公差、蓝丸排母及电池插头仍待实物确认。

## 复核记录

原始保存稿中 KEY1 与顶层 GND 铺铜间曾有 [2 项间距违规](03_data/history/Before_repour.json)。此前在嘉立创 EDA 专业版 4.1.128 重建已有铺铜、保存并重开后，原理图检查 0 条，PCB DRC 0 项违规。已核对 419 个走线段、65 个过孔和 233 个器件焊盘。KEY1 仍有两条极短线段，位置见[布线复核报告](02_review/README.md)。[制造数据](03_data/cam/)仅供复核，电气性能、隔离及整机功耗仍待验证。
