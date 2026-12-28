# AI Scientist

面向 Codex 和 Gemini / Antigravity 的科研协作技能。让同级智能体从不同角度调查一个科学问题，提出可证伪的解释，用真实数据检验，再根据证据修正判断。

## 科研工作流

本项目借鉴 [Google AI Co-Scientist 论文第 3 节](https://arxiv.org/html/2502.18864v1#S3)的假设生成、辩论、排序与进化机制。**由研究问题决定工作方式。** 技能不设固定人数、轮次或 token 上限，实际能力取决于宿主、模型和已授权资源。

![AI Scientist 科研工作流。文献咨询可直接综合证据。多个解释可并行探索，按需评审排序。已有明确预测可直接实测。复核后可以修正假设、另做独立确认，或报告结论与缺口。](docs/workflow.png)

[矢量 PDF](docs/workflow.pdf) · [可编辑 SVG](docs/workflow.svg) · [两轮实测示例](trees/使用与验证.md)

**如何读图**　虚线框表示可选步骤。Elo 帮助决定先检验什么，分数不能证明假设成立。若还有能改变判断的检验，就沿回箭头继续。缺少关键数据时，说明哪项判断仍未解决。独立确认单独记录，结果不再用于调整同一研究的假设。

<details>
<summary>与 Google AI Co-Scientist 的对应关系</summary>

| 论文中的职责 | 本项目如何完成 |
|---|---|
| Supervisor · 研究调度 | 主智能体按问题分派同级合作者，按需并行或分批执行。没有常驻的异步任务队列。 |
| Generation · 生成 | 结合文献、异常和已有观察提出竞争解释，写出可区分的预测。 |
| Reflection · 反思 | 合作者独立找反例，检查测量、对照和混杂，再交换证据。 |
| Proximity · 相似性分析 | 脚本查重，主持人按预测与检验合并相近方案。当前未实现论文中的假设相似度图。 |
| Ranking · 排序 | 多个方案难以取舍时，可匿名两两评审，交换左右顺序并复算 Elo，保留分歧。 |
| Evolution · 进化 | 根据评审和探索结果补证、修复、简化、分叉或组合。可以保留原假设，也可以换方向。 |
| Meta-review · 综合评议 | 主持人汇总分歧、共用假设与未决问题，供下一轮参考。没有单独常驻的元评审智能体。 |

同一智能体可承担多项职责。本仓库是独立实现，不包含 Google 内部代码或模型。

</details>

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
- [docs](docs/) 保存工作流的可编辑 SVG、矢量 PDF 和 README 使用的高清 PNG。修改流程时请同步更新三种格式。

## 开源许可

本项目的原创软件和文档使用 [MIT 许可](LICENSE)。示例中的树木测量值来自 [R datasets 的 trees](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/trees.html)，通过 [Rdatasets](https://vincentarelbundock.github.io/Rdatasets/index.html) 获取。原始测量值和外部文献不另行授予 MIT 许可。数据镜像未确定全部原始数据的具体许可，复用时请核对来源。
