# -*- coding: utf-8 -*-
"""HTMLから「登録への入口」らしいリンクを拾う。

外部サイトのどこから申し込むのかを、推測せずに中身から確かめるため。
当てずっぽうのURLを人に渡すと、404を踏ませて時間を奪う。
"""

import html
import re
import sys

WANT = re.compile(r"登録|申込|申し込|エントリ|はじめる|始める|sign ?up|regist|entry", re.I)
A = re.compile(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.S | re.I)


def main() -> None:
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        s = f.read()
    base = sys.argv[2] if len(sys.argv) > 2 else ""
    seen = set()
    for m in A.finditer(s):
        href, text = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
        text = html.unescape(re.sub(r"\s+", " ", text)).strip()
        if not text or len(text) > 40:
            continue
        if not (WANT.search(text) or WANT.search(href)):
            continue
        if href.startswith("#") or href in seen:
            continue
        seen.add(href)
        if href.startswith("/") and base:
            href = base.rstrip("/") + href
        print(f"  {text}  ->  {href}")
        if len(seen) >= 8:
            break
    if not seen:
        print("  (見つからず)")


if __name__ == "__main__":
    main()
