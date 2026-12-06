# 导入嘉立创EDA专业版说明（KiCad 7 工程）

本目录是一套**完整、可被 KiCad 7 直接打开的工程**，也可以被 **嘉立创EDA专业版（LCEDA Pro）** 通过「文件 → 导入 → KiCad」导入。
所有数据（板框、封装、元件、网络表、自动布线、过孔）都严格复用 `01_hardware/pcb/gen/board.py` 与 `pcb_fab.py`，并用独立校验器逐项比对过（89 项全部通过，见第六节）。

> ⚠️ 打样/生产仍以 `01_hardware/pcb/Gerber_前端板V1_嘉立创.zip` 为准。
> 导入嘉立创EDA用于查看/修改/教研/二次开发，**不要**用导入后重新导出的 Gerber 覆盖已验证的打样包。

---

## 一、文件清单

| 文件 | 大小 | 内容 |
| --- | --- | --- |
| `前端板V1.kicad_pro` | 1,513 B | KiCad 7 工程文件（最小合法 JSON：meta/board/erc/net_settings/pcbnew/schematic） |
| `前端板V1.kicad_sch` | 104,177 B | 原理图，KiCad 7 格式 `version 20230121`：30 个元件实例 + 22 个电源符号、66 段导线、44 个网络标签、10 个内嵌符号定义（R/C/D/OPAMP8/TRANSFORMER/CONN2/CONN4/TP/GND/+3V3） |
| `前端板V1.kicad_pcb` | 105,882 B | PCB，KiCad 7 格式 `version 20221018`：板框 120×80（8 段 Edge.Cuts）、34 个封装（30 元件 + 4 个 M3 安装孔）、70 个焊盘、227 段走线、23 个过孔、1 个底层 GND 铺铜区、16 条网络声明（15 个网络 + 空网络） |

位号/数值/引脚编号/网络名与 `board.py` 完全一致：
C1~C7、D1~D4、J1/J3/J4、R1~R8、RB1/RB2、T1、TP1~TP4、U1、H1~H4；
网络：`GND, V_INP, V_MID, V_PRI, V_N, VB1, VOP, VOUT, ADCV, CT1, IOP, IOUT, ADCI, VREF, 3V3`。

### 重新生成 / 自检

```bash
cd 01_hardware/pcb/gen
python gen_kicad.py        # 生成 3 个 KiCad 文件（会调用 pcb_fab.router_main()）
python validate_kicad.py   # 独立 S 表达式解析器 + 与 board.py/pcb_fab.py 逐项比对
```

`gen_kicad.py` 是幂等的：UUID 用固定命名空间（uuid5）确定性生成，重复运行结果一致，便于版本对比。

---

## 二、导入嘉立创EDA专业版（推荐方式）

官方文档：<https://prodocs.lceda.cn/cn/import-export/import-kicad/>

嘉立创EDA专业版的 KiCad 导入**官方推荐用 zip 压缩包**（服务器解压后解析），步骤：

1. 打开 <https://pro.lceda.cn/editor>（网页版）或启动嘉立创EDA专业版客户端，登录账号。
2. 菜单 **文件 → 导入 → KiCad**。
3. 选择一个 zip 包，包内包含下面 3 个文件（文件名必须保持一致）：
   ```
   前端板V1.kicad_pro
   前端板V1.kicad_sch
   前端板V1.kicad_pcb
   ```
   准备 zip 的命令（在本目录执行，Windows 自带 PowerShell）：
   ```powershell
   Compress-Archive -Path 前端板V1.kicad_pro,前端板V1.kicad_sch,前端板V1.kicad_pcb -DestinationPath 前端板V1_KiCad导入包.zip -Force
   ```
4. 等待解析完成，在工程列表里打开新生成的工程 → 分别打开原理图 / PCB。

### 方式 B：直接选单个文件

部分版本允许 **文件 → 导入 → KiCad** 直接选 `.kicad_sch` 或 `.kicad_pcb`；
若报「请上传 zip / 解析失败」，改用方式 A 的 zip。

