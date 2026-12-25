#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 话术门禁 / Metadiscourse gate

用途：抓"结构提示语"——那些不是内容、只是在向读者预告"下面我要讲更重要的东西"
     或给内容分类、指挥读者注意的短语。AI 高度依赖这类提示来维持逻辑连贯，
     真人写作不需要向读者报备自己的结构。这是"一眼 AI"最常见的来源。

用法：
    python aiphrasis_check.py 稿子.md
    python aiphrasis_check.py 稿子.md --quiet      # 只报硬禁
    python aiphrasis_check.py 稿子.md --academic   # 学术/公文语域：分类姿态/空转连接/陈词三组软化
退出码：0=无硬禁命中；2=命中硬禁／用法错（未知旗标、多路径、无参、--help 与参数同传）／文件读不出（编码或权限）。"""
import io
import re
import sys

# ── A 档：硬禁（命中即必须改写）──────────────────────────────
HARD = {
    # 预告"更重要的在后面"
    "轻重预告": [
        "更狠的一手", "真正要紧的是", "但真正要紧", "真正的问题是", "更重要的是",
        "还有一类", "还有一层", "更麻烦的是", "更要命的是", "更有意思的是",
        "更受欢迎的说法", "最典型的是", "更能说明", "最该说的是",
    ],
    # 给内容分级、分类的姿态
    "分类姿态": [
        "先说一点", "先把话说准", "这里得", "这里要先说", "需要说明的是",
        "值得注意的是", "必须指出", "有必要指出", "不难发现", "可以看出",
        "可以分为", "大致分", "归为两类",
    ],
    # 直接指挥读者
    "指挥读者": [
        "请留意", "请注意", "不妨设想", "试想", "让我们一起", "你不妨",
    ],
    # 自我评价材料地位
    "评价材料": [
        "值得说清楚", "值得单独", "值得多看一眼", "最硬的一块证据",
        "整件事里最", "这是整件事", "最有说服力的", "足够说明问题",
    ],
    # 空转连接（连接两个观点，但本身不承载信息）
    "空转连接": [
        "顺着这个思路", "沿着这个逻辑", "从这个角度说", "换句话说", "换言之",
        "也就是说", "这意味着", "它意味着", "这就意味着", "由此可见",
    ],
    # 伪坦诚 / 自我辩解
    "伪坦诚": [
        "说句公道话", "公允地说", "客观地说", "坦白说", "实事求是地说",
        "说到底", "归根结底", "追根究底", "本质上", "从本质上", "不得不说",
    ],
    # 陈词滥调
    "陈词": [
        "不可否认", "毋庸置疑", "显而易见", "众所周知", "不言而喻",
        "综上", "总而言之", "总之", "一言以蔽之", "林林总总",
    ],
}

# ── 惯用语豁免─────────────────
# 依据：一次语料回归统计（参数可随项目语料更新）。下列词在该语料里高频出现，且逐条回看上下文，
# 全部在承担信息（概念区分、归因、推结论），不是"预告更重要的在后面"或"空转连接"。
# 处理：命中仍列在【观察项】供人判断，但不计入硬禁、不导致返回失败。
# 判据仍是那句：删掉它，损失的是信息还是只少一个姿态。
EXEMPT = [
    "本质上", "更重要的是", "这意味着", "它意味着", "也就是说",
    "归根结底", "换句话说", "说到底", "换言之",
]
for _grp in HARD.values():
    for _w in list(_grp):
        if _w in EXEMPT:
            _grp.remove(_w)

# ── B 档：配额（可接受，但过量即 AI 腔）─────────────────────
# 依一次语料回归校准（参数可随项目语料更新）：
#   · 移除「而是」：其出现次数与全文字数高度相关，绝对上限必然误伤长文；
#     且它是句内「不是X，而是Y」的后半截，已由 C 档管辖，B 档再数一次等于重复计数。
#   · 各配额取高频但承担信息作用的词的高分位；原值过紧，会把一批正常篇目判成异常。
#   · 其余 12 项保持。**配额按绝对次数，长文可能自然偏高；超标先看上下文再判，不自动改。**
#     B 档不阻塞交付（只有 A 档硬禁才返回 2），它的作用是提示异常，不是判违规。
QUOTA = [
    ("这就是", 6),
    ("这就是为什么", 2),
    ("关键在于", 1),
    ("事实上", 1),
    ("实际上", 1),
    ("其实", 4),
    ("问题在于", 2),
    ("问题不在", 3),
    ("这不是", 5),
    ("本身", 8),
    ("可以说", 1),
    ("至少", 3),
    ("恰恰", 2),
    ("正是", 4),
]

# ── C 档：断句判断节拍（建议 ≤2）────────────────────────────
# 断成两句的才是病，句内对举是正面指纹。
# 语料实据：样本里句内「不是…而是」高频、断成两句是少数；故只禁断句，句内对举是正面指纹。
BEAT_BREAK = [
    r"不是[^。；\n]{2,20}?[。]\s*是",
    r"不叫[^。；\n]{2,20}?[。]\s*叫",
]
BEAT_INLINE = [
    r"不是[^。；\n]{2,25}?而是",
    r"不是[^，。；\n]{2,20}?，\s*是",
]


def zh_len(t):
    return len(re.findall(r"[\u4e00-\u9fff]", t))


def main():
    raw = sys.argv[1:]
    known = {"--quiet", "--academic", "--help", "-h"}
    unknown = [a for a in raw if a.startswith("--") and a not in known]
    if unknown:
        print("未知参数：%s（见 --help）" % unknown[0], file=sys.stderr)
        return 2
    args = [a for a in raw if not a.startswith("--")]
    if len(args) > 1:
        print("只接受一个稿件路径（多余的：%s）" % args[1], file=sys.stderr)
        return 2
    quiet = "--quiet" in sys.argv
    # 学术语域出口（2026-12-20）：学术/公文写作里"值得注意的是／由此可见／总而言之"是正常
    # 连接词，不是 AI 腔。加 --academic 后把三组"无辜但易误伤"的组从硬禁降为观察项；
    # 真正的结构提示语（轻重预告／指挥读者／伪坦诚／评价材料）仍硬禁。
    academic = "--academic" in sys.argv
    if "-h" in sys.argv or "--help" in sys.argv:
        if len(sys.argv) == 2:
            print(__doc__)
            return 0
        print("--help 须单独使用（不能与稿件／其他参数同传）", file=sys.stderr)
        return 2
    if not args:
        print("用法：aiphrasis_check.py 稿子.md [--academic] [--quiet]", file=sys.stderr)
        return 2

    path = args[0]
    try:
        s = io.open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as e:
        print("读取失败（文件不存在／编码或权限）：%s" % e, file=sys.stderr)
        return 2

    def line_of(i):
        return s[:i].count("\n") + 1

    def ctx(i, w=18):
        return s[max(0, i - w):i + w].replace("\n", " ")

    # 学术语域下软化的组：这些词在学术/公文里承担信息（推结论、分类、承接），不是结构提示语。
    ACADEMIC_SOFT = {"分类姿态", "空转连接", "陈词"}
    hard_hits = []
    academic_hits = []
    for group, words in HARD.items():
        for w in words:
            for m in re.finditer(re.escape(w), s):
                hit = (line_of(m.start()), group, w, ctx(m.start()))
                if academic and group in ACADEMIC_SOFT:
                    academic_hits.append(hit)
                else:
                    hard_hits.append(hit)

    quota_hits = []
    for w, limit in QUOTA:
        n = s.count(w)
        if n > limit:
            first = s.find(w)
            quota_hits.append((line_of(first), w, n, limit, ctx(first)))

    beats = []
    for pat in BEAT_BREAK:
        beats += [m.group(0) for m in re.finditer(pat, s)]

    inline = []
    for pat in BEAT_INLINE:
        inline += [m.group(0) for m in re.finditer(pat, s)]

    watch = [(w, s.count(w)) for w in EXEMPT if w in s]

    print("=" * 60)
    print("AI 话术门禁：%s" % path)
    print("中文字符 %d ／ 总字符 %d" % (zh_len(s), len(s)))
    print("=" * 60)

    print("\n【A 档 · 硬禁（结构提示语/元话语）】")
    if not hard_hits:
        print("  OK 零命中")
    else:
        for ln, group, w, c in sorted(hard_hits):
            print("  X  L%-4d [%s|%s] …%s…" % (ln, group, w, c))

    if not quiet:
        if academic_hits:
            print("\n【学术语域软化 · 不判违规（--academic）】")
            for ln, group, w, c in sorted(academic_hits):
                print("  o  L%-4d [%s|%s] …%s…" % (ln, group, w, c))
            print("  这些词在学术/公文里承担信息，不按 AI 腔拦；删掉要损失信息就留。")
        print("\n【观察项 · 惯用语（不判违规，供人看）】")
        if watch:
            print("  " + "、".join("%s×%d" % (w, n) for w, n in watch))
            print("  判据：删掉它，损失的是信息还是只少一个姿态。承担信息的留。")
        else:
            print("  OK 未出现")

        print("\n【B 档 · 配额超标】")
        if not quota_hits:
            print("  OK 全部在配额内")
        else:
            for ln, w, n, limit, c in sorted(quota_hits):
                print("  !  L%-4d [%s] %d 次 / 上限 %d ｜ …%s…" % (ln, w, n, limit, c))

        print("\n【C 档 · 断句判断节拍】")
        mark = "OK" if len(beats) <= 2 else "!"
        print("  %s 「不是X。是Y。」共 %d 处（建议 ≤2）" % (mark, len(beats)))
        for b in beats[:6]:
            print("     · %s" % b.replace("\n", " "))
        print("  句内「不是X，而是Y」%d 处（正面指纹，不计）" % len(inline))

    print("\n" + "=" * 60)
    if academic:
        print("语域：--academic（分类姿态/空转连接/陈词三组软化，仅观察不拦）")
    if hard_hits:
        print("结论：硬禁 %d 处，必须改写后再提交。" % len(hard_hits))
        print("改法：①删提示直接进事件 ②用具体描述替代分类姿态")
        print("      ③预告改断言 ④删评价句、只留材料")
        return 2
    print("结论：无硬禁命中。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
