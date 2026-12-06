# 在嘉立创EDA专业版里打开这套设计（KiCad 7 工程）

本目录是 **完整的 KiCad 7 工程**（原理图 + PCB + 工程文件），
可被嘉立创EDA专业版导入，也可用免费 KiCad 直接打开。

> 本工程与 `01_hardware/pcb/gen/board.py` 完全同源（14 个位号、11 个网络、100×70 mm）。
> 生产/打样仍以 `01_hardware/pcb/Gerber_前端板V1_嘉立创.zip` 为准，**不要**用导入后重新导出的 Gerber 覆盖它。

## 文件说明

| 文件 | 内容 |
| --- | --- |
| `FrontendV1.kicad_sch` | 原理图：14 个元件符号 + 7 个 GND/3V3 电源符号 + 网络标签 + 7 个 no_connect（U1 空脚 / T2 的 NC 脚） |
| `FrontendV1.kicad_pcb` | PCB：板框 100×70、18 个封装（14 位号 + 4 安装孔）、走线/过孔、底层 GND 铺铜区、12 个网络 |
| `FrontendV1.kicad_pro` | KiCad 工程文件 |
| `前端板V1_KiCad导入包.zip` | **导入嘉立创EDA用**（本目录，内含以上 3 个文件 + 本说明，内部 ASCII 文件名防乱码） |

## 方式 A：导入嘉立创EDA专业版（推荐）

官方文档：[导入 KiCad](https://prodocs.lceda.cn/cn/import-export/import-kicad/)（官方要求 **zip 压缩包**导入）

1. 打开 <https://pro.lceda.cn/editor>（网页版或桌面版），登录；
2. **文件 → 导入 → KiCad**；
3. 选择 `前端板V1_KiCad导入包.zip`，等待解析；
4. 在工程列表打开 → 原理图 / PCB。

导入后请检查 / 注意：

- 原理图：14 个位号、网络标签（V_L/V_F/V_PRI/V_N/VSIG/CT1/I_LOOP1/I_LOOP2/BIAS/3V3/GND）；
- PCB：板框 100×70 mm、18 个封装、走线与过孔、网络名；
- **自定义符号/封装会降级为"普通符号/普通封装"**：焊盘、钻孔、丝印、走线、网络都会保留，但符号↔封装关联可能需要重新指定一次；
- **底层 GND 是 zone**：导入后需在嘉立创EDA 里手动**重建铺铜**才显示填充；
- 标题栏/图框会换成嘉立创EDA 自己的；DRC 规则（0.25 mm 间距、0.30 mm 线宽、0.45/0.90 mm 过孔）需在嘉立创EDA 里重设；
- KiCad 7 文件（sch 20230121 / pcb 20221018）；若提示版本不支持，先用免费 KiCad 7.0.x 打开另存一次再导入。

## 方式 B：官方转换器 → `.eprj3`

<https://github.com/easyeda/kicad-to-easyeda-eprj3>，转换后得到 eprj3，在嘉立创EDA专业版里 **文件 → 打开**。

## 方式 C：免费 KiCad 直接打开（兼容性最好）

<https://www.kicad.org/download/> 安装后双击 `FrontendV1.kicad_pro`。

## 坐标系

本工程 PCB 采用板中心为原点的 KiCad 坐标；Gerber 包为左下角原点，属正常差异。
