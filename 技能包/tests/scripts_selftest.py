#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""脚本层造红/验绿夹具（2026-12-24 · C2/C3/C4 落地后配；同轮 R1 复验后扩充）。

在临时副本里跑，不污染真实证据链；只作自检夹具，不是门禁。
**改 scripts/ 或词表后必须运行本夹具并 rc=0 才算改完。**
覆盖：
  A. term_check 三态 + --terms + 类型校验 + 缺值报错
  B. patch_gate contract（触及缺同批拒 / 全同批过 / 未触及过 / 契约缺失拒 / 缺引用拒 / 重叠触及拒 / 格式容忍）+ 词表三态 + --terms + allowed_terms 不豁免 A 档 + 换行保留
  C. run_stamped 文件锁（两进程各 25 次写入不丢条）+ --verify 逐 checker 摘要
  D. aiphrasis_check 造红/验绿/--academic；patch_gate 检测项 2–6 造红；--verify TAMPER / STALE
  E. 参数边界：多位置参数／未知旗标／缺值／空 stdin／等号式／契约空串与无列表符／合并重叠／--help 同传／postflight 缺面

用法：python tests/scripts_selftest.py     （在 skill 根目录执行）
退出码：0 全过；1 有不过项。
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")


def run(args, env=None):
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def make_copy(td):
    sc = os.path.join(td, "scripts")
    shutil.copytree(SCRIPTS, sc)
    return sc


