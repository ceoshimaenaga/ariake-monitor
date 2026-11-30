# -*- coding: utf-8 -*-
"""予測データを日本語の文章にする。

地図は人には伝わるが、検索エンジンや AI には伝わらない。
canvas に描いた絵は、機械から見ればただの画素の塊で、
「11月29日の有明は混むのか」という問いに何も答えない。

そこで、同じ中身を文章としても出す。絵の代わりではなく、
絵が語っていることを言葉でも言う。日付ごとのページを作るのは、
「11月29日 有明 混雑」のような、日付を含む問いに答えるため。

書くときの約束:
  - 数字だけを置かない。「混雑度72」は引用されないが、
    「12時ごろから混み合う」は引用される
  - 固有名詞を省かない。会場名とイベント名がないと、
    その日のページである意味がない
  - 予報であることを必ず書く。実測だと誤解させない
"""

from __future__ import annotations

import html
import json
from datetime import date, datetime, timedelta

WEEK = ("月", "火", "水", "木", "金", "土", "日")

# 混み具合の言い方。数字の上下だけでは、人は行動を決められない
LEVEL_WORD = {1: "すいている", 2: "ふだん通り", 3: "やや混雑",
              4: "混雑", 5: "非常に混雑"}


def jp_date(d: date) -> str:
    return f"{d.month}月{d.day}日（{WEEK[d.weekday()]}）"


def parse_date(s: str) -> date:
    return date(int(s[0:4]), int(s[5:7]), int(s[8:10]))


def hour_of(slot: str) -> int:
    """'2026-11-29T12:00+09:00' から 12 を取る。"""
    try:
        return int(slot[11:13])
    except (ValueError, IndexError):
        return 0


def people(n) -> str:
    """15000 を「1.5万人」に。桁が多い数字は、そのままでは頭に入らない。"""
    if not n:
        return ""
    if n >= 10000:
        man = n / 10000
        s = f"{man:.1f}".rstrip("0").rstrip(".")
        return f"{s}万人"
    return f"{n:,}人"


def events_on(data: dict, d: date) -> list[dict]:
    """その日に開かれているイベント (複数日のものは期間に含まれれば入る)。"""
    s = d.isoformat()
    out = [e for e in data.get("events") or []
           if (e.get("start_date") or "") <= s <= (e.get("end_date") or e.get("start_date") or "")]
    out.sort(key=lambda e: -(e.get("est_attendance") or 0))
    return out


def day_levels(data: dict, d: date) -> list[tuple[dict, dict]]:
    """その日の、地点ごとの混み具合。混む順に返す。"""
    s = d.isoformat()
    out = []
    for key in data.get("spot_order") or []:
        sp = (data.get("spots") or {}).get(key)
        if not sp:
            continue
        for day in sp.get("daily") or []:
            if day.get("date") == s:
                out.append((sp, day))
                break
    out.sort(key=lambda t: -(t[1].get("max") or 0))
    return out


def alerts_on(data: dict, d: date) -> list[dict]:
    s = d.isoformat()
    return [a for a in data.get("alerts") or [] if (a.get("slot") or "").startswith(s)]


def advice_on(data: dict, d: date) -> list[dict]:
    s = d.isoformat()
    return [a for a in data.get("advice") or [] if (a.get("slot") or "").startswith(s)]


def headline(data: dict, d: date) -> str:
    """その日を一文で言う。ページの題にも、検索結果の見出しにもなる。"""
    levels = day_levels(data, d)
    evs = events_on(data, d)
    top = levels[0] if levels else None

    if not top or not (top[1].get("max") or 0):
        return f"{jp_date(d)}の有明・お台場・豊洲は、目立った混雑の予報はありません"

    rank = (top[1].get("level") or {}).get("rank", 2)
    word = LEVEL_WORD.get(rank, "ふだん通り")
    hour = hour_of(top[1].get("peak_slot") or "")
    when = "朝" if hour < 10 else "昼前" if hour < 12 else "昼過ぎ" if hour < 15 \
        else "夕方" if hour < 18 else "夜"

    head = f"{jp_date(d)}の有明・お台場・豊洲は{when}に{word}"
    if evs:
        e = evs[0]
        n = people(e.get("est_attendance"))
        head += f"。{e.get('venue_name') or ''}の「{e.get('title') or ''}」"
        if n:
            head += f"（推定{n}）"
        if len(evs) > 1:
            head += f"ほか{len(evs) - 1}件"
        head += "が重なります"
    return head


