# 弱电板 V1 · 导入嘉立创EDA专业版说明

本目录是 KiCad 7 工程（LVboard_V1.kicad_{sch,pcb,pro}）。

## 导入步骤
1. 打开 https://pro.lceda.cn/editor （专业版）
2. 文件 → 导入 → KiCad → 选 `弱电板V1_KiCad导入包.zip`（官方要求 zip 形式）
3. 解析后在工程列表打开

## 导入后必做
- **重建铺铜**：底层 AGND/DGND 两块铺铜是 zone(fill yes)，导入后需手动重建才显示填充
- **重设 DRC 规则**：间距 0.25mm / 线宽 0.3mm（电源 0.6mm）/ 过孔 0.4-0.8
- 自定义符号/封装会降级为普通件：焊盘、走线、网络都保留，符号↔封装关联可能要重新指定
- 蓝丸排母 40 脚引脚名（PB12...VBAT）以丝印/符号脚名为准；排距 17.78mm、针距 2.54mm

## 与 Gerber 的关系
打样仍用 `01_hardware/pcb_lv/Gerber_弱电板V1_嘉立创.zip`（已过 DRC/铺铜/解析自检）。
导入 EDA 仅用于查看/编辑，不要用 EDA 重导出的 Gerber 覆盖打样包。

## 直接打开（不经过嘉立创EDA）
安装免费 KiCad 7（https://www.kicad.org/download/）→ 双击 `LVboard_V1.kicad_pro`。
