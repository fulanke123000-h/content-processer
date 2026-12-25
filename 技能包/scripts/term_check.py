#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""术语防火墙扫描器 / Term firewall checker

用途：扫描成文稿，找出不该出现在正文里的自造术语。
用法：
    python term_check.py 稿子.md
    cat 稿子.md | python term_check.py
    python term_check.py 稿子.md --terms 项目词表.json # 用项目目录里的词表（不改发行包）
    python term_check.py 稿子.md --allow 词1,词2      # 本次已授权（仅对 B 档生效），不再计入命中
    python term_check.py 稿子.md --include-paths       # 连文件名一起扫（文件名命中单列，不偏移正文行号）
    python term_check.py 稿子.md --no-print-matches    # 只报命中数量，不回显命中词与原文片段
                                                       # （扫描器自己打印禁词＝新的回声面，见 checker 判据18）

三态判读（2026-12-24 定）：
  未配置（出厂默认空表；configured 缺省且 _note 仍是默认说明） -> rc=3 未验（SKIP，须人工三问，不算通过）
  已配置但 A/B 皆空、或词表读不出／格式错                    -> rc=1／2 FAIL（配置后失效才阻塞交付）
  词表非空且无命中                                          -> rc=0 通过
  命中 A 或未授权 B                                         -> rc=1 必须改

退出码：0 = 词表非空且无命中；1 = 命中，或已配置词表却为空；
        2 = 用法错（未知参数／多路径／参数缺值／空 stdin／--help 与其他参数同传）／文件不存在／词表读不出／正文读不出；
        3 = 词表未配置（`configured` 为 false，或缺省且 `_note` 为默认说明，且 A/B 皆空；SKIP，须人工判，不得当通过）
