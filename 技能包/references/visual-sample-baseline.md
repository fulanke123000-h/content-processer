# 视觉样本比对清单

> **归属**：本文件是 `references/visual-rendering.md` 的**样本比对增量**——那一份是视觉呈现的纪律正本（骨架先行／原生表格／生成后必须看渲染图／机检五件／三段式读图顺序），本文件只补"拿历史样本持续比对"的可执行资产。
> **不重复正本**：机检五件见 `visual-rendering.md`「五件可机检的」的机检五件，三段式读图顺序见该文件「生成后必须看渲染图，不能只核文本」一节的读图顺序，边界纪律见该文件「不新增脚本门禁」一条——本文件只引用，不重列（判据 4：两处都记必有一处落后）。
> **来源纪律**：下列字段全部是**外部查证的成熟框架**，逐项标出处，**不是某个特定项目原有，不伪装**。
> **门禁级别**：判断类 advisory——**不新增脚本门禁、不进任何门禁**（守 `visual-rendering.md`「不新增脚本门禁」的明文纪律）。

---

## 一、用户解法的成熟形态（为什么要做这份）

一种有效做法：回头看前面几期同类成品，直接读图比对——拒绝抽象判据、要拿历史样本持续比对。

调研确认这不是不专业，而是成熟方法的口头表达：

| 用户说法 | 成熟形态 | 出处 |
|---|---|---|
| "直接读图" | 风格画像：把主观感觉变成可执行、可复用、可迭代的显式资产 | 外部风格画像 skill 的入口说明（仅示意，不指向本机具体路径） |
| "前六期" | 参考样本至少 3 篇、推荐 5–10 篇 | 同文件「样本库」一节 |
| 读图后判断 | 先跑量化底盘、再抽 3–5 段 Few-shot 示例 | 同文件「比对流程」一节 |
| 你不满意就改 | 用户校准至少 1 轮、说可用才固化 | 同文件「用户校准」一节（外部参考样本） |
| 不许空泛 | 禁空泛结论、禁与样本证据不一致的判断 | 同文件「硬红线」节 |

---

## 二、分层方案（查什么、谁查）

| 层 | 查什么 | 手段 | 出处 |
|---|---|---|---|
| **机检五件（防倒退）** | 乱码／越界／溢出／底部净空／字号下限 | **见 `visual-rendering.md`「五件可机检的」**，有脚本跑脚本、没有就人工按序核；本文件不重复 | `visual-rendering.md`「五件可机检的」 |
| **结构层比对（人读图）** | 版式分类／字号阶梯比例／色彩面积 60-30-10／留白框架／锚点存在与呼吸空间／阅读路径／"像不像前几期" | 人读渲染图，按 `visual-rendering.md` 三段式读图顺序（先骨架→再原生性→最后生成痕迹） | tencent-pptx 的 design-principle.md ；ardot-poster 的 guidelines-poster.md  |
| **常量值层** | 具体 hex 色值／字体名／装饰具体项 | 可按项目改写，**不纳入比对** | tencent-pptx 的 design-principle.md ：`为本项目改造常量值是允许且必要的，但结构性约束（比例、阶梯、版式分类、装饰白名单结构、自检条件）禁止改造` |

---

## 三、样本库字段表（每期一行）

> 字段表正本：tencent-pptx 的 design-principle.md  STORY.md 逐页契约表 ＋ ardot-poster 的 guidelines-poster.md  七角色字阶表。

