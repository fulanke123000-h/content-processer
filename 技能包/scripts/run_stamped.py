#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""带证据链的写作门禁执行器（2026-12-20 · 三件"真用上"机制）。

为什么需要它：term_check / aiphrasis_check / patch_gate 三个脚本只输出 stdout，
跑没跑过完全无法区分——agent 写一句"GREEN rc=0"就是自陈（checker 判据1 假绿门禁）。
本脚本包装三者，每次运行把证据 append 到**包外 append-only 链式哈希**的 jsonl，
并提供 --verify 让第三方核链——chain 尾值由哈希算出，编不出来。

形态照搬 checker 的 falsify_verify.py:write_stamp（已证伪过的机制），不是新发明。

用法：
  python run_stamped.py <checker> <稿件.md> [-- --checker 的额外参数]
      checker ∈ term_check | aiphrasis_check | patch_gate
      例：python run_stamped.py aiphrasis_check 稿.md
          python run_stamped.py aiphrasis_check 稿.md -- --academic
          python run_stamped.py patch_gate patch.json -- --body 稿.md --dry
  python run_stamped.py --verify            # 验链完整性＋脚本指纹，打印最后一条 chain
  python run_stamped.py --tail N            # 打印最后 N 条（默认 3）
  python run_stamped.py --postflight <面1> <面2> ...  # 读回交付面实际哈希落链（冻结-读回-重查证据侧）

退出码：透传被包装脚本的 rc；--verify 0=链完好/1=链断、指纹不符或链截断/2=用法错；
        4=等写链锁超时或写链时读链发现截断（被包装脚本已跑完但证据未落链）；
        --postflight 0=全部读到/1=有交付面读不到（记录里带 rc 与 missing）/2=用法错或未知旗标。
证据位置：~/.content-processer/evidence/scan.jsonl（包外；不写进别的包名下）
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EVIDENCE_DIR = os.path.join(os.path.expanduser("~"), ".content-processer", "evidence")
EVIDENCE_FILE = os.path.join(EVIDENCE_DIR, "scan.jsonl")
CHECKERS = ("term_check", "aiphrasis_check", "patch_gate")


class LockTimeout(Exception):
    pass