### 方式 C：官方转换器（批量/反复导入）

嘉立创官方开源转换器：<https://github.com/easyeda/kicad-to-easyeda-eprj3>
用它把本工程目录转换成 `.eprj3`，再在嘉立创EDA里「文件 → 打开」。适合需要批量迁移的情况。

### 方式 D：直接用免费 KiCad 打开（兼容性最好）

1. KiCad 官方下载（免费，Windows 安装包约 1 GB）：<https://www.kicad.org/download/>
2. 建议 **KiCad 7.0.x**（本工程就是 7.0 格式）。
3. 双击 `前端板V1.kicad_pro` → 打开原理图/PCB；可 3D 预览、跑 DRC、导出 Gerber（导出后请与打样包核对）。

---

## 三、版本注意事项

| 项目 | 说明 |
| --- | --- |
| 原理图格式 | `version 20230121` = KiCad **7.0** |
| PCB 格式 | `version 20221018` = KiCad **7.0** |
| 可导入版本 | 嘉立创EDA专业版近年版本支持导入 KiCad 6/7；若提示「版本不支持 / 解析失败」，先装 KiCad 7.0.x 打开 → 另存一次 → 再导入 |
| 文件名 | 3 个文件必须同名同目录（`前端板V1.*`），否则工程关联会断 |
| 中文文件名 | zip 内使用 UTF-8 中文名；若某版本解压乱码，把 zip 内文件重命名为 ASCII（如 `FrontendV1.kicad_*`）再导入，工程内部名称无需改 |
| 工程内 project 名 | 符号实例里写的是 `前端板V1`（与 .kicad_pro 文件名一致）；若改名，请三处同步（.kicad_pro 文件名、instances 的 project 名） |

---

## 四、导入后保留的内容 / 需要重做的内容

### PCB（基本无损）

| 内容 | 导入后 |
| --- | --- |
| 34 个封装、70 个焊盘（含钻孔 0.8/0.9/1.0/1.1/1.3/3.2 mm） | ✅ 保留（自定义封装会变成「普通封装」，焊盘/丝印/钻孔数据不变，但不再挂库） |
| 227 段走线（层 F.Cu/B.Cu、线宽 0.25~0.5 mm、网络） | ✅ 保留 |
| 23 个过孔（0.45 钻 / 0.90 盘，F.Cu↔B.Cu） | ✅ 保留 |
| 板框 120×80、四角 2 mm 倒角、4×Φ3.2 非金属化安装孔 | ✅ 保留 |
| 底层 GND 铺铜（zone，8 点多边形，内缩 0.6 mm） | ⚠️ 需在嘉立创EDA里「重建铺铜/铺铜填充」；轮廓和网络保留，填充形状可能与其算法略有差异 |
| 网络表（15 个网络名） | ✅ 保留 |

### 原理图（符号会降级为普通符号）

| 内容 | 导入后 |
| --- | --- |
| 30 个元件实例（位号、数值、Footprint 字段） | ✅ 保留 |
| 66 段导线、44 个网络标签、22 个 GND/3V3 电源符号 | ✅ 保留（网络连接关系一致） |
| 内嵌的 10 个符号定义 | ⚠️ 转为嘉立创EDA的普通符号，可在图纸上正常显示/编辑；若要进个人库复用，需另存为库元件 |
| 符号 ↔ 封装关联（Footprint 字段 `B_V1:xxx`） | ⚠️ 嘉立创EDA 里可能需要重新指定一次封装/器件（封装内部自带焊盘，一般已能对上） |
| 标题栏/图框 | ⚠️ KiCad A3 图框不会带过去，改用嘉立创EDA自己的图框 |

### 其他常见提示

- DRC 规则（0.25 mm 间距、0.30 mm 最小线宽、0.45/0.90 过孔）需在嘉立创EDA里重新设置一遍，标准 2 层工艺均可通过。
- 原理图里的「网络标签」在导入后仍是网络标签，但**跨图/跨页连接**以嘉立创EDA的规则为准，导入后跑一次「设计 → 检查 DRC / 网络检查」。
- 若看到 `#PWR01...` 之类的电源符号位号，属正常（KiCad 惯例，不出现在 BOM）。

