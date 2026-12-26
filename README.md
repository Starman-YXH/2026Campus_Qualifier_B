# 2026 电赛校赛 B 题 · 单相功率分析仪

> TI Cup 2026 Campus Qualifier · Problem B

**弱电板当前版本为 [LV2R](01_hardware/pcb/weak_LV2R/README.md)。** 已完成工程文件检查，实物试装、整机标定和功率分析仪比测待做。早期 [弱电板 V1.1](01_hardware/pcb/weak_V1.1/README.md) 及其 [BOM](01_hardware/pcb/weak_V1.1/bom_lv/) 收在同一版本目录。

> **[强电板复核与原工程](01_hardware/pcb/strong_20261227/README.md) · 待修订，禁止投板、上电或直连 LV2R。** T1、T2 的八个钻孔均大于铜盘，板外保护及取样接口待复核。[查看问题定位图](01_hardware/pcb/strong_20261227/02_review/Review.svg)

## 1. 项目目标

采用电池供电，测量外部隔离变压器副边的电压、电流、有功功率、功率因数及谐波，支持相位补偿和波形显示。利用原、副边有功功率计算变压器效率，另通过外接直流表测量整机输入功率。

| 目标 | 设计要求 |
| --- | --- |
| 副边量程 | 0.5–50 Vrms、0.1–4 Arms，负载总视在功率 ≤ 200 VA |
| 测量误差 | 电压、电流 ≤ 1%，THD、基波及 2–10 次谐波有效值 ≤ 2% |
| 供电 | 电池外置，整机正常工作功耗 ≤ 2 W |

以上为设计目标，验收以原题原文和指定的参考功率分析仪为准。

### [PCB 版本索引](01_hardware/pcb/README.md) · 当前弱电板资料

| 用途 | 文件 |
| --- | --- |
| 打开工程 | [嘉立创 EDA 专业版工程目录](01_hardware/pcb/weak_LV2R/LV2R/) · [打开方法和版本说明](01_hardware/pcb/weak_LV2R/README.md) |
| 查看设计 | [原理图](01_hardware/pcb/weak_LV2R/01_project/Schematic.png) · [PCB 顶层](01_hardware/pcb/weak_LV2R/01_project/PCB.png) · [底层](01_hardware/pcb/weak_LV2R/01_project/Bottom.png) |
| 装配与联调 | [装配表](01_hardware/pcb/weak_LV2R/01_project/Assembly.md) · [BOM](01_hardware/pcb/weak_LV2R/03_data/BOM.csv) · [引脚表](01_hardware/pcb/weak_LV2R/03_data/Pins.csv) |
| 设计复核 | [布线与 DRC](01_hardware/pcb/weak_LV2R/02_review/README.md) · [电路核算](01_hardware/pcb/weak_LV2R/02_review/Analog.md) · [验证与验收计划](01_hardware/pcb/weak_LV2R/02_review/Acceptance.md) |

## 2. 目录结构

| 目录 | 用途 | 关键交付物 |
| --- | --- | --- |
| `00_docs/` | 赛题、数据手册、参考标准 | 题目、评分标准、芯片手册、国标 |
| [`01_hardware/`](01_hardware/README.md) | 原理图、PCB、BOM、互感器与调理电路 | 打样文件、BOM、设计计算书 |
| `02_firmware/` | MCU 程序、ADC 采样、显示、按键 | 可编译工程、发布固件 |
| `03_algorithms/` | DFT/FFT、THD、相位补偿、功率计算 | 算法实现 + 公式推导 |
| `04_test/` | 测试记录、校准数据、误差分析 | 原始数据、误差报告 |
| `05_reports/` | 设计报告、图表、答辩材料 | 最终报告、PPT |
| `06_references/` | 文献、开源参考、芯片资料 | 索引 + 来源链接 |
| `99_archive/` | 历史版本、废弃方案 | 归档说明 |

各目录的详细放置规则见目录内 `README.md`。

## 3. 通用命名规范

```
<日期>_<主题>_<条件或版本>.<扩展名>
```

- **日期**：`YYYYMMDD`，如 `20260420`
- **主题**：ASCII 蛇形或简短中文，避免空格
- **版本**：`v1.0` / `revA`；硬件用 `revA/B/C`
- **禁止**：`最终版`、`最终版2`、`真的最终版`、`新建文件夹(3)`

示例：
- `20260420_THD标定_负载50%_v1.2.csv`
- `mainboard_revA_sch.pdf`
- `thd_calc_v1.2.py`

**代码与工程文件路径统一用 ASCII**（Keil / GCC / ArmClang 对中文路径和空格兼容性差），中文只用于文档内容与报告文件名。

## 4. Git 约定

- 主分支 `main`，可直接提交（小团队）；多人并行时用 `feat/xxx`、`fix/xxx` 分支。
- 提交信息前缀：

  | 前缀 | 用途 |
  | --- | --- |
  | `feat:` | 新功能 / 新算法 / 新模块 |
  | `fix:` | 修 bug |
  | `hw:` | 硬件设计变更（原理图、PCB、BOM） |
  | `test:` | 测试数据、校准 |
  | `docs:` | 文档、报告 |
  | `chore:` | 目录、脚本、配置 |

  例：`feat(adc): 加入双通道同步采样 DMA 配置`

- 打样前、提交报告前给当前状态打 tag：`git tag -a hw-revA -m "首次打样"`、`git tag -a report-v1.0`。
- **二进制大文件**（>10 MB 的 PDF、CSV、PCB 压缩包）建议启用 Git LFS：

  ```bash
  git lfs install
  git lfs track "*.pdf" "*.csv" "*.step"
  git add .gitattributes
  ```

- 首次使用 Git 时配置提交身份：

  ```bash
  git config --global user.name  "你的名字"
  git config --global user.email "你的邮箱"
  ```

## 5. 快速自检

- [ ] `00_docs/` 有赛题原件与评分标准
- [ ] `01_hardware/` 的原理图与 PCB 版本号一致，BOM 与实物一致
- [ ] `02_firmware/` 能在干净环境下编译通过（记录工具链版本）
- [ ] `03_algorithms/` 每个算法有输入/输出/定标说明
- [ ] `04_test/` 每组数据的测试条件可复现
- [ ] `05_reports/` 图表源文件与导出文件同时入库
