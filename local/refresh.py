"""手元の PC だけで、収集から公開までを一度に回す。

    python local/refresh.py                 # 収集してサイトを組む
    python local/refresh.py --push          # そのうえで GitHub に反映する
    python local/refresh.py --render        # イベント表がJSで描かれるサイトも読む
    python local/refresh.py --auto-render   # 前回の読み取りから 6 時間たっていれば読む

毎時タスク (local\\collect_hourly.bat) は --push --auto-render で呼ぶ。
クラウド (GitHub Actions) でやっていたことと同じ内容を、順番に実行する。
観測ログ (ariake.db) はこの PC に残るので、動かすほど平常値の精度が上がる。
Actions のキャッシュと違って揮発しない。

クラウドの毎時収集と併存する前提で書いてある
----------------------------------------------
RTX機の毎時実行が安定するまでクラウド側も止めない (2026-10-25 に止めて
21日間データが凍った)。すると両方が ariake.json をコミットするので、
素朴に pull --rebase すると衝突して rebase の途中で止まり、以後の毎時実行が
全部失敗する。そこで

  1. 収集の前に origin を取り込む (衝突したら origin 側を採る。手元の古い
     データはこれから作り直すので惜しくない)
  2. 収集の後に送るときも取り込む (衝突したら手元を採る。いま作った方が新しい)
  3. どちらも失敗したら rebase を中断して元に戻し、次の回に任せる

rebase 中の -X ours / theirs は直感と逆で、ours = origin 側、theirs = 手元の
コミット。1 は -X ours、2 は -X theirs になる。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RENDERED = os.path.join(ROOT, "ariake", "rendered_events.json")
RENDER_EVERY_SEC = 6 * 3600          # クラウドの render.yml と同じ間隔
DATA_FILES = ["ariake.json", "ariake/rendered_events.json"]


def run(args: list[str], what: str) -> bool:
    print(f"\n--- {what}", flush=True)
    t = time.time()
    r = subprocess.run([sys.executable] + args, cwd=ROOT)
    ok = r.returncode == 0
    print(f"--- {what}: {'OK' if ok else '失敗'} ({time.time() - t:.1f}s)", flush=True)
    return ok


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git"] + list(args), cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def sync_from_origin() -> bool:
    """収集の前に origin を取り込む。

    クラウドが更新した ariake.json と、別のセッションが push したコードの
    両方をここで受け取る。前回の push が失敗して手元にコミットが残っていても
    ここで解消する。
    """
    print("\n--- origin を取り込む", flush=True)
    r = git("pull", "--rebase", "--autostash", "-X", "ours", "origin", "main")
    if r.returncode != 0:
        git("rebase", "--abort")
        print("警告: 取り込みに失敗。手元の状態のまま続けます\n" + r.stderr.strip(),
              flush=True)
        return False
    out = (r.stdout + r.stderr).strip().splitlines()
    print(out[-1] if out else "取り込み完了", flush=True)
    return True


def publish() -> bool:
    """変更のあったデータファイルをコミットして送る。"""
    changed = [f for f in DATA_FILES
               if git("status", "--porcelain", "--", f).stdout.strip()]
    if not changed:
        print("\nデータに変更なし。反映はしません。", flush=True)
        return True
    print("\n--- GitHub に反映: " + ", ".join(changed), flush=True)
    git("add", "--", *changed)
    c = git("commit", "-m", "chore: refresh ariake congestion data")
    if c.returncode != 0:
        print("コミットに失敗\n" + c.stdout + c.stderr, flush=True)
        return False
    # 送る直前にクラウドが push していることがあるので、取り込んでから送る。
    # それでも弾かれたら (その数秒の間にまた push された) 一度だけやり直す。
    for attempt in (1, 2):
        r = git("pull", "--rebase", "--autostash", "-X", "theirs", "origin", "main")
        if r.returncode != 0:
            git("rebase", "--abort")
            print("反映: 失敗 (origin との統合ができず。次回の収集で解消します)\n"
                  + r.stderr.strip(), flush=True)
            return False
        p = git("push", "origin", "HEAD:main")
        if p.returncode == 0:
            print("反映: OK", flush=True)
            return True
        print(f"push が弾かれた ({attempt}回目)\n" + p.stderr.strip(), flush=True)
    print("反映: 失敗 (push が通らず。次回の収集でまとめて送ります)", flush=True)
    return False


def rendered_is_stale() -> bool:
    if not os.path.exists(RENDERED):
        return True
    return time.time() - os.path.getmtime(RENDERED) > RENDER_EVERY_SEC


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--push", action="store_true",
                    help="ariake.json をコミットして GitHub に反映する")
    ap.add_argument("--render", action="store_true",
                    help="JS で描かれるイベント表も読む (Playwright が要る)")
    ap.add_argument("--auto-render", action="store_true",
                    help="前回の読み取りから 6 時間たっていれば --render と同じことをする")
    args = ap.parse_args()

    print(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} refresh "
          f"{' '.join(sys.argv[1:]) or '(引数なし)'} =====", flush=True)

    if args.push:
        sync_from_origin()

    # JS で描かれるページは、必要なときだけ。毎時やるには重い。
    if args.render or (args.auto_render and rendered_is_stale()):
        run(["ariake/render.py"], "イベント表を読む (ブラウザ)")

    if not run(["ariake/collect.py"], "混雑データを集める"):
        print("\n収集に失敗しました。ネットワークか、施設側のページの変更が原因です。",
              flush=True)
        raise SystemExit(1)

    run(["ariake/build_site.py"], "公開用サイトを組む")

    if not args.push:
        print("\n完了。手元で見るには local\\serve.bat を実行してください。", flush=True)
        return
    if not publish():
        raise SystemExit(2)


if __name__ == "__main__":
    main()
