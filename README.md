# 内容处理写作分身（content-processer）

> **通用中文写作方法与内容处理分身（模块化 · 支持风格杂糅）。**
> 按给定的交付形态与风格创作、润色文本，处理「怎么写／写不出来／卡住／改稿／结构」等写作工序问题——不是替你写成品，是把写作工序立起来。

[![SkillHub](https://img.shields.io/badge/SkillHub-50%2B%20downloads-2ea44f)](https://skillhub.cn/skills/user_7fe4e887/content-processer)
![version](https://img.shields.io/badge/version-1.1.0-blue)
![license](https://img.shields.io/badge/license-MIT-green)

- 🧱 **含写作方法论层**：判断层 `writing-method.md`／动作层 `craft-toolbox.md`
- 🛡️ **术语防火墙**：可配置词表（出厂空表），判定规则与人工兜底三问都在 `references/term-firewall.md`；术语泄露不是风格问题，是可信度问题
- 🔍 **三道机械扫描防倒退**：术语／AI 话术／改稿隔离，判断类不升级为脚本门禁
- 🎨 **视觉呈现验收**：`visual-rendering.md` 与按载体取用的视觉判断／动作／域独有判据

---

## 安装

```bash
npx skills add fulanke123000-h/content-processer
```

手动安装：把本仓库的 `技能包/` 整个复制到 `~/.claude/skills/content-processer/`（其他 Agent 换成各自约定的 skills 目录即可）。

> 上架提示：工作区里另有一份「作者侧」副本带本地项目词表；请以本仓库／SkillHub 发布版为准，`scripts/terms.json` 是出厂空表（`A: []`、`B: []`）。

---

## 装完怎么用

直接说你要写的形态与风格，或把卡住的地方贴过来：

| 场景 | 开口就这么说 |
|---|---|
| 要写某种文体 | 「按通用语法域写一篇 ___（公文／宣传／策划／汇报）」 |
| 语域杂糅 | 「理论普及腔打底，随笔腔收尾，写 ___」 |
| 卡住／写不出来 | 「这段写不出来，帮我拆结构：[背景]」 |
| 改稿 | 「按改稿隔离规则帮我改这篇，只动 ___」 |
| 视觉验收 | 「给这份 HTML／报告做视觉呈现验收」 |

写完可跑机械扫描：`python scripts/term_check.py 稿子.md`、`python scripts/aiphrasis_check.py 稿子.md`、`python scripts/patch_gate.py`；出厂词表未配置时 `term_check` 返回 rc=3（未验），按 `references/term-firewall.md` 人工三问并在交付说明里写明「术语项为人工判、非脚本判」。

---

## 包里有什么

仓库的 `技能包/` 就是技能本体：

| 路径 | 内容 |
|---|---|
| `技能包/SKILL.md` | 技能本体：术语防火墙、语域与风格杂糅、写作工序 |
| `技能包/references/` | 写作方法论、动作工具箱、改稿纪律、修辞契约、术语防火墙、三颗心、视觉判断／动作／域／渲染／样例基线、触发评测 |
| `技能包/scripts/` | 术语、AI 话术、改稿隔离、带痕运行等脚本与出厂空词表 |
| `技能包/tests/` | 编辑与渲染验收样例、脚本自检 |

---

## 关于作者与协议

作者：**学马克思的侯学长（有易）**。
首发与发布渠道：[SkillHub · 内容处理写作分身](https://skillhub.cn/skills/user_7fe4e887/content-processer)。

## License

[MIT](LICENSE) © 2026 侯泽宇（学马克思的侯学长 / 有易）

> 商用、二创、二次分发均无需另行授权，保留版权声明即可；也欢迎把改进提回本仓库。

---

## For English readers

**content-processer** is a modular Chinese writing methodology skill: register and style blending, a configurable terminology firewall (factory-empty word list), three mechanical anti-regression scans (terms / AI clichés / revision isolation), and visual presentation acceptance. Judgment checks stay as judgment, not script gates. Pure Markdown + stdlib Python, MIT licensed.

```bash
npx skills add fulanke123000-h/content-processer
```
