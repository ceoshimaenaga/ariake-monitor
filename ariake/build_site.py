"""公開サイト (_site/) を組み立てる。

designs/5-atlas.html を唯一の原本として扱い、公開用に
  - 相対パス (../ariake.json など) を配信時のフラットな配置に合わせる
  - 検索避け (noindex) を外す
だけを行う。原本を二重に持たないので、デザインを直せば公開ページも直る。

GitHub Pages のワークフローから呼ばれる。手元でも
    python ariake/build_site.py && python -m http.server -d _site
で同じものを確認できる。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import summary

# 公開先。日ごとのページの canonical と sitemap に使う
BASE_URL = "https://konzatsu.app/"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")

PAGE = "designs/5-atlas.html"
# (コピー元, 配信パス)
ASSETS = [
    ("ariake-common.js", "ariake-common.js"),
    ("ariake-settings.js", "ariake-settings.js"),
    ("ariake.json", "ariake.json"),
    ("offers.json", "offers.json"),
]
# 配信しないもの。named は座標合わせ (locate.py) にしか使わないのに
# 146KB あり、地図ページは読んでいない。全訪問者に配る理由がない。
BASEMAP_DROP = ("named",)
ASSET_DIRS = [("designs/icons/png", "icons/png"), ("designs/app", "app")]


# 配信版にだけ入れる Service Worker の登録。
# updatefound で新しい版が入ったら、次に開いたときに確実に切り替わるよう
# ページを読み直す (ホーム画面に置くと、古い版が居座りやすいため)。
SW_SNIPPET = """<script>
if ("serviceWorker" in navigator) {
  addEventListener("load", function () {
    navigator.serviceWorker.register("sw.js").then(function (reg) {
      reg.addEventListener("updatefound", function () {
        var w = reg.installing;
        if (!w) return;
        w.addEventListener("statechange", function () {
          if (w.state === "installed" && navigator.serviceWorker.controller) {
            location.reload();
          }
        });
      });
    }).catch(function () { /* 登録できなくても、ただのサイトとして動く */ });
  });
}
</script>
"""


# アクセス計測 (Cloudflare Web Analytics、2027-01-02 追加)。Cookie は使わない。
# token は公開ページに載せるためのサイト識別子で、秘密の鍵ではない。
# 手元の確認用サーバーや github.io では送らないよう、正式ドメインだけに限る。
# ここは JS を置くだけの方式。Cloudflare のプロキシ (オレンジ雲) はオンにしない。
ANALYTICS = """<script>
(function () {
if (location.hostname === "konzatsu.app" && location.protocol === "https:") {
  var b = document.createElement("script");
  b.type = "module";
  b.src = "https://static.cloudflareinsights.com/beacon.min.js";
  b.setAttribute("data-cf-beacon", '{"token": "b0fd02b3cb414db4ab7f63ff0b0cd5f6"}');
  document.head.appendChild(b);
}
})();
</script>
"""


def add_analytics(out: str) -> int:
    """書き出した全ページの </head> の直前に計測を入れる。"""
    n = 0
    for dp, _, names in os.walk(out):
        for name in names:
            if not name.endswith(".html"):
                continue
            path = os.path.join(dp, name)
            with open(path, encoding="utf-8") as f:
                html = f.read()
            if "data-cf-beacon" in html or "</head>" not in html:
                continue
            with open(path, "w", encoding="utf-8") as f:
                f.write(html.replace("</head>", ANALYTICS + "</head>", 1))
            n += 1
    return n


def build_page() -> str:
    with open(os.path.join(ROOT, PAGE), encoding="utf-8") as f:
        html = f.read()
    # designs/ から一段上を見ていたものを、配信時は同じ階層に置く
    html = html.replace('src="../ariake-', 'src="ariake-')
    html = html.replace('A.load("../ariake.json")', 'A.load("ariake.json")')
    # 公開ページなので検索避けは外す
    html = re.sub(r'\s*<meta name="robots"[^>]*>', "", html)
    # manifest は配信時に app/ の下に置く
    html = html.replace('href="manifest.webmanifest"', 'href="app/manifest.webmanifest"')
    # Service Worker は配信するときだけ入れる。手元の開発用サーバーで
    # 登録してしまうと、直したはずのものが古いまま出て混乱するため。
    html = html.replace("</body>", SW_SNIPPET + "</body>")
    # 予報の文章を、HTML に最初から入れておく。
    # 地図は canvas に描いているので、検索エンジンや AI からは
    # ただの画素に見える。同じ中身を言葉でも置いておかないと、
    # 「11月29日の有明は混むのか」という問いに何も答えられない。
    # 人にも読める場所に置く (隠し文字にはしない)。
    html = html.replace("</body>", summary_section() + "</body>")

    # タブに出る名前は案の番号ではなくサービス名にする
    html = html.replace(
        "<title>有明 混雑モニター — 案5 ATLAS</title>",
        "<title>有明 混雑マップ</title>\n"
        '<meta name="description" content="有明・豊洲・お台場の混雑状況と3日先までの'
        '予測を、実際の地形の地図の上に表示します。">',
    )
    return html


SUMMARY_CSS = """
<style>
#summary{max-width:720px;margin:32px auto 48px;padding:0 16px;line-height:1.9}
#summary h2{font-size:1.1rem;line-height:1.6;margin:0 0 12px}
#summary p{margin:0 0 10px}
#summary .note{opacity:.7;font-size:.85rem}
#summary a{color:var(--acc,#58a6ff)}
</style>
"""


def summary_section() -> str:
    """地図ページに入れる、その日の予報の文章。"""
    try:
        with open(os.path.join(ROOT, "ariake.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return ""
    dates = summary.covered_dates(data)
    if not dates:
        return ""
    return SUMMARY_CSS + summary.today_block(data, dates[0], dates, BASE_URL)


def write_pages(out: str) -> int:
    """日ごとのページと、検索エンジン向けの案内を書き出す。

    日付ごとに URL を分けるのは、「11月29日 有明 混雑」のように
    日付を含めて探す人に、その日のページを返せるようにするため。
    中身は人が読んで役に立つものだけ (予定・時間帯・駅の見通し)。
    """
    try:
        with open(os.path.join(ROOT, "ariake.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        print("ariake.json が読めないので日ごとのページは作らない", flush=True)
        return 0
    dates = summary.covered_dates(data)
    for d in dates:
        day_dir = os.path.join(out, d.isoformat())
        os.makedirs(day_dir, exist_ok=True)
        with open(os.path.join(day_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(summary.date_page(data, d, dates, BASE_URL))
    with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(summary.sitemap(BASE_URL, dates, data.get("generated_at") or ""))
    with open(os.path.join(out, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}sitemap.xml\n")

    # IndexNow の鍵。更新を検索側に直接知らせるのに使う。
    # 「この鍵を置けるのはこのサイトの持ち主だけ」という理屈で所有権を示すので、
    # 公開してよい (むしろ公開されていないと意味がない)。
    key = indexnow_key()
    if key:
        with open(os.path.join(out, f"{key}.txt"), "w", encoding="utf-8") as f:
            f.write(key)

    # 知らせる先の一覧も書き出しておく。通知は配信が終わってから行う
    # (まだ無いページを知らせても、見に来たときに404になるだけ)
    with open(os.path.join(out, "urls.txt"), "w", encoding="utf-8") as f:
        f.write(BASE_URL + "\n")
        for d in dates:
            f.write(f"{BASE_URL}{d.isoformat()}/\n")
    return len(dates)


def indexnow_key() -> str:
    """IndexNow の鍵を読む。無ければ空。"""
    try:
        with open(os.path.join(ROOT, "indexnow.key"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def main() -> None:
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_page())

    # Service Worker はサイト全体を見る必要があるので、ルートに置く
    # (app/ の下に置くと app/ 以下しか面倒を見られない)
    shutil.copy2(os.path.join(ROOT, "designs/app/sw.js"),
                 os.path.join(OUT, "sw.js"))

    for src, dst in ASSETS:
        shutil.copy2(os.path.join(ROOT, src), os.path.join(OUT, dst))

    # 基盤地図は、配信に要らない部分を落としてから置く
    import json
    with open(os.path.join(ROOT, "designs/basemap.json"), encoding="utf-8") as f:
        base = json.load(f)
    dropped = sum(len(json.dumps(base.pop(k, []), ensure_ascii=False).encode())
                  for k in BASEMAP_DROP)
    with open(os.path.join(OUT, "basemap.json"), "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, separators=(",", ":"))
    print(f"basemap.json: 配信に不要な {dropped / 1024:.0f} KB を落とした", flush=True)
    for src, dst in ASSET_DIRS:
        shutil.copytree(os.path.join(ROOT, src), os.path.join(OUT, dst))

    n = write_pages(OUT)
    print(f"日ごとのページ: {n} 日分 + sitemap.xml / robots.txt", flush=True)

    print(f"アクセス計測: {add_analytics(OUT)} ページ", flush=True)

    # Jekyll に触らせない (_ で始まる名前などを消されないように)
    open(os.path.join(OUT, ".nojekyll"), "w").close()

    # 独自ドメイン。リポジトリ直下に CNAME を置いた時だけ配る。
    #
    # 置いた瞬間から GitHub Pages はそのドメインを待ち受け、既定の
    # xxx.github.io では開けなくなる。だから DNS を向けた後に置くこと。
    # (ファイルの有無で切り替わるので、外せば元に戻る)
    cname = os.path.join(ROOT, "CNAME")
    if os.path.exists(cname):
        shutil.copy2(cname, os.path.join(OUT, "CNAME"))
        with open(cname, encoding="utf-8") as f:
            print(f"独自ドメイン: {f.read().strip()}", flush=True)

    total = sum(
        os.path.getsize(os.path.join(dp, n))
        for dp, _, ns in os.walk(OUT) for n in ns
    )
    print(f"_site/ を作成: {total / 1024 / 1024:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