def paragraphs(data: dict, d: date) -> list[str]:
    """その日の説明を、文の並びで返す。"""
    out = []
    levels = day_levels(data, d)
    evs = events_on(data, d)

    if levels and (levels[0][1].get("max") or 0):
        sp, day = levels[0]
        hour = hour_of(day.get("peak_slot") or "")
        rank = (day.get("level") or {}).get("rank", 2)
        out.append(
            f"もっとも混み合うのは{sp.get('name')}で、{hour}時ごろに"
            f"{LEVEL_WORD.get(rank, 'ふだん通り')}の見込みです。"
        )

    # 駅の混雑は、行き方を変えれば避けられる。だから分けて書く
    st = [a for a in alerts_on(data, d) if (a.get("level") or {}).get("rank", 0) >= 4]
    if st:
        seen, parts = set(), []
        for a in st:
            name = a.get("spot_name") or ""
            if name in seen:
                continue
            seen.add(name)
            parts.append(f"{name}は{hour_of(a.get('slot') or '')}時台に"
                         f"{(a.get('level') or {}).get('label', '')}")
            if len(parts) >= 3:
                break
        out.append("、".join(parts) + "の予報です。")

    for a in advice_on(data, d)[:2]:
        if a.get("text"):
            out.append(a["text"])

    if evs:
        names = []
        for e in evs[:4]:
            t = f"{e.get('venue_name') or ''}「{e.get('title') or ''}」"
            tm = e.get("start_time")
            if tm:
                t += f"（{tm}〜）"
            names.append(t)
        out.append("この日の予定は、" + "、".join(names)
                   + (f"ほか{len(evs) - 4}件" if len(evs) > 4 else "") + "です。")
    return out


def hourly_rows(data: dict, d: date, spot_key: str | None = None) -> list[tuple[int, int]]:
    """時間ごとの混み具合 (時, 0-100)。全地点の最大をその時間の代表とする。"""
    s = d.isoformat()
    best: dict[int, float] = {}
    for key in data.get("spot_order") or []:
        if spot_key and key != spot_key:
            continue
        sp = (data.get("spots") or {}).get(key) or {}
        for p in sp.get("series") or []:
            slot = p.get("slot") or ""
            if not slot.startswith(s):
                continue
            h = hour_of(slot)
            v = p.get("score") or 0
            if v > best.get(h, -1):
                best[h] = v
    return [(h, round(best[h])) for h in sorted(best)]


# ---------------------------------------------------------------------------
# 構造化データ。検索エンジンと AI に「これはイベントだ」と伝える。
# 文章と同じ中身を、機械向けの形でもう一度言っているだけで、
# 人に見せない情報を混ぜてはいけない (それは偽装になる)。
# ---------------------------------------------------------------------------

# 会場のイラスト (designs/icons/png → 配信時は icons/png/)。Event の image に使う。
# 実際の建物の写真を参照して描いたもので、会場を表す絵として偽りがない。
VENUE_IMAGES = {"bigsight", "ariake_arena", "ariake_coliseum", "garden_theater",
                "shiki_ariake", "ariake_garden"}
def _venue_address(venue: str) -> dict:
    """会場の住所。config の place_address (番地まで) があればそれを使う。"""
    addr = {"@type": "PostalAddress", "addressLocality": "江東区",
            "addressRegion": "東京都", "addressCountry": "JP"}
    try:
        import config
        full = (config.SPOTS.get(venue) or {}).get("place_address") or ""
    except Exception:                                       # noqa: BLE001
        full = ""
    # "東京都江東区有明3-11-1" → 都 / 区 / 番地 に分ける (港区・品川区の会場もある)
    if full.startswith("東京都"):
        rest = full[len("東京都"):]
        for ward in ("江東区", "港区", "品川区"):
            if rest.startswith(ward):
                addr["addressLocality"] = ward
                addr["streetAddress"] = rest[len(ward):]
                break
    return addr


def _event_description(e: dict, d: date) -> str:
    """Event の description。ページ本文が言っていることだけを言う。"""
    venue = e.get("venue_name") or ""
    s = f"{venue}で開かれる予定のイベントです。"
    if e.get("start_time"):
        s += f"開始は{e['start_time']}。"
    if (e.get("end_date") or e.get("start_date")) != e.get("start_date"):
        s += f"{parse_date(e['start_date']).month}月{parse_date(e['start_date']).day}日から" \
             f"{parse_date(e['end_date']).month}月{parse_date(e['end_date']).day}日まで。"
    s += f"{jp_date(d)}の{venue}と周辺の駅・道路・施設の混雑予報をこのページに載せています。"
    return s