---

## 五、与打样 Gerber 的关系

| 项目 | 说明 |
| --- | --- |
| 打样文件 | 仍用 `01_hardware/pcb/Gerber_前端板V1_嘉立创.zip`（11 个文件：2 层铜箔/丝印/阻焊/板框 + PTH/NPTH 钻孔） |
| 坐标差异 | Gerber 与 `board.py` 用**左下角原点、y 向上**（0~120, 0~80）；本 KiCad 工程把 y 轴翻转为 KiCad 惯例（y 向下），所以板子方向与 Gerber 顶层视图一致，但文件里的 y 值 = 80 − 原 y。嘉立创EDA 内部可能再以板中心为参考，属正常现象 |
| 一致性 | `validate_kicad.py` 把 KiCad 里的每段走线（层/宽度/网络/端点）、每个过孔、每个焊盘的网络与 `pcb_fab.router_main()` / `board.py` 逐项比对，全部一致 |

---

## 六、自检结果（2026-11-23 生成时运行）

`python gen/validate_kicad.py` → **89 项通过，0 项失败**，关键项：

**工程/格式**
- 3 个文件括号配平、可整体解析（.kicad_pro 为合法 JSON）
- `kicad_pcb` 根节点、`version 20221018`；`kicad_sch` 根节点、`version 20230121`、图幅 A3、标题栏 title/rev/date 正确

**PCB**
- 网络名与 `board.py` 完全一致（15 个，不多不少），`net 0` 为空网络
- footprint 数量 = 34（30 元件 + 4 安装孔，含安装孔是**有意保留**的：它们也是 board.py 的 PARTS 之一，省略则封装数与设计不符）
- 焊盘总数 = 70，且**每个焊盘的 net 与网络表逐一相等**
- segment 数量 = **227** = Σ(每条 router 折线的 pts−1)；router 输出 60 条 track、287 个折点，折线按相邻点拆成直线段后共 227 段；每段的 layer/宽度/net/两端坐标与 router 输出完全一致
- via 数量 = **23**，位置/尺寸（0.9/0.45）/层（F.Cu↔B.Cu）/net 与 router 输出一致
- **GND 没有任何 track / via**（完全由底层铺铜连接）
- Edge.Cuts = 8 条线段且首尾相接闭合，顶点与 `board_outline_pts()` 一致
- 1 个 GND zone：层 B.Cu、网络 GND、多边形 = 板框内缩 0.6 mm 的 8 点、`fill yes`
- 全部 uuid/tstamp 唯一（567 个）

**原理图**
- 内嵌 10 个符号齐全（R/C/D/OPAMP8/TRANSFORMER/CONN2/CONN4/TP/GND/+3V3）
- 30 个元件实例（不含 4 个安装孔）+ 22 个电源符号，每个实例都有 `(instances (project ... (path /<根uuid> (reference ...) (unit 1))))` 与 uuid
- 66 段导线 = 66 个引脚，**每个引脚都有一条引出线，末端都是网络标签或电源符号**
- 逐引脚网络与 `board.py` 网络表**完全一致**（66 个引脚全对），15 个网络全部出现
- 44 个网络标签 + 22 个电源符号 = 66 = 引脚数；uuid 唯一；`sheet_instances (path "/" (page "1"))` 存在

---

## 七、已知限制

1. 本机**没有安装 KiCad / 嘉立创EDA**，因此没有做「真实软件打开」验证；已用独立的 S 表达式解析器 + 与设计源数据的逐项比对来代替（这能保证文件结构合法、数据一致，但不能 100% 保证不同版本软件的解析兼容性）。
2. 若 KiCad 或嘉立创EDA 打开时报错，请把**完整报错信息**（含行号/token 最佳）发回来，我可以针对性修正格式。
3. 铺铜填充、DRC 规则、图框属于导入后需要在嘉立创EDA里重做/重设的内容，见第四节。
