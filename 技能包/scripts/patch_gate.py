#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""改稿隔离门禁 / Revision gate

设计意图：解决"改一个错、引入两个错"。所有改动先写进 patch.json（隔离区），
由本脚本统一检测；任何一项不过，整批拒绝，正文一字不动。

用法：
    python patch_gate.py patch.json --body 稿子.md              # 校验 + 合并
    python patch_gate.py patch.json --body 稿子.md --dry        # 只校验
    python patch_gate.py patch.json --body 稿子.md --terms 项目词表.json   # 用项目词表
    python patch_gate.py patch.json                             # body 写在 patch.json 里
  选项：--body <稿子>／--body=<稿子>；--terms <词表>／--terms=<词表>；--dry；--help
  未知选项一律 rc=2（不静默忽略）。body 相对路径先按当前目录找，找不到再按 patch.json 目录找。
  退出码：0 通过/已合并；1 patch.json 读不出；2 拒合并/用法错/正文读不出/无或空 replacements/缺 body；3 依赖降级

patch.json 格式：
{
  "note": "本次改动说明",
  "body": "稿子.md",                     // 可选，命令行 --body 优先
  "allowed_terms": ["示例自造词"],        // 本篇允许出现的 B 档自造词（只对 B 档生效，A 档永不放行），默认空
  "allow_hard": [{"term": "值得注意的是", "reason": "学术语境承接词/定稿出处"}],  // 必填 reason；裸串 rc=2
  "contract": "契约.md",                 // 可选：跨文件契约（默认不启用，见下）
  "also_changed": ["另一处.md"],          // 可选：本轮同批改动的引用文件
  "replacements": [
    {"old": "正文中的旧文本（须唯一）", "new": "新文本"}
  ]
}

跨文件契约（contract，可选，默认不启用）：
  契约文件（Markdown）每条：
    - 原文：必须逐字出现的整句
      - 引用：某个文件.md
      - 引用：另一个文件.md
  （也容忍 `- **原文**：…` / 省略列表符的 `原文：…`；冒号全角半角均可。）
  patch 的 old/new 若包含、落在或**部分重叠**（公共子串 ≥ 4 字）任一条「原文」，
  则所有登记引用文件必须全部列进 also_changed，否则整批拒绝 rc=2；
  契约文件本身自动视为同批（不必列进 also_changed）。
  路径基准：contract、also_changed、契约里的「引用」都相对 **patch.json 所在目录**。
  契约只立一份正本，不许把整句抄进 patch 充当第二份。

词表三态（与 term_check.py 同口径）：
  未配置（出厂空表）      -> 打印 [SKIP·未验]，术语项跳过，其余检查照常（不阻塞合并）
  已配置但 A/B 皆空/读不出 -> FAIL rc=1/rc=2，拒绝合并
  命中 A 档 / 未授权 B 档  -> 拒绝合并

检测项（任一不过即整批拒绝）：
  1. old 必须在正文中唯一命中
  2. new 不得含硬禁话术（复用 aiphrasis_check.py 词表）
  3. new 不得含破折号 ——
  4. new 不得含 ASCII 直引号 "
  5. new 不得引入禁用自造词（复用 term_check.py 词表，allowed_terms 仅豁免 B 档）
  6. new 不得含「不是X。是Y。」断句节拍（句内对举是正面指纹，不拦）
  7. 新增数字与英文专名会被列出，强制人工核实（不拦截，但必须逐条确认）；中文专名脚本抓不了，移交人工

合并写入保留原文换行符（LF 稿不改成 CRLF），先写同目录临时文件再 os.replace 原子替换。

配套三原则见 references/revision-discipline.md：
  净减少 / 改前列影响面 / 能用改旧句解决的不新写句子。