def jsonld(data: dict, d: date, base: str) -> str:
    items = []
    for e in events_on(data, d):
        venue = e.get("venue") or ""
        ev = {
            "@type": "Event",
            "name": e.get("title"),
            # Search Console が「description / image が無い」と推奨で指摘した
            # (2026-11-29)。organizer / performer / offers も指摘されたが、
            # 主催者・出演者・券の情報は集めていないので書かない。
            # 無いものを埋めると偽装になる。
            "description": _event_description(e, d),
            "image": f"{base}icons/png/{venue}.png" if venue in VENUE_IMAGES
                     else f"{base}app/icon-512.png",
            "startDate": e.get("start_date"),
            "endDate": e.get("end_date") or e.get("start_date"),
            "eventStatus": "https://schema.org/EventScheduled",
            "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
            "location": {
                "@type": "Place",
                "name": e.get("venue_name"),
                "address": _venue_address(venue),
            },
        }
        if e.get("start_time"):
            ev["startDate"] = f"{e['start_date']}T{e['start_time']}:00+09:00"
        if e.get("url"):
            ev["url"] = e["url"]
        items.append(ev)

    page = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "name": headline(data, d),
                "description": " ".join(paragraphs(data, d))[:300],
                "url": f"{base}{d.isoformat()}/",
                "datePublished": data.get("generated_at"),
                "dateModified": data.get("generated_at"),
                "isPartOf": {"@type": "WebSite", "name": "混雑マップ", "url": base},
            },
            *items,
        ],
    }
    return json.dumps(page, ensure_ascii=False, indent=1)


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def bar(v: int) -> str:
    """時間別の棒。画像を使わないので、読み上げにも検索にも残る。"""
    n = max(0, min(10, round(v / 10)))
    return "█" * n + "・" * (10 - n)


STYLE = """
:root{--bg:#0d0d0d;--fg:#e6e6e6;--dim:#9aa0a6;--line:#2a2a2a;--acc:#58a6ff}
@media(prefers-color-scheme:light){:root{--bg:#fff;--fg:#1a1a1a;--dim:#5f6368;--line:#e0e0e0}}
*{box-sizing:border-box}
body{margin:0;padding:0 16px 48px;background:var(--bg);color:var(--fg);
 font:16px/1.8 system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif}
.wrap{max-width:720px;margin:0 auto}
h1{font-size:1.35rem;line-height:1.5;margin:24px 0 8px}
h2{font-size:1.05rem;margin:32px 0 8px;padding-bottom:6px;border-bottom:1px solid var(--line)}
a{color:var(--acc)}
.note{color:var(--dim);font-size:.85rem}
.lead{font-size:1.02rem}
table{width:100%;border-collapse:collapse;font-size:.9rem}
td,th{padding:4px 8px;border-bottom:1px solid var(--line);text-align:left}
td.b{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--dim);
 letter-spacing:-1px;white-space:nowrap}
.nav{display:flex;gap:12px;flex-wrap:wrap;margin:24px 0;font-size:.9rem}
.cta{display:inline-block;margin:20px 0;padding:10px 18px;border:1px solid var(--acc);
 border-radius:8px;text-decoration:none}
ul{padding-left:1.2em}
footer{margin-top:40px;padding-top:16px;border-top:1px solid var(--line);
 color:var(--dim);font-size:.8rem}
"""


