# 2026 电赛校赛 B 题 — 项目仓库

> TI Cup 2026 Campus Qualifier · Problem B
> 状态：目录骨架已建立，内容待填充

## 1. 项目目标

（待填：B 题完整任务描述、技术指标、评分要点。题目原件放 `00_docs/`。）

核心链路：**互感器取样 → 信号调理 → ADC 采样 → DFT/FFT 分析 → 参数计算 → 显示/上传**

## 2. 目录结构

| 目录 | 用途 | 关键交付物 |
| --- | --- | --- |
| `00_docs/` | 赛题、数据手册、参考标准 | 题目、评分标准、芯片手册、国标 |
| `01_hardware/` | 原理图、PCB、BOM、互感器与调理电路 | 打样文件、BOM、设计计算书 |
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

- 首次配置身份（本机尚未配置，需先执行）：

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