"""
import io
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# 复用同目录的两套词表，避免两处维护
try:
    import aiphrasis_check as ac
    HARD = [w for group in ac.HARD.values() for w in group] if isinstance(ac.HARD, dict) else list(ac.HARD)
    # 与 aiphrasis_check 同源：只禁"断成两句"的节拍；句内对举是正面指纹，不拦
    BEAT = [r"不是[^。；\n]{2,20}?[。]\s*是", r"不叫[^。；\n]{2,20}?[。]\s*叫"]  # 只认句号断句；句内逗号对举不拦
except Exception as _e:
    # ★ 降级必须出声并置标志，入口处 rc=3 拒绝签发通过（checker 判据1 假绿门禁）
    _DEGRADED_A = True
    print("[WARN] aiphrasis_check 导入失败（%s: %s）——本轮按降级词表检查，不许签发通过。" %
          (type(_e).__name__, str(_e)[:120]), file=sys.stderr)
    # fallback 须与 aiphrasis_check.py 的 EXEMPT 同步：旧 fallback 曾硬列 5 词
    # （换句话说／归根结底／说到底／本质上／更重要的是），它们已在 EXEMPT 的 9 词观察项里，不得在此复活为硬禁。
    HARD = ["更狠的一手", "还有一类", "先把话说准", "真正要紧的是", "值得注意的是", "由此可见"]
    BEAT = [r"不是[^。；\n]{2,20}?[。]\s*是", r"不叫[^。；\n]{2,20}?[。]\s*叫"]  # 只禁断成两句

try:
    import term_check as tc
    FORBIDDEN_A = list(getattr(tc, "A_TERMS", []))
    FORBIDDEN_B = list(getattr(tc, "B_TERMS", []))
except Exception as _e:
    _DEGRADED_T = True
    print("[WARN] term_check 导入失败（%s: %s）——禁词项本轮不可用，不许签发通过。" %
          (type(_e).__name__, str(_e)[:120]), file=sys.stderr)
    FORBIDDEN_A, FORBIDDEN_B = [], []  # 词表统一由 term_check.py 的 terms.json 提供；默认空表


def zh(t):
    return len(re.findall(r"[\u4e00-\u9fff]", t))


def check_new(new, allowed, allow_hard=None):
    """allowed 只豁免 B 档；A 档任何授权都不放行。"""
    allow_hard = allow_hard or []
    probs = []
    for w in HARD:
        if w in new and w not in allow_hard:
            probs.append("硬禁话术：%s" % w)
    if "——" in new:
        probs.append("含破折号 ——（%d 处）" % new.count("——"))
    if '"' in new:
        probs.append('含 ASCII 直引号 "')
    for w in FORBIDDEN_A:
        if w in new:
            probs.append("含禁用自造词（A 档，授权不放行）：%s" % w)
    for w in FORBIDDEN_B:
        if w not in allowed and w in new:
            # 与 term_check 同口径：先把更长的 B 档词抹掉，避免长词掩盖短词
            probe = new
            for other in sorted(FORBIDDEN_B, key=len, reverse=True):
                if len(other) > len(w):
                    probe = probe.replace(other, "")
            if w not in probe:
                continue
            probs.append("含禁用自造词（B 档）：%s" % w)
    for pat in BEAT:
        for m in re.finditer(pat, new):
            probs.append("含断句判断节拍：%s" % m.group(0))
    return probs


def _lcs_len(a, b):
    """最长公共子串长度（用于判断替换是否部分触及契约句）。"""
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    best = 0
    for ca in a:
        cur = [0] * (len(b) + 1)
        for j, cb in enumerate(b, 1):
            if ca == cb:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
        prev = cur
    return best


def parse_contract(path):
    """解析契约文件，返回 [(原句, [引用文件...]), ...]。

    容忍：行首 `- ` 可省；`原文` 可加粗（`**原文**`）；冒号全角/半角均可。
    """
    entries = []
    cur = None
    with io.open(path, encoding="utf-8") as f:
        for raw in f:
            st = raw.strip()
            m = re.match(r"^(?:[-*]\s*)?(?:\*\*)?原文(?:\*\*)?\s*[：:]\s*(.+)$", st)
            if m:
                cur = [m.group(1).strip(), []]
                entries.append(cur)
                continue
            # 只认「列表项行首」的 引用：行（必须以 - 或 * 起头，容忍加粗），说明文字里的「引用：」不算
            m2 = re.match(r"^[-*]\s*(?:\*\*)?引用(?:\*\*)?\s*[：:]\s*(.+)$", st)
            if cur is not None and m2:
                cur[1].append(m2.group(1).strip())
            elif st.startswith("- 原文") or st.startswith("原文"):
                cur = None
    return entries


def _touches(old, new, sent):
    """old/new 是否触及契约句：互为子串，或公共子串 ≥ 4 字（部分重叠）。"""
    if old and (old in sent or sent in old):
        return True
    if new and (new in sent or sent in new):
        return True
    if old and _lcs_len(old, sent) >= 4:
        return True
    if new and _lcs_len(new, sent) >= 4:
        return True
    return False


def check_contract(cfg, patch_dir, reps):
    """跨文件契约校验。返回 (blocked, messages, touched_count)。未启用时 blocked=False。"""
    cpath = cfg.get("contract")
    if not cpath:
        return False, [], 0
    msgs = []
    if not os.path.isabs(cpath):
        cpath = os.path.join(patch_dir, cpath)
    cpath = os.path.abspath(cpath)
    if not os.path.isfile(cpath):
        return True, ["契约文件不存在：%s（contract 启用却读不出 -> 整批拒绝）" % cpath], 0
    try:
        entries = parse_contract(cpath)
    except (UnicodeDecodeError, OSError) as e:
        return True, ["契约文件读不出：%s（%s）" % (cpath, e)], 0
    if not entries:
        return True, ["契约文件里没有任何「- 原文：…」登记（契约空 = 配置后失效 -> 整批拒绝）"], 0
    for sent, refs in entries:
        if not refs:
            return True, ["契约条目缺「引用：」文件：%s" % sent[:24]], 0
    changed = set()
    for p in cfg.get("also_changed", []) or []:
        ap = p if os.path.isabs(p) else os.path.join(patch_dir, p)
        changed.add(os.path.normcase(os.path.abspath(ap)))
    changed.add(os.path.normcase(cpath))  # 契约文件本身自动视为同批
    touched = 0
    missing = []
    for sent, refs in entries:
        if not any(_touches(r.get("old", "") or "", r.get("new", "") or "", sent) for r in reps):
            continue
        touched += 1
        for ref in refs:
            ap = ref if os.path.isabs(ref) else os.path.join(patch_dir, ref)
            ap = os.path.abspath(ap)
            apn = os.path.normcase(ap)
            if apn not in changed:
                missing.append("「%s…」缺同批改动：%s" % (sent[:18], ap))
            elif not os.path.isfile(ap):
                missing.append("「%s…」登记的同批文件不存在：%s" % (sent[:18], ap))
    if touched:
        msgs.append("契约：触及 %d 条；登记引用文件未同批改动 %d 处" % (touched, len(missing)))
    else:
        msgs.append("契约：%d 条均未被本轮改动触及" % len(entries))
    msgs.extend(missing)
    return bool(missing), msgs, touched


def new_facts(old, new):
    nums_old = set(re.findall(r"\d+(?:\.\d+)?%?", old))
    nums_new = set(re.findall(r"\d+(?:\.\d+)?%?", new))
    names_old = set(re.findall(r"[A-Z][A-Za-z]{2,}", old))
    names_new = set(re.findall(r"[A-Z][A-Za-z]{2,}", new))
    return sorted(nums_new - nums_old), sorted(names_new - names_old)


def _write_atomic(path, text):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".patch_gate_", suffix=".tmp", dir=d)
    try:
        with io.open(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main():
    if ("-h" in sys.argv or "--help" in sys.argv):
        if len(sys.argv) == 2:
            print(__doc__)
            return 0
        print("✗ --help 须单独使用（不能与稿件／patch 参数同传）", file=sys.stderr)
        return 2
    argv = sys.argv[1:]
    dry = "--dry" in argv
    body_path = None
    terms_arg = None
    args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--dry":
            i += 1; continue
        if a == "--body":
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
                print("✗ --body 缺少稿件路径"); return 2
            body_path = argv[i + 1]; i += 2; continue
        if a.startswith("--body="):
            body_path = a.split("=", 1)[1]
            if not body_path.strip():
                print("✗ --body= 缺少稿件路径"); return 2
            i += 1; continue
        if a == "--terms":
            if i + 1 >= len(argv) or argv[i + 1].startswith("--") or not argv[i + 1].strip():
                print("✗ --terms 缺少词表路径"); return 2
            terms_arg = argv[i + 1]; i += 2; continue
        if a.startswith("--terms="):
            terms_arg = a.split("=", 1)[1]
            if not terms_arg.strip():
                print("✗ --terms= 缺少词表路径"); return 2
            i += 1; continue
        if a.startswith("--"):
            print("✗ 未知参数：%s（见 --help）" % a); return 2
        if args:
            print("✗ 只接受一个 patch.json 位置参数（多余的：%s）" % a); return 2
        args.append(a); i += 1

    if not args:
        print(__doc__)
        return 2

    patch_path = os.path.abspath(args[0])
    patch_dir = os.path.dirname(patch_path)
    try:
        cfg = json.load(io.open(patch_path, encoding="utf-8-sig"))
    except Exception as e:
        print("读取 patch.json 失败：%s" % e)
        return 1
    if not isinstance(cfg, dict):
        print("✗ patch.json 顶层须为对象"); return 2

    if body_path is not None:
        if not isinstance(body_path, str) or not body_path.strip():
            print("✗ --body 不能为空"); return 2
    else:
        body_path = cfg.get("body")
        if body_path is None:
            print("未指定正文：用 --body 稿子.md，或在 patch.json 里写 \"body\" 字段")
            return 2
        if not isinstance(body_path, str) or not body_path.strip():
            print("✗ body 须为非空字符串"); return 2
    if not os.path.isabs(body_path) and not os.path.exists(body_path):
        alt = os.path.join(patch_dir, body_path)
        if os.path.exists(alt):
            body_path = alt

    try:
        with io.open(body_path, "r", encoding="utf-8-sig", newline="") as f:
            body = f.read()
    except (UnicodeDecodeError, OSError) as e:
        print("读取正文失败（编码或权限）：%s — %s" % (os.path.abspath(body_path), e))
        return 2

    # ★ 前置：先校验 allow_hard 格式，再判词表三态——否则出厂空词表下裸串 rc=2 永远不可达。
    if globals().get("_DEGRADED_A") or globals().get("_DEGRADED_T"):
        print("结论：**[DEGRADED]** 依赖导入失败，本轮检查不完整，不许签发通过（rc=3）。")
        return 3
    if "contract" in cfg:
        if cfg["contract"] is None:
            print("✗ contract 为 null（不启用请删掉该字段；显式写了就必须是有效路径）"); return 2
        if not isinstance(cfg["contract"], str):
            print("✗ contract 须为字符串"); return 2
        if not cfg["contract"].strip():
            print("✗ contract 为空字符串（配置后失效 -> 整批拒绝 rc=2）"); return 2
    allowed = cfg.get("allowed_terms", [])
    allow_hard = cfg.get("allow_hard", [])
    if not isinstance(allowed, list) or any(not isinstance(x, str) for x in allowed):
        print("✗ allowed_terms 须为字符串列表"); return 2
    if not isinstance(allow_hard, list):
        print("✗ allow_hard 须为列表"); return 2
    if "also_changed" in cfg and (not isinstance(cfg["also_changed"], list)
                                   or any(not isinstance(x, str) for x in cfg["also_changed"])):
        print("✗ also_changed 须为字符串列表"); return 2
    allowed = list(allowed)
    # ★ 对照基线抑制：字符串无 reason ⇒ 拒绝，不许裸豁免；被抑制项仍留报告，不删证据。
    _suppressed = []
    for _h in allow_hard:
        if isinstance(_h, dict) and isinstance(_h.get("term"), str) and _h.get("term").strip() \
                and isinstance(_h.get("reason"), str) and _h.get("reason").strip():
            _suppressed.append("%s（reason：%s）" % (_h["term"], _h["reason"].strip()))
        elif isinstance(_h, str) and _h.strip():
            print("✗ allow_hard 里的「%s」缺 reason：必须写成 {\"term\": \"...\", \"reason\": \"用户定本/引文依据\"}" % _h)
            return 2
        else:
            print("✗ allow_hard 条目格式不合法（须含 term 与 reason）")
            return 2
    if _suppressed:
        print("豁免声明（抑制项仍留报告，扫描失败绝不生成或替换新基线）：%s" % "；".join(_suppressed))

    # ★ 词表三态（2026-12-24 重写）：每次 main 重新读词表（不吃 import 时快照）。
    terms_path = os.path.abspath(terms_arg) if terms_arg else None
    a_terms, b_terms, state, _note = tc.load_terms(terms_path)
    forbidden_a, forbidden_b = a_terms, b_terms
    if state == "configured-empty":
        print("结论：**[FAIL]** 词表已配置但 A/B 皆空——配置后失效，拒绝合并（rc=1）。")
        return 1
    if state == "invalid":
        print("结论：**[FAIL]** 词表读不出或格式错——拒绝合并（rc=2）。")
        return 2
    term_unverified = (state == "unconfigured")
    if term_unverified:
        print("[SKIP·未验] 词表为出厂空表（未配置）：术语项未检，按 term-firewall.md 方式二人工三问；其余检查照常。")

    reps = cfg.get("replacements", [])
    if not isinstance(reps, list) or not reps:
        print("✗ patch.json 里没有 replacements（须为非空列表）")
        return 2
    for _r in reps:
        if not isinstance(_r, dict) or not isinstance(_r.get("old"), str) or not isinstance(_r.get("new"), str) or not _r.get("old"):
            print("✗ replacements 每项须为 {\"old\": 非空字符串, \"new\": 字符串}")
            return 2

    print("=" * 62)
    print("改稿隔离门禁  %s" % cfg.get("note", ""))
    print("正文：%s" % body_path)
    print("=" * 62)

    blocked = False
    new_nums, new_names = [], []
    c_blocked, c_msgs, _c_touched = check_contract(cfg, patch_dir, reps)
    for m in c_msgs:
        print("  " + ("X " if c_blocked else "") + m)
    if c_blocked:
        blocked = True
    global FORBIDDEN_A, FORBIDDEN_B
    FORBIDDEN_A, FORBIDDEN_B = forbidden_a, forbidden_b
    for i, r in enumerate(reps, 1):
        old, new = r.get("old", ""), r.get("new", "")
        print("\n[%d] 旧 %d 字 → 新 %d 字" % (i, zh(old), zh(new)))
        n = body.count(old)
        if n != 1:
            print("  X 旧文本命中 %d 次（必须唯一），拒绝" % n)
            blocked = True
            continue
        print("  OK 旧文本唯一命中")

        probs = check_new(new, allowed, [h["term"] if isinstance(h, dict) else h for h in allow_hard])
        if probs:
            blocked = True
            for p in probs:
                print("  X %s" % p)
        else:
            terms_note = "（词表未配置：术语项未验，不算通过）" if term_unverified else ""
            print(f"  OK 无话术/破折号/直引号/禁用词/节拍问题{terms_note}")

        nums, names = new_facts(old, new)
        if nums or names:
            print("  ! 新增待核：数字 %s 专名 %s" % (nums or "无", names or "无"))
            new_nums += nums
            new_names += names

    print("\n" + "=" * 62)
    if blocked:
        print("结论：拒绝合并，正文未改动。改掉标 X 的问题后重跑。")
        return 2
    # ★ 合并前模拟：按顺序替换，每条 old 在「当时的正文」里必须仍唯一命中（防重叠/前条 new 生成后条 old）
    sim = body
    for _i, r in enumerate(reps, 1):
        _n = sim.count(r["old"])
        if _n != 1:
            print("\nX 第 %d 条在顺序合并时命中 %d 次（与前序改动重叠或由其生成），整批拒绝 rc=2" % (_i, _n))
            return 2
        sim = sim.replace(r["old"], r["new"], 1)
    if dry:
        print("结论：检测通过（dry run，未写入）。" + ("（术语项未验）" if term_unverified else ""))
        return 0

    body = sim
    try:
        _write_atomic(body_path, body)
    except OSError as e:
        print("\nX 正文写不进（被占用或无权限），未改动：%s" % e)
        return 2
    print("结论：已合并。正文字数 %d" % zh(body) + ("（术语项未验：须人工三问）" if term_unverified else ""))
    if new_nums or new_names:
        print("提醒：新增数字 %s、专名 %s，请逐条核实出处。" % (new_nums, new_names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
