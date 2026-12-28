# AI Scientist

面向 Codex 和 Gemini / Antigravity 的科研协作技能。让同级智能体从不同角度调查一个科学问题，提出可证伪的解释，用真实数据检验，再根据证据修正判断。

## 科研工作流

本项目借鉴 [Google AI Co-Scientist 论文第 3 节](https://arxiv.org/html/2502.18864v1#S3)的假设生成、辩论、排序与进化机制。**由研究问题决定工作方式。** 技能不设固定人数、轮次或 token 上限，实际能力取决于宿主、模型和已授权资源。

```mermaid
flowchart TB
    Q(["明确科学问题"]) --> A["同级智能体并行探索<br/>查文献 · 提假设 · 找反例"]
    A --> P["Proximity · 假设相似度图<br/>核对前提与预测差异"]
    P -->|需要比较| R["匿名评审与 Elo 排序"]
    P -->|无需排序| T["用真实数据检验"]
    R --> T
    T --> M["Meta-review · 跨轮评议<br/>核查分歧、实测与样本复用"]
    M -->|修正假设或转向| A
    M -->|已有答案或缺关键数据| O(["报告结论、局限与待查证据"])
    M -.-> C["独立确认 · 另行授权"]
    C --> O
    Q -->|预测明确| T
    Q -->|仅需调研| O

    classDef terminal fill:#18354a,color:#fff,stroke:#18354a
    classDef step fill:#f1f6fa,color:#173549,stroke:#8ba8bb
    classDef review fill:#e4f5f1,color:#105b57,stroke:#26877f,stroke-width:2px
    classDef optional fill:#fff6e8,color:#7c4512,stroke:#b97732,stroke-dasharray:5 3
    class Q,O terminal
    class A,T step
    class P,M review
    class R,C optional
```

[高清 PNG](docs/workflow.png) · [矢量 PDF](docs/workflow.pdf) · [可编辑 SVG](docs/workflow.svg) · [两轮实测示例](trees/使用与验证.md)

**如何读图**　可直接调研或实测。虚线框表示可选步骤。Elo 帮助决定先检验什么，分数不能证明假设成立。若仍有能改变判断的检验，就沿回箭头继续。独立确认单独记录，结果不回流到探索。

**Proximity 帮助寻找有意义的对照。** 图中分别记录措辞重叠、假设派生和研究者给出的科学关系。同级合作者可以指出两个用词相近的假设做出了相反预测，也可以连接术语完全不同的解释。相似度不淘汰候选，不改写 Elo。

**Meta-review 帮助判断下一轮值得做什么。** 主持人可追溯每轮选择、匿名评审理由和实测结果，检查少数意见、反复使用的数据及未实测方向。每次续研可把依据和建议交给新一轮探索者，后者可以反驳或另选方向。

<details>
<summary>与 Google AI Co-Scientist 的对应关系</summary>

| 论文中的职责 | 本项目如何完成 |
|---|---|
| Supervisor · 研究调度 | 主智能体按问题分派同级合作者，按需并行或分批执行。没有常驻的异步任务队列。 |
| Generation · 生成 | 结合文献、异常和已有观察提出竞争解释，写出可区分的预测。 |
| Reflection · 反思 | 合作者独立找反例，检查测量、对照和混杂，再交换证据。 |
| Proximity · 相似性分析 | 对主张、预测和检验分别计算词面相似度，叠加派生关系和同级智能体的语义评议。可导出 Mermaid。 |
| Ranking · 排序 | 多个方案难以取舍时，可匿名两两评审，交换左右顺序并复算 Elo，保留分歧。 |
| Evolution · 进化 | 根据评审和探索结果补证、修复、简化、分叉或组合。可以保留原假设，也可以换方向。 |
| Meta-review · 综合评议 | 脚本复原历轮证据和分歧，智能体归纳共享前提、漏检与反证，并把可追溯的评议传入下一轮。 |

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

> $ai-scientist 请复盘 trees 的两轮研究。查看假设图和历轮评审，哪些方案措辞不同却共享同一假设？哪些判断仍缺独立证据？提出能区分解释的新检验，并说明什么结果会让你改变主意。

> $ai-scientist 我们的文献综述看起来很一致。请查最可能改变结论的漏项，追到原始证据。指出哪些工作使用了同一份数据，以及还有哪些分歧没解决。

## 验证安装与查看实例

在仓库根目录使用 Python 3.9 或更高版本运行。下列命令仅依赖标准库。

```shell
python -B ai-scientist/scripts/test_arena.py -v
python -B ai-scientist/scripts/arena.py trees verify
python -B ai-scientist/scripts/arena.py trees lineage
python -B ai-scientist/scripts/arena.py trees proximity
python -B ai-scientist/scripts/arena.py trees proximity --mermaid
python -B ai-scientist/scripts/arena.py trees meta-review
```

上面的研究查询均为只读。`proximity --mermaid` 输出该研究的假设图源码，可粘贴进 Mermaid 代码块。数字边表示词面重叠，箭头表示派生，评议边的序号对应 JSON 中的具体理由。如何补充关系、保留不同意见并传给下一轮，见[运行手册](ai-scientist/references/protocol.md)。

[黑樱桃树实例](trees/使用与验证.md)记录了 31 棵树、5 项候选假设和 2 项实测。加入树高后，两种模型设定下的留一预测平均绝对误差分别减少了 0.764 和 0.706 立方英尺。两次分析使用同一批树，属于探索性证据。Elo 只反映检验优先级。重新运行数值分析需要 NumPy，请按实例说明在副本中操作，避免覆盖冻结文件。

**一个容易误判的例子**　N1 与 C2 的词面相似度只有约 0.095，但 C2 正是由 A1 和 N1 组合而来。两者都追问直径曲率能否解释树高增益，使用的模型和具体预测却不同。`meta-review` 的 `recurring_untested` 会列出 N1 在第 1、2 轮都参加评审，仍未直接实测。C2 的结果可以启发对 N1 的判断，不能替它登记一次实测。

## 仓库导航

- [SKILL.md](ai-scientist/SKILL.md) 说明如何分工、区分竞争解释和判断证据。
- [调研与漏检排查](ai-scientist/references/search.md) 说明如何扩展检索范围、核实原文与判断何时收束。
- [科学判断与反例](ai-scientist/references/judgment.md) 从原始演讲、研究实例和方法论文提炼可迁移的研究经验。
- [运行手册](ai-scientist/references/protocol.md) 介绍可选的评审、实测登记和续研命令。
- [scripts](ai-scientist/scripts/) 包含竞赛、账本、谱系和回归测试。其中 [study_review.py](ai-scientist/scripts/study_review.py) 从已校验的历史重建图和跨轮评议。
- [trees](trees/) 保存带来源的公开数据、分析代码及冻结的评审和实测记录。Git 保留这两个目录的原始字节，以便跨系统核对摘要。
- [docs](docs/) 保存上方 Mermaid 源码的 PNG、PDF 和 SVG 导出稿。修改流程时请同步更新三种格式。日常使用技能无需安装 Mermaid。

## 开源许可

本项目的原创软件和文档使用 [MIT 许可](LICENSE)。示例中的树木测量值来自 [R datasets 的 trees](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/trees.html)，通过 [Rdatasets](https://vincentarelbundock.github.io/Rdatasets/index.html) 获取。原始测量值和外部文献不另行授予 MIT 许可。数据镜像未确定全部原始数据的具体许可，复用时请核对来源。
