# AI Scientist

面向 Codex 和 Gemini / Antigravity 的科研协作技能。让同级智能体从不同角度调查一个科学问题，提出可证伪的解释，用真实数据检验，再根据证据修正判断。

**由研究问题决定工作方式。** 可以只做讨论，也可以直接检验一个明确预测。多个解释需要比较时，再使用匿名评审和 Elo 排序。技能不设固定人数、轮次或 token 上限，实际能力取决于宿主、模型和已授权资源。

## 哪些判断会影响研究结论

| 研究中的风险 | 可以采取的行动 |
|---|---|
| 问题重要，但已有数据无法区分答案 | 写出同一观测背后的不同解释，寻找能让预测分开的新测量 |
| 检索总回到同一群论文 | 让同级研究者从另一学科、历史术语或反方工作出发，检验原策略能否找回已知论文 |
| 摘要结论与实际证据不符 | 逐句对回原文的具体试验和表图，分清主分析与敏感性分析。归并共享数据集的报告 |
| 仪器、标签或样本选择造成表观发现 | 从原始记录重建分母，只用可疑捷径做基线，检查结果何时翻转 |
| 精度不足被误解为理论失败 | 区分固定样本过门槛、总体证据未决、能排除目标效应和根本未实测 |
| 多人一致但共享同一错误 | 独立重算关键量，比较合理分析选择，优先找误差来源不同的新证据 |

这些做法是按需使用的研究经验。日常咨询无需建账、填表或组织竞赛。

## 安装

克隆仓库后，只需要把 [ai-scientist](ai-scientist/) 子目录放入对应宿主的技能目录。保留文件夹名和内部结构。如果已安装过同名技能，先对比版本并保留本地改动。

```shell
git clone https://github.com/firefly-hefeng/ai-scientist.git
cd ai-scientist
```

| 环境 | 目标目录 | 调用方式 |
|---|---|---|
| Codex | `~/.codex/skills/ai-scientist` | `$ai-scientist` |
| Antigravity 桌面版及 CLI | `~/.gemini/config/skills/ai-scientist` | CLI 中用 `/ai-scientist` |
| 旧版 Gemini CLI | `~/.gemini/skills/ai-scientist` | 兼容目录，未单独运行旧版客户端 |

安装后新开会话。Codex 让协作者继承发起者配置，Antigravity 优先使用内置 `self`。相同模型的意见可能共享偏差，仍需核查原始证据。Python 脚本只管理研究记录与竞赛，不会自行启动模型或后台任务。

## 直接提问

> $ai-scientist 已知树干直径后，树高能否改善材积预测？请让同级研究者分别检查树高提供额外信息和直径建模不足这两种解释。用实测数据检验，说明什么证据会改变判断。

也可以要求“只读接手已有研究，找出尚未验证的假设和最关键的分歧”。没有必要为了讨论创建实验文件。

> $ai-scientist 我们的文献综述看起来很一致。请查最可能改变结论的漏项，追到原始证据。指出哪些工作使用了同一份数据，以及还有哪些分歧没解决。

## 验证安装与查看实例

在仓库根目录使用 Python 3.9 或更高版本运行。下列命令仅依赖标准库。

```shell
python -B ai-scientist/scripts/test_arena.py -v
python -B ai-scientist/scripts/arena.py trees verify
python -B ai-scientist/scripts/arena.py trees lineage
```

[黑樱桃树实例](trees/使用与验证.md)记录了 31 棵树、5 项候选假设和 2 项实测。加入树高后，两种模型设定下的留一预测平均绝对误差分别减少了 0.764 和 0.706 立方英尺。两次分析使用同一批树，属于探索性证据。Elo 只反映检验优先级。重新运行数值分析需要 NumPy，请按实例说明在副本中操作，避免覆盖冻结文件。

## 仓库导航

- [SKILL.md](ai-scientist/SKILL.md) 说明如何分工、区分竞争解释和判断证据。
- [调研与漏检排查](ai-scientist/references/search.md) 说明如何扩展检索范围、核实原文与判断何时收束。
- [科学判断与反例](ai-scientist/references/judgment.md) 从原始演讲、研究实例和方法论文提炼可迁移的研究经验。
- [运行手册](ai-scientist/references/protocol.md) 介绍可选的评审、实测登记和续研命令。
- [scripts](ai-scientist/scripts/) 包含竞赛、账本、谱系和回归测试。
- [trees](trees/) 保存带来源的公开数据、分析代码及冻结的评审和实测记录。Git 保留这两个目录的原始字节，以便跨系统核对摘要。

研究方法参考 [Google Co-Scientist 公开论文](https://arxiv.org/html/2502.18864v1)。本仓库是独立实现，不包含 Google 内部代码或模型。

## 开源许可

本项目的原创软件和文档使用 [MIT 许可](LICENSE)。示例中的树木测量值来自 [R datasets 的 trees](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/trees.html)，通过 [Rdatasets](https://vincentarelbundock.github.io/Rdatasets/index.html) 获取。原始测量值和外部文献不另行授予 MIT 许可。数据镜像未确定全部原始数据的具体许可，复用时请核对来源。
