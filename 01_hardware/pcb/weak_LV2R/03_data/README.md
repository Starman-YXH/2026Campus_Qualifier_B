# LV2R · 检查数据

[弱电板目录](../README.md) · [装配说明](../01_project/Assembly.md) · [布线复核](../02_review/README.md) · [标定和验收计划](../02_review/Acceptance.md)

| 要查的内容 | 文件 |
| --- | --- |
| 装配与接线 | [采购 BOM](BOM.csv) · [EDA 原生 BOM](EDA_BOM.csv) · [逐脚表](Pins.csv) |
| 软件检查 | [重开后的 DRC](DRC.json) · [检查汇总和文件指纹](Audit.json) |
| 孔和间距 | [逐孔核对](cam/DrillAudit.csv) · [焊盘](cam/Pads.csv) · [铜间距](routing/Clearance.csv) · [过孔](cam/ViaCheck.csv) |
| 台架记录 | [空白记录表](TestLog.csv) · 尚未实测 |
| 文件校验 | [SHA-256](SHA256.txt) · 路径基准为上一级 `weak_LV2R/` |

## 原始数据分组

| 目录 | 内容 |
| --- | --- |
| [circuit](circuit/) | [原理图网表](circuit/schNet.json) · [PCB 网表](circuit/pcbNet.json) · [频响](circuit/Response.csv) · [小信号计算脚本](circuit/linear.py) · [计算结果](circuit/Ideal_AC.csv) |
| [routing](routing/) | 当前 LV2R 的[走线](routing/LV2R_Segments.csv)、[转角](routing/LV2R_Angles.csv)、[分网统计](routing/LV2R_Nets.csv)、[地铜投影](routing/LV2R_Return.csv)与间距 |
| [cam](cam/) | [CAM 摘要](cam/CAM_check.json) · [铜层线段](cam/CAM_segments.csv) · [焊盘反查](cam/GerberPads.csv) · [光圈差异](cam/ApertureDelta.csv) · [Gerber 与钻孔包，仅供复核](cam/LV2R_Gerber_REVIEW_ONLY.zip) |
| [eda](eda/) | 专业版[保存](eda/Native_save.json)、[重开](eda/Native_readback.json)、[PCB 格式](eda/Format_PCB.json)和[原理图格式](eda/Format_SCH.json)记录 |
| [history](history/) | 旧 LV2 的布线对照数据、[首次检查](history/First_pass_NOT_FINAL.json)与[重铺铜前记录](history/Before_repour.json)。当前结果见上方 DRC |

`linear.py` 从同目录读取 `schNet.json` 并写出 `Ideal_AC.csv`。复算时请使用该文件夹的副本。软件检查和理想模型不能代替试装、通电及实测。