def date_page(data: dict, d: date, all_dates: list[date], base: str) -> str:
    """その日1日分のページ。人が読んで役に立つものだけを書く。

    検索のためだけの中身の薄いページは作らない。
    その日の予定・時間帯・駅の見通しという、実際に要る情報を載せる。
    """
    head = headline(data, d)
    paras = paragraphs(data, d)
    evs = events_on(data, d)
    rows = [(h, v) for h, v in hourly_rows(data, d) if v > 0]
    levels = [(sp, day) for sp, day in day_levels(data, d) if (day.get("max") or 0) > 0]

    i = all_dates.index(d) if d in all_dates else -1
    prev = all_dates[i - 1] if i > 0 else None
    nxt = all_dates[i + 1] if 0 <= i < len(all_dates) - 1 else None

    p = []
    p.append("<!doctype html><html lang=\"ja\"><head><meta charset=\"utf-8\">")
    p.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    p.append(f"<title>{esc(jp_date(d))}の有明・お台場・豊洲の混雑予報</title>")
    p.append(f'<meta name="description" content="{esc(head)}">')
    p.append(f'<link rel="canonical" href="{esc(base)}{d.isoformat()}/">')
    p.append(f'<meta property="og:title" content="{esc(jp_date(d))}の混雑予報">')
    p.append(f'<meta property="og:description" content="{esc(head)}">')
    p.append(f"<style>{STYLE}</style>")
    p.append(f'<script type="application/ld+json">{jsonld(data, d, base)}</script>')
    p.append("</head><body><div class=\"wrap\">")

    p.append(f"<h1>{esc(head)}</h1>")
    p.append('<p class="note">イベントの予定から計算した<strong>予報</strong>です。'
             'その場の実測ではありません。'
             f'（{esc((data.get("generated_at") or "")[:16].replace("T", " "))} 時点）</p>')

    for s in paras:
        p.append(f'<p class="lead">{esc(s)}</p>')

    p.append(f'<a class="cta" href="{esc(base)}">地図で見る（3日先まで）</a>')

    if rows:
        p.append("<h2>時間帯ごとの混み具合</h2>")
        p.append("<table><tr><th>時刻</th><th>混み具合</th><th></th></tr>")
        for h, v in rows:
            p.append(f'<tr><td>{h}時</td><td class="b">{bar(v)}</td><td>{v}</td></tr>')
        p.append("</table>")
        p.append('<p class="note">0〜100 の目安。100 に近いほど混み合います。</p>')

    if evs:
        p.append("<h2>この日の予定</h2><ul>")
        for e in evs:
            t = f"{esc(e.get('venue_name'))}　{esc(e.get('title'))}"
            tm = " ".join(x for x in [e.get("start_time"), e.get("end_time")] if x)
            if tm:
                t += f"（{esc(tm.replace(' ', '〜'))}）"
            n = people(e.get("est_attendance"))
            if n:
                t += f"　推定{esc(n)}"
            if e.get("url"):
                t = f'<a href="{esc(e["url"])}" rel="noopener">{t}</a>'
            p.append(f"<li>{t}</li>")
        p.append("</ul>")

    if levels:
        p.append("<h2>場所ごとの見通し</h2><table><tr><th>場所</th><th>ピーク</th><th>混み具合</th></tr>")
        for sp, day in levels[:12]:
            lv = (day.get("level") or {}).get("label", "")
            p.append(f"<tr><td>{esc(sp.get('name'))}</td>"
                     f"<td>{hour_of(day.get('peak_slot') or '')}時</td>"
                     f"<td>{esc(lv)}（{round(day.get('max') or 0)}）</td></tr>")
        p.append("</table>")

    p.append('<div class="nav">')
    if prev:
        p.append(f'<a href="{esc(base)}{prev.isoformat()}/">← {esc(jp_date(prev))}</a>')
    p.append(f'<a href="{esc(base)}">地図</a>')
    if nxt:
        p.append(f'<a href="{esc(base)}{nxt.isoformat()}/">{esc(jp_date(nxt))} →</a>')
    p.append("</div>")

    p.append("<footer><p>混雑の予報の作り方：各会場が公表している予定と、"
             "会場の規模・曜日・天候・祝日から、時間ごとの人の集まりを計算しています。"
             "実際の人数を数えているわけではありません。</p><p>"
             + "　".join(esc(a) for a in (data.get("attribution") or []))
             + "</p></footer>")
    p.append("</div></body></html>")
    return "\n".join(p)


def today_block(data: dict, d: date, all_dates: list[date], base: str) -> str:
    """地図ページに最初から入れておく文章。

    JavaScript が動く前の HTML に入っていることに意味がある。
    検索エンジンや AI は、絵も、後から描かれた文字も読まない。
    """
    p = ['<section id="summary">']
    p.append(f"<h2>{esc(headline(data, d))}</h2>")
    for s in paragraphs(data, d)[:3]:
        p.append(f"<p>{esc(s)}</p>")
    p.append('<p class="note">イベントの予定から計算した<strong>予報</strong>です。'
             'その場の実測ではありません。'
             f'（{esc((data.get("generated_at") or "")[:16].replace("T", " "))} 時点）</p>')
    if all_dates:
        links = " ".join(
            f'<a href="{esc(base)}{x.isoformat()}/">{esc(jp_date(x))}</a>'
            for x in all_dates)
        p.append(f"<p>日ごとの詳しい予報：{links}</p>")
    p.append("</section>")
    return "\n".join(p)


def sitemap(base: str, all_dates: list[date], generated_at: str) -> str:
    """検索エンジンに、どのページがあるかを伝える。"""
    day = (generated_at or "")[:10]
    u = [f"<url><loc>{base}</loc><lastmod>{day}</lastmod>"
         "<changefreq>hourly</changefreq><priority>1.0</priority></url>"]
    for x in all_dates:
        u.append(f"<url><loc>{base}{x.isoformat()}/</loc><lastmod>{day}</lastmod>"
                 "<changefreq>daily</changefreq><priority>0.8</priority></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(u) + "\n</urlset>\n")


def covered_dates(data: dict) -> list[date]:
    """予報が出ている日を、重複なく古い順に返す。"""
    seen = set()
    for key in data.get("spot_order") or []:
        sp = (data.get("spots") or {}).get(key) or {}
        for day in sp.get("daily") or []:
            if day.get("date"):
                seen.add(day["date"])
    return [parse_date(s) for s in sorted(seen)]