"""
import sys
import os

DEFAULT_NOTE_MARK = "默认是空表"


def _default_terms_path():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "terms.json")


def load_terms(path=None):
    """返回 (A, B, state, note)。

    state: "unconfigured"（出厂空表）／"configured-empty"（配置后却空，FAIL）／
           "invalid"（读不出、格式错或类型不对，FAIL）／"ok"。
    """
    path = path or _default_terms_path()
    if not os.path.isfile(path):
        print(f"[错误] 词表文件不存在：{path}", file=sys.stderr)
        return [], [], "invalid", ""
    try:
        import json as _json
        with open(path, encoding="utf-8") as f:
            d = _json.load(f)
    except Exception as e:
        print(f"[警告] 词表读取失败：{e}", file=sys.stderr)
        return [], [], "invalid", ""
    if not isinstance(d, dict):
        print("[警告] 词表格式错：顶层须为对象 {\"A\":[...],\"B\":[...]}", file=sys.stderr)
        return [], [], "invalid", ""
    a_raw = d.get("A", [])
    b_raw = d.get("B", [])
    for name, arr in (("A", a_raw), ("B", b_raw)):
        if not isinstance(arr, list) or any((not isinstance(x, str)) or (not x.strip()) for x in arr):
            print(f"[警告] 词表格式错：{name} 须为非空字符串列表", file=sys.stderr)
            return [], [], "invalid", ""
    a = [x for x in a_raw]
    b = [x for x in b_raw]
    note = str(d.get("_note", ""))
    cfg = d.get("configured", None)
    if not a and not b:
        if cfg is False:
            return [], [], "unconfigured", note
        if cfg is True:
            return [], [], "configured-empty", note
        if DEFAULT_NOTE_MARK in note:
            return [], [], "unconfigured", note
        return [], [], "configured-empty", note
    return a, b, "ok", note


A_TERMS, B_TERMS, TERMS_STATE, TERMS_NOTE = load_terms()
TERMS_PATH = _default_terms_path()


def _parse_argv(argv):
    """抽出 --terms/--allow 的值，剩下第一个位置参数当稿件路径。

    返回 (path, terms, allow, flags, err)；err 非空表示用法错（如 --terms 缺值）。
    """
    terms = None
    allow = set()
    flags = set()
    pos = []
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--terms":
            if i + 1 >= len(argv) or argv[i + 1].startswith("--") or not argv[i + 1].strip():
                return None, None, allow, flags, "--terms 缺少词表路径"
            terms = argv[i + 1]
            i += 2
            continue
        if a.startswith("--terms="):
            terms = a.split("=", 1)[1]
            if not terms.strip():
                return None, None, allow, flags, "--terms= 后面缺少词表路径"
        elif a == "--allow":
            if i + 1 >= len(argv) or argv[i + 1].startswith("--") or not argv[i + 1].strip():
                return None, None, allow, flags, "--allow 缺少授权词"
            allow = {x.strip() for x in argv[i + 1].split(",") if x.strip()}
            i += 2
            continue
        elif a.startswith("--allow="):
            val = a.split("=", 1)[1]
            if not val.strip():
                return None, None, allow, flags, "--allow= 后面缺少授权词"
            allow = {x.strip() for x in val.split(",") if x.strip()}
        elif a in ("--include-paths", "--no-print-matches"):
            flags.add(a)
        elif a.startswith("--"):
            return None, None, allow, flags, "未知参数：%s（见 --help）" % a
        else:
            if pos:
                return None, None, allow, flags, "只接受一个稿件路径（多余的：%s）" % a
            pos.append(a)
        i += 1
    return (pos[0] if pos else None), terms, allow, flags, None


def scan(text, allow, a_terms=None, b_terms=None):
    """扫正文。allow 只对 B 档生效（A 档任何授权都不放行）。"""
    a_terms = A_TERMS if a_terms is None else a_terms
    b_terms = B_TERMS if b_terms is None else b_terms
    hits_a, hits_b = [], []
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        for t in a_terms:
            if t in line:
                hits_a.append((i, t, line.strip()[:80]))
        for t in b_terms:
            if t not in allow and t in line:
                # 通用：先把更长的 B 档词从本行抹掉，避免长词掩盖短词（如"XX化"被"生命XX化"掩盖）
                probe = line
                for other in sorted(b_terms, key=len, reverse=True):
                    if len(other) > len(t):
                        probe = probe.replace(other, "")
                if t not in probe:
                    continue
                hits_b.append((i, t, line.strip()[:80]))
    return hits_a, hits_b


def _scan_path(path, allow, a_terms, b_terms):
    """只扫文件名（basename），命中单列——不扫父目录，避免同一稿因路径写法不同而结果漂移。"""
    seg = os.path.basename(path)
    hits = []
    for t in a_terms:
        if t in seg:
            hits.append((seg, t))
    for t in b_terms:
        if t not in allow and t in seg:
            hits.append((seg, t))
    return hits


def main():
    if "-h" in sys.argv or "--help" in sys.argv:
        if len(sys.argv) == 2:
            print(__doc__)
            return 0
        print("[错误] --help 须单独使用（不能与稿件／其他参数同传）")
        return 2
    path, terms_arg, allow, flags, err = _parse_argv(sys.argv)
    if err:
        print(f"[错误] {err}")
        return 2
    include_paths = "--include-paths" in flags
    no_print = "--no-print-matches" in flags

    if terms_arg:
        terms_path = os.path.abspath(terms_arg)
        a_terms, b_terms, state, _note = load_terms(terms_path)
    else:
        terms_path = TERMS_PATH
        a_terms, b_terms, state = A_TERMS, B_TERMS, TERMS_STATE

    if path:
        if not os.path.isfile(path):
            print(f"[错误] 文件不存在：{path}")
            return 2
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except (UnicodeDecodeError, OSError) as e:
            print(f"[错误] 正文读不出（编码或权限）：{path} — {e}")
            return 2
    else:
        path = "<stdin>"
        try:
            text = sys.stdin.read()
        except UnicodeDecodeError as e:
            print(f"[错误] 标准输入读不出（编码）：{e}")
            return 2
        if not text.strip():
            print("[错误] 未给稿件路径，标准输入也为空（用法：term_check.py 稿子.md）")
            return 2

    hits_a, hits_b = scan(text, allow, a_terms, b_terms)
    path_hits = _scan_path(path, allow, a_terms, b_terms) if include_paths else []

    print(f"扫描对象：{path}")
    print(f"词表：{terms_path}")
    print(f"正文长度：{len(text)} 字")
    if include_paths:
        print("扫描面：正文＋文件名（--include-paths；文件名命中单列）")
    if allow:
        print(f"本次已授权术语（仅对 B 档生效，不再计入命中）：{', '.join(sorted(allow))}")

    if hits_a:
        print(f"\n[A 档 · 绝对禁用] 命中 {len(hits_a)} 处 —— 必须修改：" if not no_print
              else f"\n[A 档 · 绝对禁用] 命中 {len(hits_a)} 处 —— 必须修改（--no-print-matches：不回显命中值）")
        if not no_print:
            for ln, term, snippet in hits_a:
                print(f"  L{ln}  「{term}」  {snippet}")
    if hits_b:
        print(f"\n[B 档 · 需授权] 命中 {len(hits_b)} 处 —— 未授权即须改写：" if not no_print
              else f"\n[B 档 · 需授权] 命中 {len(hits_b)} 处 —— 未授权即须改写（--no-print-matches：不回显命中值）")
        if not no_print:
            for ln, term, snippet in hits_b:
                print(f"  L{ln}  「{term}」  {snippet}")
    if path_hits:
        print(f"\n[文件名命中] {len(path_hits)} 处：")
        if not no_print:
            for seg, term in path_hits:
                print(f"  文件名「{seg}」→「{term}」")

    if state == "unconfigured":
        print("\nSKIP（未验）：词表为出厂空表（未配置），本项无法机器扫描。")
        print("    这不是'通过'——须人工按 term-firewall.md 的方式二（口令三问）判定，")
        print("    并在回复／交付说明里写明「术语项为人工判、非脚本判」（不写进成文、标题、文件名）。项目词表可用 --terms 传入。")
        return 3
    if state == "configured-empty":
        print("\nFAIL：词表已配置（非默认说明）但 A/B 皆空——配置后失效，须修词表后再跑（rc=1）。")
        return 1
    if state == "invalid":
        print("\nFAIL：词表读不出或格式错（rc=2）——须修好词表后再跑。")
        return 2
    if not hits_a and not hits_b and not path_hits:
        print("\n通过：词表非空，且未发现术语泄露。")
        return 0
    print("\n处理建议：按 references/term-firewall.md §三 替换表改成人话；")
    print("确属本次授权（用户明确要求使用原概念），用 --allow=词1,词2 复扫。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