@contextlib.contextmanager
def _chain_lock():
    """写链互斥锁：独立锁文件（不锁 scan.jsonl 本身），Windows msvcrt／POSIX fcntl。

    2026-12-24 加：此前 读链→算 chain→append 全程无锁，并发写会丢条/断链。
    """
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    lock_path = os.path.join(EVIDENCE_DIR, "scan.lock")
    fh = open(lock_path, "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0, os.SEEK_END)
            if fh.tell() == 0:
                fh.write(b"0")
                fh.flush()
            deadline = time.time() + 120
            while True:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.time() > deadline:
                        raise LockTimeout("等写链锁超过 120 秒")
                    time.sleep(0.01)
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    finally:
        fh.close()


def _chain_of(rec, prev):
    """与 checker falsify_verify.py 同构：payload + '|' + prev 的 sha256。"""
    payload = json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256((payload + "|" + prev).encode("utf-8")).hexdigest()


def _file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _script_fingerprint():
    """三个被包装脚本＋验证器自身＋词表的指纹快照——改了没重跑 ⇒ --verify 报 STALE。"""
    h = hashlib.sha256()
    for name in CHECKERS + ("run_stamped",):
        p = os.path.join(HERE, name + ".py")
        h.update((name + ":" + (_file_sha(p) if os.path.isfile(p) else "MISSING") + "\n").encode("utf-8"))
    p = os.path.join(HERE, "terms.json")
    h.update(("terms.json:" + (_file_sha(p) if os.path.isfile(p) else "MISSING") + "\n").encode("utf-8"))
    return h.hexdigest()


class ChainTruncated(Exception):
    pass


def _read_chain():
    """读链；逐行解析，尾部半行（进程被杀/磁盘满）报 ChainTruncated，不抛裸 JSONDecodeError。"""
    if not os.path.isfile(EVIDENCE_FILE):
        return []
    out = []
    with io.open(EVIDENCE_FILE, encoding="utf-8", errors="replace") as f:
        for i, x in enumerate(f.read().splitlines(), 1):
            if not x.strip():
                continue
            try:
                out.append(json.loads(x))
            except Exception as e:
                raise ChainTruncated("第 %d 行不是完整 JSON（可能写到一半被杀）：%s" % (i, e))
    return out


def _last_chain(records):
    return records[-1].get("chain") if records else "GENESIS"


def run_checker(name, target, extra):
    script = os.path.join(HERE, name + ".py")
    if not os.path.isfile(script):
        print("❌ 检查器不存在：%s" % script, file=sys.stderr)
        return 2, ""
    cmd = [sys.executable, script, target] + list(extra)
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    sys.stdout.write(out)
    return p.returncode, out


def _ensure_trailing_newline():
    """若链文件非空且末尾没有换行，先补一个换行，防新记录与上一行粘连。"""
    if not os.path.isfile(EVIDENCE_FILE) or os.path.getsize(EVIDENCE_FILE) == 0:
        return
    with open(EVIDENCE_FILE, "rb") as f:
        f.seek(-1, os.SEEK_END)
        last = f.read(1)
    if last != b"\n":
        with open(EVIDENCE_FILE, "ab") as f:
            f.write(b"\n")


def write_stamp(name, target, extra, rc, out):
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with _chain_lock():
        records = _read_chain()          # 先读：损坏时抛 ChainTruncated，不改证据文件
        _ensure_trailing_newline()
        prev = _last_chain(records)
        rec = {
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "checker": name,
            "package": os.path.abspath(HERE),
            "target": os.path.abspath(target),
            "target_sha256": _file_sha(target) if os.path.isfile(target) else "MISSING",
            "args": list(extra),
            "rc": rc,
            "out_digest": hashlib.sha256(out.encode("utf-8")).hexdigest(),
            "script_fingerprint": _script_fingerprint(),
            "prev": prev,
        }
        # ★ 若额外参数里有 --body <稿子> 或 --body=<稿子>，记下正文哈希（链上可证「改的是哪一版正文」）
        bp = None
        ex = list(extra)
        for i, a in enumerate(ex):
            if a == "--body" and i + 1 < len(ex):
                bp = ex[i + 1]
            elif a.startswith("--body="):
                bp = a.split("=", 1)[1]
        if bp is not None:
            # 相对路径先按 cwd，再按 target（patch.json）所在目录解析
            bp2 = bp
            if not os.path.isfile(bp2) and os.path.isfile(target):
                alt = os.path.join(os.path.dirname(os.path.abspath(target)), bp)
                if os.path.isfile(alt):
                    bp2 = alt
            rec["body_sha256"] = _file_sha(bp2) if os.path.isfile(bp2) else "UNRESOLVED"
            rec["body_path"] = os.path.abspath(bp2)
        rec["chain"] = _chain_of(rec, prev)
        with io.open(EVIDENCE_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def write_postflight(surfaces):
    """读回交付面的实际字节，落进同一条链（冻结-读回-重查的证据侧）。

    ★ 2026-12-22 沿用 preflight→mutation→readback→postflight 的读回顺序，
      以本链为正本载体。
    """
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with _chain_lock():
        records = _read_chain()          # 先读：损坏时抛 ChainTruncated，不改证据文件
        _ensure_trailing_newline()
        prev = _last_chain(records)
        readback = []
        for s in surfaces:
            if not os.path.isfile(s):
                readback.append({"surface": os.path.abspath(s), "sha256": "MISSING"})
                continue
            readback.append({"surface": os.path.abspath(s), "sha256": _file_sha(s)})
        missing_now = [r["surface"] for r in readback if r["sha256"] == "MISSING"]
        rec = {
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "kind": "postflight",
            "rc": 1 if missing_now else 0,
            "missing": missing_now,
            "readback": readback,
            # ★ 第2层修：postflight 不执行任何 checker，**不得写 script_fingerprint 刷新脚本新鲜度**；
            #   新鲜度由各 checker 最近一次真实落链单独核对。
            "prev": prev,
        }
        rec["chain"] = _chain_of(rec, prev)
        with io.open(EVIDENCE_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    missing = [r["surface"] for r in readback if r["sha256"] == "MISSING"]
    print("[postflight 已落链] 交付面 %d 个，读不到 %d 个，chain 尾值：%s"
          % (len(readback), len(missing), rec["chain"]))
    return 1 if missing else 0


def verify_chain():
    try:
        records = _read_chain()
    except ChainTruncated as e:
        print("结论：**[CHAIN-TRUNCATED]** %s（保留原文件取证，不自动截断）" % e)
        return 1
    if not records:
        print("结论：**[CHAIN-EMPTY]** 无证据链——三件从未被带证据链地运行过")
        return 1
    prev = "GENESIS"
    for i, rec in enumerate(records, 1):
        if rec.get("prev") != prev:
            print("结论：**[CHAIN-BREAK]** 第 %d 条 prev 不符（历史被删改）" % i)
            return 1
        # ★ 与链校验的通行做法一致：算 hash 前先剔除 chain 字段本身，
        #   否则写入时（尚无 chain）与验证时（已有 chain）payload 不同，必然误报 TAMPER。
        probe = dict(rec)
        got = probe.pop("chain", None)
        expected = _chain_of(probe, prev)
        if got != expected:
            print("结论：**[CHAIN-TAMPER]** 第 %d 条自身哈希对不上（内容被改写）" % i)
            return 1
        prev = rec["chain"]
    fp = _script_fingerprint()
    # ★ 按 checker 分别核最近一次真实运行指纹：postflight 只刷新读回，不许掩盖脚本已改未重跑。
    # ★ 2026-12-24：只认**本包**（package 字段＝本目录）的记录；旧记录无 package 字段时按本包认（兼容历史）。
    me = os.path.normcase(os.path.abspath(HERE))

    def _mine(r):
        pk = r.get("package")
        return (pk is None) or (os.path.normcase(os.path.abspath(pk)) == me)

    stale = []
    for name in CHECKERS:
        runs = [r for r in records if r.get("checker") == name and r.get("script_fingerprint") and _mine(r)]
        if not runs or runs[-1].get("script_fingerprint") != fp:
            stale.append(name)
    if stale:
        print("结论：**[CHAIN-STALE]** %s 改过或从未带证据链重跑，postflight 不能替代实跑" % "、".join(stale))
        return 1
    last = records[-1]
    print("结论：**[CHAIN-OK]** 链完好，%d 条（CHAIN-OK 只验链完整与脚本新鲜度，**不等于门禁通过**；rc 逐条看）" % len(records))
    print("最后一条 chain 尾值：%s" % prev)
    print("最后一条：ts=%s checker=%s rc=%s" % (last.get("ts"), last.get("checker"), last.get("rc")))
    # ★ 2026-12-24：按 checker 逐项打印最近一次 rc（带 target 与 ts）——不同 checker 的绿不许互相顶替
    print("各 checker 最近一次（带 target/ts）：")
    for name in CHECKERS:
        runs = [r for r in records if r.get("checker") == name and r.get("script_fingerprint") and _mine(r)]
        if not runs:
            print("  %-14s 无记录" % name)
            continue
        r = runs[-1]
        print("  %-14s rc=%s  ts=%s  target=%s" % (name, r.get("rc"), r.get("ts"), r.get("target")))
    return 0


def main():
    # --postflight 单独分派：交付面是任意个位置参数，不能用固定两个位置参数的 argparse
    if "--postflight" in sys.argv:
        surfaces = [a for a in sys.argv[1:] if a != "--postflight" and a != "--"]
        bad = [a for a in surfaces if a.startswith("-")]
        if bad:
            print("未知旗标：%s（--postflight 只接交付面路径）" % bad[0], file=sys.stderr)
            return 2
        if not surfaces:
            print("用法：run_stamped.py --postflight <交付面1> <交付面2> ...", file=sys.stderr)
            return 2
        try:
            return write_postflight(surfaces)
        except ChainTruncated as e:
            print("[未写入链] 证据链损坏：%s" % e, file=sys.stderr)
            return 4

    # ★ 2026-12-22 修：argparse.REMAINDER 在 Python 3.13 下不把 `--` 后的
    #   带横线参数（如 --academic）收进 extra，导致原用法静默失效。手动切分。
    argv = list(sys.argv[1:])
    if "--" in argv:
        cut = argv.index("--")
        head, extra = argv[:cut], argv[cut + 1:]
    else:
        head, extra = argv, []
    if "-h" in head or "--help" in head:
        print(__doc__)
        return 0
    ap = argparse.ArgumentParser(description="带证据链的写作门禁执行器")
    ap.add_argument("checker", nargs="?")
    ap.add_argument("target", nargs="?")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--tail", type=int, default=None)
    args = ap.parse_args(head)
    if args.verify:
        return verify_chain()
    if args.tail is not None and args.tail < 1:
        print("✗ --tail 须为正整数", file=sys.stderr)
        return 2
    if args.tail:
        try:
            for r in _read_chain()[-args.tail:]:
                print(json.dumps(r, ensure_ascii=False))
        except ChainTruncated as e:
            print("结论：**[CHAIN-TRUNCATED]** %s" % e)
            return 1
        return 0
    if not args.checker or not args.target:
        print("用法：run_stamped.py <checker> <稿件> [-- 额外参数] | --verify | --tail N", file=sys.stderr)
        return 2
    if args.checker not in CHECKERS:
        ap.error("checker 必须是 %s 之一" % ", ".join(CHECKERS))
    if "-h" in extra or "--help" in extra:
        rc, out = run_checker(args.checker, args.target, extra)
        print("\n[未落链] --help 调用不算一次检查，不写证据链。")
        return rc
    rc, out = run_checker(args.checker, args.target, extra)
    try:
        rec = write_stamp(args.checker, args.target, extra, rc, out)
    except LockTimeout as e:
        print("\n[未写入链] %s —— 被包装脚本 rc=%s 已跑完，但证据未落链。" % (e, rc), file=sys.stderr)
        return 4
    except ChainTruncated as e:
        print("\n[未写入链] 证据链损坏：%s —— 被包装脚本 rc=%s 已跑完，但证据未落链。" % (e, rc), file=sys.stderr)
        return 4
    print("\n[证据已落链] chain 尾值：%s" % rec["chain"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