def main():
    fails = []
    td = tempfile.mkdtemp(prefix="cp_selftest_")
    try:
        sc = make_copy(td)
        tc = os.path.join(sc, "term_check.py")
        pg = os.path.join(sc, "patch_gate.py")
        ai = os.path.join(sc, "aiphrasis_check.py")

        def ck(label, rc, exp, out=""):
            ok = rc == exp
            print(("PASS " if ok else "FAIL ") + label + " rc=%s(expect %s)" % (rc, exp))
            if not ok:
                fails.append(label + "：" + out[-200:])

        # ---------- A. term_check 三态 ----------
        draft = os.path.join(td, "draft.md")
        io.open(draft, "w", encoding="utf-8").write("普通文字。\n")
        draft_hit = os.path.join(td, "draft_hit.md")
        io.open(draft_hit, "w", encoding="utf-8").write("这里提到钩子与颗粒。\n")
        t_def = os.path.join(td, "t_def.json")
        io.open(t_def, "w", encoding="utf-8").write(
            '{"_note":"默认是空表：使用者按自己的项目/品牌自造词填写。","A":[],"B":[]}')
        t_emp = os.path.join(td, "t_emp.json")
        io.open(t_emp, "w", encoding="utf-8").write('{"_note":"某项目词表 2026-12-24 配置","A":[],"B":[]}')
        t_emp2 = os.path.join(td, "t_emp2.json")
        io.open(t_emp2, "w", encoding="utf-8").write(
            '{"_note":"默认是空表：使用者按自己的项目/品牌自造词填写。","configured":true,"A":[],"B":[]}')
        t_bad = os.path.join(td, "t_bad.json")
        io.open(t_bad, "w", encoding="utf-8").write("{not json")
        t_type = os.path.join(td, "t_type.json")
        io.open(t_type, "w", encoding="utf-8").write('{"_note":"x","A":"钩子","B":[]}')
        t_ok = os.path.join(td, "t_ok.json")
        io.open(t_ok, "w", encoding="utf-8").write('{"_note":"x","A":["钩子"],"B":["颗粒"]}')

        cases = [
            ("A1 未配置->3", [tc, draft, "--terms", t_def], 3),
            ("A2 配置后空->1", [tc, draft, "--terms", t_emp], 1),
            ("A2b configured=true 空表->1", [tc, draft, "--terms", t_emp2], 1),
            ("A3 读不出->2", [tc, draft, "--terms", t_bad], 2),
            ("A3b A 非列表->2", [tc, draft, "--terms", t_type], 2),
            ("A4 命中A+B->1", [tc, draft_hit, "--terms", t_ok], 1),
            ("A5 非空无命中->0", [tc, draft, "--terms", t_ok], 0),
            ("A6 --terms 后接位置参数仍认稿", [tc, "--terms", t_ok, draft], 0),
            ("A7 --terms 缺值->2", [tc, draft, "--terms"], 2),
            ("A8 --allow 不放行 A 档", [tc, draft_hit, "--terms", t_ok, "--allow", "钩子"], 1),
            ("A9 正文不存在->2", [tc, os.path.join(td, "nope.md"), "--terms", t_ok], 2),
        ]
        for label, args, exp in cases:
            rc, out = run(args)
            ck(label, rc, exp, out)

        # ---------- B. patch_gate contract ----------
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write(
            '{"_note":"测试词表","configured":true,"A":["禁词甲"],"B":["条件乙"]}')
        w = os.path.join(td, "work")
        os.makedirs(w)
        body = os.path.join(w, "body.md")
        io.open(body, "w", encoding="utf-8", newline="").write(
            "开头一段。\n这是一句必须逐字出现的契约句。\n结尾一段，另有旧文本在此。\n")
        io.open(os.path.join(w, "other.md"), "w", encoding="utf-8").write("这是一句必须逐字出现的契约句。\n")
        io.open(os.path.join(w, "契约.md"), "w", encoding="utf-8").write(
            "# 契约\n- 原文：这是一句必须逐字出现的契约句。\n  - 引用：other.md\n")

        def mk(name, obj):
            p = os.path.join(w, name)
            io.open(p, "w", encoding="utf-8").write(json.dumps(obj, ensure_ascii=False))
            return p

        p1 = mk("p1.json", {"contract": "契约.md", "replacements": [
            {"old": "这是一句必须逐字出现的契约句。", "new": "这是改过的契约句。"}]})
        p2 = mk("p2.json", {"contract": "契约.md", "also_changed": ["other.md"], "replacements": [
            {"old": "这是一句必须逐字出现的契约句。", "new": "这是改过的契约句。"}]})
        p3 = mk("p3.json", {"contract": "契约.md", "replacements": [
            {"old": "另有旧文本在此。", "new": "另有新文本在此。"}]})
        p4 = mk("p4.json", {"contract": "不存在.md", "replacements": [
            {"old": "另有旧文本在此。", "new": "另有新文本在此。"}]})

        bcases = [
            ("B1 契约触及缺同批->2", p1, 2),
            ("B2 契约触及全同批->0（契约文件自动同批）", p2, 0),
            ("B3 契约未触及->0", p3, 0),
            ("B4 契约文件缺失->2", p4, 2),
        ]
        for label, pj, exp in bcases:
            rc, out = run([pg, pj, "--body", body, "--dry"])
            ck(label, rc, exp, out)

        # B4b 契约条目缺引用 -> 2
        io.open(os.path.join(w, "契约-noref.md"), "w", encoding="utf-8").write(
            "# 契约\n- 原文：这是一句必须逐字出现的契约句。\n")
        pn = mk("pn.json", {"contract": "契约-noref.md", "replacements": [
            {"old": "另有旧文本在此。", "new": "另有新文本在此。"}]})
        rc, out = run([pg, pn, "--body", body, "--dry"])
        ck("B4b 契约条目缺引用->2", rc, 2, out)

        # B4c 格式容忍：加粗原文 + 半角冒号
        io.open(os.path.join(w, "契约-alt.md"), "w", encoding="utf-8").write(
            "# 契约\n- **原文**: 这是一句必须逐字出现的契约句。\n  - **引用**: other.md\n")
        pa = mk("pa.json", {"contract": "契约-alt.md", "replacements": [
            {"old": "这是一句必须逐字出现的契约句。", "new": "这是改过的契约句。"}]})
        rc, out = run([pg, pa, "--body", body, "--dry"])
        ck("B4c 契约格式容忍（加粗/半角冒号）缺同批->2", rc, 2, out)

        # B4d 部分重叠触及 -> 2
        pd = mk("pd.json", {"contract": "契约.md", "replacements": [
            {"old": "契约句。\n结尾一段，另有旧文本在此。", "new": "条款。\n结尾一段，另有旧文本在此。"}]})
        rc, out = run([pg, pd, "--body", body, "--dry"])
        ck("B4d 部分重叠触及契约句->2", rc, 2, out)

        # B5–B7 词表三态（patch_gate 未配置=SKIP·未验不阻塞）
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write(
            '{"_note":"默认是空表：使用者按自己的项目/品牌自造词填写。","A":[],"B":[]}')
        rc, out = run([pg, p3, "--body", body, "--dry"])
        ck("B5 词表未配置->0 且含 SKIP·未验", rc, 0, out)
        if "SKIP·未验" not in out:
            fails.append("B5 未打印 SKIP·未验")
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write(
            '{"_note":"某项目 2026-12-24 配置","A":[],"B":[]}')
        rc, out = run([pg, p3, "--body", body, "--dry"])
        ck("B6 词表配置后空->1", rc, 1, out)
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write("{bad json")
        rc, out = run([pg, p3, "--body", body, "--dry"])
        ck("B7 词表读不出->2", rc, 2, out)

        # B8 --terms 生效（空包内表 + 外挂词表命中 A 档 -> 2）
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write(
            '{"_note":"默认是空表：使用者按自己的项目/品牌自造词填写。","A":[],"B":[]}')
        t_a = os.path.join(td, "t_a.json")
        io.open(t_a, "w", encoding="utf-8").write('{"_note":"x","A":["禁词甲"],"B":["条件乙"]}')
        pbad = mk("pbad.json", {"replacements": [{"old": "另有旧文本在此。", "new": "另有禁词甲在此。"}]})
        rc, out = run([pg, pbad, "--body", body, "--dry", "--terms", t_a])
        ck("B8 patch_gate --terms 外挂词表命中A->2", rc, 2, out)
        # B9 allowed_terms 不豁免 A 档
        pbad2 = mk("pbad2.json", {"allowed_terms": ["禁词甲"], "replacements": [
            {"old": "另有旧文本在此。", "new": "另有禁词甲在此。"}]})
        rc, out = run([pg, pbad2, "--body", body, "--dry", "--terms", t_a])
        ck("B9 allowed_terms 不豁免 A 档->2", rc, 2, out)

        # B10 换行保留（LF 稿合并后仍无 CRLF）
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write(
            '{"_note":"x","configured":true,"A":["禁词甲"],"B":[]}')
        b10 = os.path.join(w, "lf.md")
        io.open(b10, "w", encoding="utf-8", newline="").write("一行旧文本。\n二行。\n")
        p10 = mk("p10.json", {"replacements": [{"old": "一行旧文本。", "new": "一行新文本。"}]})
        rc, out = run([pg, p10, "--body", b10])
        raw = io.open(b10, "rb").read()
        ck("B10 合并成功->0", rc, 0, out)
        if b"\r\n" in raw:
            fails.append("B10 合并后出现 CRLF（换行未保留）")

        # ---------- C. run_stamped 锁 + verify 摘要 ----------
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write('{"_note":"x","A":["钩子"],"B":[]}')
        home = os.path.join(td, "home")
        os.makedirs(home)
        env = dict(os.environ)
        env["USERPROFILE"] = home
        env["HOME"] = home
        code = (
            "import sys\nsys.path.insert(0, %r)\nimport run_stamped as R\n"
            "for i in range(25):\n    R.write_stamp('term_check', %r, [], 0, 'x')\n" % (sc, draft)
        )
        wp = []
        for i in range(2):
            p = os.path.join(td, "w%d.py" % i)
            io.open(p, "w", encoding="utf-8").write(code)
            wp.append(subprocess.Popen([sys.executable, p], env=env))
        for p in wp:
            p.wait()
        ev = os.path.join(home, ".content-processer", "evidence", "scan.jsonl")
        n = sum(1 for _ in io.open(ev, encoding="utf-8")) if os.path.isfile(ev) else 0
        ck("C1 两进程各 25 次写入不丢条 n=%d" % n, 0 if n == 50 else 1, 0)
        rs = os.path.join(sc, "run_stamped.py")
        run([rs, "patch_gate", p3, "--", "--body", body, "--dry"], env=env)
        run([rs, "aiphrasis_check", draft], env=env)
        rc, out = run([rs, "--verify"], env=env)
        ok = (rc == 0 and "各 checker 最近一次" in out and "target=" in out)
        ck("C2 --verify 逐 checker 摘要", 0 if ok else 1, 0, out)

        # ---------- D. aiphrasis / patch_gate 检测项 / verify 篡改与过期 ----------
        bad_ai = os.path.join(td, "bad_ai.md")
        io.open(bad_ai, "w", encoding="utf-8").write("下面我要讲一个更重要的原因。真正要紧的是逻辑。\n")
        rc, out = run([ai, bad_ai])
        ck("D1 aiphrasis 硬禁->2", rc, 2, out)
        good_ai = os.path.join(td, "good_ai.md")
        io.open(good_ai, "w", encoding="utf-8").write("网点差错率由12%降至6%。\n")
        rc, out = run([ai, good_ai])
        ck("D2 aiphrasis 好样本->0", rc, 0, out)
        aca = os.path.join(td, "aca.md")
        io.open(aca, "w", encoding="utf-8").write("值得注意的是，该指标下降。\n")
        rc, out = run([ai, aca, "--academic"])
        ck("D3 aiphrasis --academic 软化->0", rc, 0, out)

        # patch_gate 检测项 2–6 造红
        w2 = os.path.join(td, "work2")
        os.makedirs(w2)
        b2 = os.path.join(w2, "b.md")
        io.open(b2, "w", encoding="utf-8").write("旧句子甲乙丙丁。\n")
        for i, (newtxt, label) in enumerate([
            ("真正要紧的是逻辑。", "D4 硬禁话术->2"),
            ("这里用了——破折号。", "D5 破折号->2"),
            ('这里用了"直引号"。', "D6 ASCII直引号->2"),
            ("这里用了禁词甲。", "D7 A档禁用词->2"),
            ("这不是甲方。是乙方。", "D8 断句节拍->2"),
        ]):
            pj = os.path.join(w2, "x%d.json" % i)
            io.open(pj, "w", encoding="utf-8").write(json.dumps(
                {"replacements": [{"old": "旧句子甲乙丙丁。", "new": newtxt}]}, ensure_ascii=False))
            rc, out = run([pg, pj, "--body", b2, "--dry", "--terms", t_a])
            ck(label, rc, 2, out)
        # old 不唯一
        b3 = os.path.join(w2, "dup.md")
        io.open(b3, "w", encoding="utf-8").write("重复句。\n重复句。\n")
        pj = os.path.join(w2, "dup.json")
        io.open(pj, "w", encoding="utf-8").write(json.dumps(
            {"replacements": [{"old": "重复句。", "new": "新句。"}]}, ensure_ascii=False))
        rc, out = run([pg, pj, "--body", b3, "--dry"])
        ck("D9 old 不唯一->2", rc, 2, out)

        # verify TAMPER：改链内一条记录 -> rc=1 且报 CHAIN-TAMPER
        with io.open(ev, encoding="utf-8") as f:
            orig_lines = f.read().splitlines()
        lines = list(orig_lines)
        rec0 = json.loads(lines[0])
        rec0["rc"] = 9
        lines[0] = json.dumps(rec0, ensure_ascii=False)
        io.open(ev, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        rc, out = run([rs, "--verify"], env=env)
        ok = (rc == 1 and "CHAIN-TAMPER" in out)
        ck("D10 verify 篡改记录->CHAIN-TAMPER", 0 if ok else 1, 0, out)
        # 恢复原链，再验 STALE
        io.open(ev, "w", encoding="utf-8").write("\n".join(orig_lines) + "\n")
        # verify STALE：改脚本 -> CHAIN-STALE
        with io.open(os.path.join(sc, "term_check.py"), "a", encoding="utf-8") as f:
            f.write("\n# touched\n")
        rc, out = run([rs, "--verify"], env=env)
        ok = (rc == 1 and "CHAIN-STALE" in out)
        ck("D11 verify 改脚本未重跑->CHAIN-STALE", 0 if ok else 1, 0, out)
        # D12 postflight 不刷新脚本新鲜度：改脚本后跑 --postflight，verify 仍须 STALE
        run([rs, "--postflight", draft], env=env)
        rc, out = run([rs, "--verify"], env=env)
        ok = (rc == 1 and "CHAIN-STALE" in out)
        ck("D12 postflight 不救 STALE", 0 if ok else 1, 0, out)

        # ---------- E. 参数边界（R3 补） ----------
        io.open(os.path.join(sc, "terms.json"), "w", encoding="utf-8").write(
            '{"_note":"x","configured":true,"A":["禁词甲"],"B":[]}')
        rc, out = run([tc, draft, draft_hit, "--terms", t_ok])
        ck("E1 term_check 多位置参数->2", rc, 2, out)
        rc, out = run([ai, good_ai, bad_ai])
        ck("E2 aiphrasis 多位置参数->2", rc, 2, out)
        rc, out = run([ai, good_ai, "--bogus"])
        ck("E3 aiphrasis 未知旗标->2", rc, 2, out)
        rc, out = run([ai])
        ck("E4 aiphrasis 无参数->2", rc, 2, out)
        rc, out = run([tc, draft, "--allow"])
        ck("E5 term_check --allow 缺值->2", rc, 2, out)
        # patch_gate 等号式 + 未知旗标 + 多余位置参数
        pb = os.path.join(w2, "b2.md")
        io.open(pb, "w", encoding="utf-8").write("旧句子甲乙丙丁。\n")
        pe = os.path.join(w2, "pe.json")
        io.open(pe, "w", encoding="utf-8").write(json.dumps(
            {"replacements": [{"old": "旧句子甲乙丙丁。", "new": "新句子甲乙丙丁。"}]}, ensure_ascii=False))
        rc, out = run([pg, pe, "--body=" + pb, "--dry", "--terms=" + t_a])
        ck("E6 patch_gate 等号式参数->0", rc, 0, out)
        rc, out = run([pg, pe, "--body", pb, "--dry-run"])
        ck("E7 patch_gate 未知旗标->2", rc, 2, out)
        rc, out = run([pg, pe, "extra.json", "--body", pb, "--dry"])
        ck("E8 patch_gate 多余位置参数->2", rc, 2, out)
        # 契约：无列表符的 引用： 行不算引用 -> 条目缺引用 rc=2
        io.open(os.path.join(w, "契约-bare.md"), "w", encoding="utf-8").write(
            "# 契约\n- 原文：这是一句必须逐字出现的契约句。\n  引用：other.md\n")
        pbare = mk("pbare.json", {"contract": "契约-bare.md", "replacements": [
            {"old": "另有旧文本在此。", "new": "另有新文本在此。"}]})
        rc, out = run([pg, pbare, "--body", body, "--dry", "--terms", t_a])
        ck("E9 契约 引用 无列表符->2", rc, 2, out)
        # run_stamped --postflight 未知旗标 -> 2
        rc, out = run([rs, "--postflight", "--dry", draft], env=env)
        ck("E10 postflight 未知旗标->2", rc, 2, out)
        # E11 contract 空串 -> 2
        pcs = mk("pcs.json", {"contract": "", "replacements": [
            {"old": "另有旧文本在此。", "new": "另有新文本在此。"}]})
        rc, out = run([pg, pcs, "--body", body, "--dry", "--terms", t_a])
        ck("E11 contract 空串->2", rc, 2, out)
        # E12 顺序合并重叠（后条 old 由前条 new 生成）-> 2 且正文不动
        pov = os.path.join(w2, "ov.md")
        io.open(pov, "w", encoding="utf-8").write("X Y\n")
        pj = os.path.join(w2, "ov.json")
        io.open(pj, "w", encoding="utf-8").write(json.dumps({"replacements": [
            {"old": "X", "new": "Y"}, {"old": "Y", "new": "Z"}]}, ensure_ascii=False))
        rc, out = run([pg, pj, "--body", pov, "--terms", t_a])
        same = io.open(pov, encoding="utf-8").read() == "X Y\n"
        ck("E12 顺序合并重叠->2 且正文未动", 0 if (rc == 2 and same) else 1, 0, out)
        # E13 --help 与稿件同传 -> 2
        rc, out = run([tc, draft, "--help"])
        ck("E13 term_check --help 与稿件同传->2", rc, 2, out)
        rc, out = run([pg, pe, "--body", pb, "--help"])
        ck("E13b patch_gate --help 与参数同传->2", rc, 2, out)
        # E14 postflight 缺一面 -> rc=1 且记录带 missing
        rc, out = run([rs, "--postflight", draft, os.path.join(td, "nope_surface.md")], env=env)
        ok = (rc == 1 and "读不到 1" in out)
        ck("E14 postflight 缺面->1", 0 if ok else 1, 0, out)
        # E15 --dry 也须跑顺序合并模拟（重叠 -> 2）
        rc, out = run([pg, pj, "--body", pov, "--dry", "--terms", t_a])
        ck("E15 --dry 重叠合并->2", rc, 2, out)
        # E16 contract:null -> 2
        pcn = mk("pcn.json", {"contract": None, "replacements": [
            {"old": "另有旧文本在此。", "new": "另有新文本在此。"}]})
        rc, out = run([pg, pcn, "--body", body, "--dry", "--terms", t_a])
        ck("E16 contract null->2", rc, 2, out)
    finally:
        shutil.rmtree(td, ignore_errors=True)

    print("\n结论：%s（共 %d 项不过）" % ("全过" if not fails else "有不过项", len(fails)))
    for f in fails:
        print(" - " + f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