| 字段 | 填什么 | 出处 |
|---|---|---|
| `sample_id` | 样本唯一编号 | 自建（索引用） |
| `期号` | 第几期／哪一版 | 自建 |
| `文件哈希` | 该期渲染图源文件哈希（防样本被换） | 自建（可复算） |
| `Layout_Contract_ID` | 版式合同编号（P01–P10／L01–L20／S01） | ardot-poster ／ardot-slides  |
| `Hero 类型与占比` | 主视觉是标题还是图；视觉质量≥次元素 4× | ardot-poster |
| `字阶表（7 角色实测 px）` | Hero/Title/Subtitle/Section label/Body/Meta/Footer 实测字号 | ardot-poster  |
| `字体数` | ≤2（硬禁令） | ardot-poster CRAP Repetition |
| `颜色角色数＋60-30-10 占比` | 主色/辅色/强调色面积比 | ardot-poster  |
| `阅读路径 1→5` | Hero→Main Title→Subtitle→Supporting→Footer 是否成立 | ardot-poster  |
| `hero 与次元素视觉质量比` | ≥4×（ardot-poster 默认），4×–10× 为佳 | ardot-poster |
| `负空间占比` | 极简 30–50%／密集 15–25%，最小 4% 短边 | ardot-poster  |
| `边距 %短边` | ≥4% | ardot-poster  |
| `三处可指认的视觉锚` | 供 Few-shot 人读图对照用 | wechat-style-profiler  |
| `与上一期的差异说明` | 本期改了什么结构层字段 | 自建（比对输出） |

**可编辑性字段（并集，不另起表）**：`源文件格式（docx/pptx/xlsx/md 非图片 PDF）`／`文图分离（文字是独立可编辑文本层、不烤进 SVG/PNG）`／`同 level 同字号`／`shape 命名清晰`。出处：course-design-team 的 courseware-maker.md 、tencent-pptx 的 design-principle.consulting.md、agent-error-checker 的 SKILL.md  判据15、agent-assignment-aligner 的 10-gaps.md 。

---

## 四、比对流程（照搬 wechat-style-profiler 骨架）

1. **读图 ≥3 期建基线画像**：至少 3 期、推荐 5–10 期（wechat-style-profiler ）。
2. **脚本出数值底盘**：机检五件＋扩展项，先过一遍（`visual-rendering.md`「五件可机检的」机检五件："生成后先跑，过了才人读"）。
3. **人判抽 3–5 个视觉锚＋差异**：从样本里抽 Few-shot 示例（wechat-style-profiler ）。
4. **用户校准至少 1 轮**：定点修正、用户说可用才固化（同文件「用户校准」一节（外部参考样本））。
5. **输出"本期 vs 基线"逐项差异表**：**禁止空泛结论，必须给示例、比例或频率**；**禁止与样本证据不一致的判断**。

**人读图顺序**：按 `visual-rendering.md` 的三段式读图顺序——先看整体骨架（封面/目录/章节/结尾）→ 再看每张表是不是原生 → 最后扫生成痕迹（多余引号/黑线/溢出/错页）。本文件不重列。

---

## 五、CRAP 四原则（判断时的人话口径，不是脚本判据）

> 出处：ardot-poster 的 guidelines-poster.md （Robin Williams《The Non-Designer's Design Book》）。

- **Contrast**：`make the important things obviously different. Vary size, weight, color, or texture by a LARGE margin. Subtle contrast = no contrast.` 规则：两样东西若不同，就要**很不同**——差 2px 像错误，差 50% 才像故意。
- **Repetition**：`pick a few signature elements ... and repeat them. Repetition creates identity and rhythm, and ties scattered elements into a system.` —— 这就是"像不像前几期"的正式名字。
- **Alignment**：`every element must align to something: a grid column, another element's edge, a baseline. Eyeballed placement is forbidden.`
- **Proximity**：`group related info tightly; separate unrelated info clearly. The viewer should perceive 3–5 distinct groups, not 15 floating items.` 组间距 ≥ 组内距 3×。

**验证方法**：瞇眼测试——画面模糊后看哪处最突出；若不是想让人先看到的，层级要调（NNG 方法，多包同向）。**NNG 直链 404，此为搜索摘要级引用，不冒充原文逐字。**

---

## 六、边界

- **判断类不做脚本门禁**：`visual-rendering.md`「不新增脚本门禁」的明文纪律，本文件是**人读图时的比对清单**，不是新增 check 脚本。
- **机检五件是防倒退、不保证好看**：`visual-rendering.md` 原文 `不保证好看，保证不出硬伤。没有现成脚本时人工按此顺序核，不为此新增门禁脚本。`
- **不比常量值层**：具体 hex/字体名可按项目改，改了不算"不一致"（tencent-pptx ）。
- **本件只出证不放行**：视觉是否合格仍由人签，收口结论"意图未验证（待人签）"。
