# 硬件总览

[项目首页](../README.md) · **[PCB 版本索引](pcb/README.md)** · [当前弱电板的装配表](pcb/weak_LV2R/LV2R_docs/Assembly.md)

当前弱电板为 **LV2R**，用于单相功率分析仪的信号调理与采样。请选择同一版本的工程、BOM 和原理图。以下入口按板型与版本排列。

| 板型 | 版本 | 资料入口 |
| --- | --- | --- |
| 弱电板 | [LV2R · 当前](pcb/weak_LV2R/README.md) | [专业版工程](pcb/weak_LV2R/LV2R/) · [原理图](pcb/weak_LV2R/LV2R_docs/Schematic.png) · [BOM](pcb/weak_LV2R/LV2R_docs/BOM.csv) · [验证计划](pcb/weak_LV2R/LV2R_docs/Acceptance.md) |
| 强电板 | [20261227 · 待修订](pcb/strong_20261227/README.md) | **禁止投板、上电或直连 LV2R** · [复核记录](pcb/strong_20261227/02_review/README.md) · [封装和间距](pcb/strong_20261227/02_review/Geometry.md) · [接口和功率](pcb/strong_20261227/02_review/Electrical.md) |
| 弱电板 | [V1.1 · 历史](pcb/weak_V1.1/README.md) | [PCB](pcb/weak_V1.1/pcb/) · [原理图](pcb/weak_V1.1/schematic/) · [BOM](pcb/weak_V1.1/bom_lv/) |
| 模拟前端板 | [V1 · 早期单板](pcb/README.md#frontend-v1) | [PCB](pcb/kicad/) · [原理图](schematic/原理图_模拟前端板V1.pdf) · [BOM](bom/) · [设计说明](doc/前端设计说明与电压预算.md) |

## 旧路径对照

| 之前的位置 | 现在的位置 |
| --- | --- |
| `pcb_lv2r/` | [pcb/weak_LV2R/](pcb/weak_LV2R/) |
| `pcb_lv/` | [pcb/weak_V1.1/pcb/](pcb/weak_V1.1/pcb/) |
| `bom_lv/` | [pcb/weak_V1.1/bom_lv/](pcb/weak_V1.1/bom_lv/) |
| `schematic/原理图_弱电板V1.*` | [pcb/weak_V1.1/schematic/](pcb/weak_V1.1/schematic/) |

两版弱电板的板框同为 100 × 80 mm，但蓝丸排距分别为 15.24 mm 和 17.78 mm。V1.1 的纸样、孔距和线束不能直接用于 LV2R。历史设计中的文件名保留原样，方便与板上位号及旧记录对应。

## 版本记录

> **V1.1 原始修订记录**（嘉立创EDA 专业版导入后 DRC 实测）：① 孔到孔 ≥0.30mm（过孔避让 U1.2 / J5p.6 脚孔，实测最小 0.361mm）；② 铜到板框（3mm 倒角多边形）≥0.30mm（3V3 右上角收边、铺铜按倒角裁剪）；③ 原理图全网络标签化，网表与 PCB 逐字一致（导入后**不要点"导入更新"**）。

## 前端板 V1 历史交付物（2026-11-23）

| 文件 | 说明 |
| --- | --- |
| `schematic/原理图_模拟前端板V1.pdf` | A3 原理图（三条路：电压 / 电流 / 偏置 + J3 + U1 留位） |
| `schematic/原理图_模拟前端板V1.svg` | 矢量源文件（可再编辑 / 插入报告） |
| `pcb/Gerber_前端板V1_嘉立创.zip` | 早期前端板 V1 的制造文件 |
| `pcb/doc/PCB布局图_前端板V1.pdf` | A3 布局图（层叠 / 钻孔统计 / 装配顺序 / 测试提醒） |
| `pcb/doc/1比1核对图_封装尺寸.pdf` | A4 1:1 打印页，打样前核对 T1（SPT204A）/ T2（SCT254AK）脚距 |
| `pcb/render/` | PCB 顶层预览、装配图、布局图预览 |
| `bom/BOM_前端板V1.xlsx` · `.csv` | 元件清单（14 个位号；P1/P2 无需采购、U1 不装件） |
| `doc/前端设计说明与电压预算.md` | 按 1kΩ 限流 + 510Ω burden 重算的电压预算 + 已知局限 |
| `doc/打样与装配指南.md` | 嘉立创下单参数、CT 穿线装配、上电预期、以后加 LM358 的方法 |
| `pcb/gen/` | 设计源文件（Python，改参数可一键重生成全套文件） |

**V1 范围**：严格按手绘草图 —— **J1 + C104 + R1 + T1 + RC；J2 + P1/P2 + T2 + RD；RA/RB 偏置；U1 留位；J3 四针**。
**没有**运放、钳位二极管、隔直电容、额外滤波、去耦、测试点。
打样前请先做 1:1 实物核对；上一版（加料版）已完整归档到
[前端板 V1 加料版历史目录](../99_archive/20261123_前端板V1_加料版/)（不删除，可回查）。

## 命名规范

```
<板名>_<rev>_<内容>.<扩展名>
```

示例：`mainboard_revA_sch.pdf`、`mainboard_revA_gerber.zip`、`mainboard_revA_bom.xlsx`

## 约定

- **版本 = 一次打样**。改版必须升 `rev`，不允许在 `revA` 文件上原地改完还叫 `revA`。
- 打样前给当前状态打 tag：`git tag -a hw-revA -m "首次打样"`。
- BOM 必须写明：位号、型号、封装、数量、供应商、料号、单价、替代料。**BOM 与实物必须一致**。
- 自建库文件必须入库，符号/封装命名带前缀（如 `SYM_`、`FP_`）。
- 互感器部分记录：变比、额定负载电阻、相位误差曲线、线性范围；调理电路记录：增益、带宽、抗混叠截止频率。
- 电气安全：涉及市电的部分，标注**高压隔离间距、爬电距离、安规器件型号**，并在 `doc/` 写明测试时的安全操作。

## 不放什么

- KiCad/EDA 的备份文件、自动保存缓存（已在 `.gitignore` 忽略）
- 只剩 Gerber 没有源文件（改不动，必须留源文件）
- 未注明来源的「参考别人的板子」文件
