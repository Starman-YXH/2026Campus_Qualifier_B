# 弱电板 V1.1 · 历史版

[全部 PCB 版本](../README.md) · [当前弱电板 LV2R](../weak_LV2R/README.md) · [V1.1 原设计说明](pcb/README.md)

这套资料对应 2026 年 12 月 15 日的弱电板 V1.1。旧版沿用带有 `弱电板V1` 的文件名，版本以本目录及[修订记录](https://github.com/Starman-YXH/2026Campus_Qualifier_B/commit/8130200)为准。初版 V1.0 可从 [Git 历史](https://github.com/Starman-YXH/2026Campus_Qualifier_B/tree/59e1aca/01_hardware/pcb_lv)查阅。

| 用途 | 文件 |
| --- | --- |
| 打开设计 | [KiCad 7 工程](pcb/kicad/弱电板V1.kicad_pro) · [PCB](pcb/kicad/弱电板V1.kicad_pcb) · [原理图](pcb/kicad/弱电板V1.kicad_sch) |
| 在嘉立创 EDA 中查看 | [导入说明](pcb/kicad/导入嘉立创EDA说明.md) · [历史导入包](pcb/kicad/弱电板V1_KiCad导入包.zip) |
| 查看图纸 | [接线图](schematic/原理图_弱电板V1.pdf) · [PCB 布局](pcb/doc/PCB布局图_弱电板V1.pdf) · [1∶1 纸样](pcb/doc/1比1核对图_弱电板V1.pdf) |
| 核对物料 | [BOM 表格](bom_lv/BOM_弱电板V1.xlsx) · [BOM CSV](bom_lv/BOM_弱电板V1.csv) · [装配说明](pcb/doc/弱电板设计说明与打样指南.md) |
| 回查历史产物 | [生成脚本](pcb/gen/) · [布局预览](pcb/render/) · [Gerber 及钻孔](pcb/gerber/) |

**识别要点**　板框 100 × 80 mm，LM358 和 LM2596，蓝丸两排中心距 17.78 mm。当前 LV2R 采用 15.24 mm 排距。两版的接线、BOM 和制造文件需分别使用。

原生成脚本通过相对路径访问 `bom_lv/` 和 `schematic/`，请与 `pcb/` 一起保留。旧包内文档中如有 `01_hardware/pcb_lv/` 字样，对应本目录下的 [pcb/](pcb/)。
