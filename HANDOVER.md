# 有明 混雑マップ — RTX機への引き継ぎ

> **最終更新 2026-11-29。** この日までにクラウド側で進んだことは
> 10-2 / 10-3 / 10-4 / 10-5 にまとめてある。**10-5 だけは先に読むこと**
> （クラウド側にしか無いものの話）。
>
> いまの状態: **https://konzatsu.app/ で公開中**。
> **2026-11-29 16:53 JST から RTX機 (`C:\dev\ariake-monitor`) の毎時タスクが
> 動いている**（タスクスケジューラ経由の実行で push → Pages 配信まで確認済み）。
> クラウドの Actions も **まだ併存させている**。RTX機の毎時実行が数回連続で
> 成功したのを `local\refresh.log` で確かめてから、2-1 の手順でクラウドを止める
> （2026-10-25 に先に止めて21日間データが凍った）。

公開ページ: https://konzatsu.app/

このファイルだけ読めば、RTX機で全部動かせるようにしてある。
**なぜそうなっているか**（判断の経緯・捨てた案・踏んだ失敗）は [CONTEXT.md](CONTEXT.md) に別途ある。

---

## 1. これは何か

有明・豊洲・お台場の **31地点** の混雑を、いまと3日先まで、実際の地形の地図の上に出すサイト。
対象は有明の住民と、これから有明に行く人。

| 種別 | 数 | 例 |
|---|---|---|
| イベント会場 | 6 | 東京ビッグサイト、有明アリーナ、有明コロシアム |
| 周辺施設 | 20 | 有明ガーデン、がん研有明病院、ららぽーと豊洲 |
| 駅 | 4 | 国際展示場、有明、有明テニスの森、東京ビッグサイト |
| 道路 | 1 | 首都高有明/湾岸 |

**機械学習は使っていない。GPUは不要。** 依存は `requests` / `beautifulsoup4` / `feedparser` と
Python標準ライブラリだけ。やっているのは31地点×72時間ぶんの四則演算で、
ラズパイでも動く。RTX機を使うのは「1台で完結させたい」という理由であって、性能のためではない。

---

## 2. いまの運用体制

**2026-11-29 時点: RTX機とクラウドが併存している（移行の途中）。**

| やること | どこで | いつ |
|---|---|---|
| 混雑データの収集・予測 | **RTX機** | 毎時**37**分（タスク `AriakeMonitor_Collect`） |
| 〃（併存中の保険） | クラウド `collect.yml` | 毎時7分の cron。実際は GitHub の遅延で **6〜9時間おき**にしか走っていない |
| イベント表の読み取り（JS） | **RTX機** | 毎時タスクの中で、前回から6時間たっていれば自動（`--auto-render`） |
| 〃 | クラウド `render.yml` | 6時間おきの cron |
| 公開ページの配信 | GitHub Pages | `pages.yml`。main に push されると自動 |
| 観測ログの蓄積 | **RTX機** | `ariake.db`（永続。2026-11-29 から貯め始め） |

両方が `ariake.json` をコミットするので、`local\refresh.py` は衝突しても止まらない
ようにしてある（収集前に origin を取り込み、送るときは手元を採る。rebase に
失敗したら中断して次の回に任せる）。クラウド側も `pull --rebase || true` なので
負けた回は push できずに終わるだけで、壊れはしない。

### 2-1. クラウドを止める手順（RTX機の毎時実行が安定したら）

1. `local\refresh.log` で、タスクの回（`===== ... refresh --push --auto-render =====`）が
   **連続して「反映: OK」か「データに変更なし」で終わっている**ことを確かめる。
   `schtasks /Query /TN AriakeMonitor_Collect /V /FO LIST` の Last Result が 0 であること
2. `.github/workflows/collect.yml` と `render.yml` の `schedule:` の2行をコメントアウトして push
3. `pages.yml`（push で動く）と手動実行（workflow_dispatch）はそのまま残す

> **戻すとき**は 9 章「クラウドに戻したい」。

---

## 3. RTX機でのセットアップ（初回だけ）

### 3-1. クローン

```
git clone https://github.com/ceoshimaenaga/ariake-monitor C:\dev\ariake-monitor
```

熱海モニターが `C:\dev\atami-monitor` なので、横に並べる想定。

### 3-2. 必要なもの

- **Python 3.10 以上** — インストール時に「Add python.exe to PATH」にチェック
- **Git** — クローンと push に使う
- **cloudflared**（任意）— この PC から直接公開したい場合のみ

### 3-3. セットアップ実行

`local\setup_windows.bat` を実行（**管理者権限は要らない**。自分のアカウントの
タスクとして登録する）。以下が自動で走る。

1. `pip install -r requirements.txt`
2. `pip install playwright` → `playwright install chromium`（初回は数分）
3. `local\register_task.ps1` でタスクスケジューラに `AriakeMonitor_Collect` を登録
   （毎時**37分**。クラウドの7分と同時刻に送り合わないため）
4. 初回の収集を `--render --push` で1回実行

タスクが呼ぶのは `local\collect_hourly.bat`（`refresh.py --push --auto-render`）。
**この bat は ASCII だけで書いてある**: cmd.exe は `chcp 65001` と日本語が混ざった
bat で読み位置がずれ、行を途中で切って落ちる（実機で踏んだ）。日本語の説明は
`refresh.py` 側に書く。

2026-11-29 に RTX機で実機確認済み: 手順 1〜4 と、タスクスケジューラ経由の実行
→ push → `pages.yml` → https://konzatsu.app/ の更新まで通った。
ログインしているときだけ動く設定（他のタスクと同じ）。PC がスリープや停止
から戻ったら、逃した回を1回だけ取り返す。

### 3-4. GitHub への push 設定

`--push` を使うなら、Git の認証を通しておく。

```
git config --global user.name  "ceoshimaenaga"
git config --global user.email "ceoshimaenaga@gmail.com"
```

HTTPS なら初回 push でブラウザ認証が出る。通らなければ Personal Access Token を使う。

> **API キーは一切不要。** 有料APIは使っていないので、シークレットの設定は無い。

---

## 4. ふだん使うもの

| したいこと | すること |
|---|---|
| 手元で地図を見る | `local\serve.bat` → http://localhost:8787/ |
| **地図を直す** | `local\dev.bat` → 保存してブラウザ再読み込みで反映 |
| いますぐ更新して公開 | `python local\refresh.py --push`（または `local\collect_hourly.bat`） |
| イベント表も読み直す | `python local\refresh.py --push --render` |
| この PC から直接公開 | `local\publish.bat`（cloudflared。未導入・未検証） |
| 動いているか見る | `local\refresh.log`（UTF-8。5MB で `.1` に世代交代） |
| タスクの状態を見る | `schtasks /Query /TN AriakeMonitor_Collect /V /FO LIST`（Last Result が 0 なら成功） |
| タスクを登録し直す | `powershell -ExecutionPolicy Bypass -File local\register_task.ps1` |

手で `refresh.py` を叩くときは `set PYTHONUTF8=1` を先に（タスクの bat は自動でやる）。

### デザインを直すとき

原本は **`designs/5-atlas.html` の1枚だけ**。`local\dev.bat` はこれを直接配信するので、
保存 → ブラウザ再読み込みだけで反映される（ビルド不要）。
公開用の `index.html` は `ariake/build_site.py` がこれから生成するので、原本は二重に持っていない。

---

## 5. ファイルの地図

```
ariake-monitor/
├ ariake/
│  ├ collect.py        収集の入口。これを叩くと ariake.json ができる
│  ├ config.py         ★31地点の定義、イベント取得元、モデルの係数
│  ├ forecast.py       混雑予測のモデル本体
│  ├ render.py         JSで描かれるページを Playwright で読む
│  ├ build_site.py     公開用 _site/ を組み立てる
│  ├ fetch_basemap.py  OpenStreetMap から地形を取る
│  ├ locate.py         ★スポットの座標を実際の建物に合わせる
│  └ sources/          取得元ごとの処理（events / jma / odpt / routes …）
├ designs/
│  ├ 5-atlas.html      ★地図ページの原本。デザインはここだけ直せばいい
│  ├ basemap.json      OSM の地形（建物2,415 / 道路899 / 公園494 …）
│  └ icons/png/        建物イラスト11枚
├ local/               ★RTX機用。setup / register_task / collect_hourly / refresh / serve / dev / publish
├ ariake-common.js     色・レベル・パーソナライズの共通処理
├ ariake-settings.js   「マイ設定」パネル
├ ariake.json          出力データ（これが公開される）
└ ariake.db            観測ログ（gitignore。この PC にだけ残る）
```

---

## 6. 混雑予測のモデル

```
混雑度 = 平常値 × 天候係数 × 祝日係数 + イベント負荷
```

- 来場者数を**入場カーブと退場カーブに分解**して時間ごとに割り振る
- **会場**は「滞在人数」、**駅と道路**は「通過する人の流れ」、**周辺施設**は
  「滞在人数＋イベント後の流入」として別々に扱う
- 会場から周辺への影響は**距離で減衰**させる（ガウス、推定なので上限あり）
- 巨大イベントは**軟飽和**させる（10万人でも線形には増えない）
- 同じ会場で複数の展示会が同時開催のときは、**会場の1日あたり上限**で圧縮する

係数は全部 `ariake/config.py` にある。いじるならそこ。

---

## 7. データの出どころ

| 種類 | 出どころ | 備考 |
|---|---|---|
| イベント予定 | 東京ビッグサイト / 有明コロシアム / 東京ガーデンシアター / 有明ガーデン | HTML直読み |
| 〃 | 有明アリーナ / 有明四季劇場 | **JSで描かれるので `--render` が要る** |
| 地形・建物・道路 | OpenStreetMap（ODbL） | `fetch_basemap.py`、滅多に変わらない |
| 天気 | Open-Meteo | 無料・キー不要 |

建物イラストは、それぞれの**実際の写真を参照して生成**したもの（Higgsfield）。
参照元の URL は `designs/refs/sources.json` に記録してある。

### 使っていないもの（有料なので）

- **BestTime.app** — Googleマップの「人気の時間帯」相当。実測の混雑が取れる。月数千円〜
- **Google Routes API** — 道路の実測所要時間
- **ODPT** — 運行情報。無料トークンだが未取得

`config.py` にコードは入っていて、環境変数を入れれば動く。
`BESTTIME_API_KEY` / `GOOGLE_MAPS_API_KEY` / `ODPT_TOKEN`。
**いまは全部未設定で、その分は「平常値ベースの推定」になっている。**

---

## 8. 残っている課題

### 8-1. 座標がまだ手入力の2件

| 施設 | 状況 |
|---|---|
| 有明GYM-EX | OSM に名前が無い。「GYM-EX」「有明体操」で検索して0件 |
| 有明四季劇場（春・秋） | 同上。「四季劇場」「劇団四季」で0件 |

拡大するとマーカーが数百mずれて見える。**推測で動かすより残してある。**

直す方法は2つ。

1. 正しい建物が分かるなら `ariake/config.py` の `lat` / `lng` を直接書き換える
2. OSM 自体に登録する → 次回 `locate.py --find` で自動的に拾える

他の29地点は実際の建物の輪郭に合わせ済み（最大1km ずれていたのを修正）。

### 8-2. Windows実機で未検証のもの

2026-11-29 に `collect_hourly.bat` / `register_task.ps1` / `refresh.py --push --render`
は RTX機で実機確認した。**`serve.bat` / `dev.bat` / `publish.bat` と
`setup_windows.bat` の通し実行はまだ**。これらは日本語を含む bat なので、3-3 に
書いた cmd.exe の読み位置ずれで落ちる可能性がある（落ちたら ASCII に直す）。
転んだら `local\refresh.log` を見る。

### 8-3. 観測ログがまだ浅い

`ariake.db` は gitignore なので、RTX機で**ゼロから貯め直し**（2026-11-29 開始）。
貯まるほど平常値の精度が上がるので、動かし続けるほど良くなる。
（クラウドのキャッシュは揮発していたので、どのみち長期の蓄積は無かった）

---

## 9. 困ったとき

### 収集が失敗する

```
python ariake/collect.py
```
を直接叩いてエラーを見る。よくある原因は2つ。

- **施設側のページ構造が変わった** → `ariake/sources/events.py` の抽出ロジックを直す。
  `ariake/probe.py --dump <URL>` でページの中身を見られる
- **ネットワーク** → 社内プロキシ等

イベントが0件になった会場があれば、まずそこの公式サイトを人間の目で見る。

### 地図が真っ白

`designs/basemap.json` が壊れているか無い。
`python ariake/fetch_basemap.py` で取り直す。
**Overpass（OSMのAPI）は混雑時に 502/504 を返す。** ミラー4つを3周するようにしてあるが、
それでもダメな時間帯がある。時間を置けば通る。

### マーカーと建物がずれる

```
python ariake/locate.py              # ずれを一覧（ネット不要）
python ariake/locate.py --patch      # 直す
```

名寄せには落とし穴がある。過去に踏んだもの:

- 「イオン」で引くと有明のイオンスタイルを掴み、イオン東雲店が1.4km飛ぶ
- 「会議棟」が会議棟**地下駐車場**を掴む（地下の方が広いため）
- 「潮風公園」が潮風公園**案内図**を掴む

対策として**完全一致を最優先**し、**300㎡未満の輪郭は案内板扱い**にしてある。
新しい施設を足すときは `locate.py` の `MATCH` に追記する。

### クラウドに戻したい

各ワークフローの `schedule:` のコメントを外すだけ。
そのときは RTX機 のタスクを止める（`schtasks /Delete /TN AriakeMonitor_Collect /F`）。

---

## 10. 公開まわり

### いまの公開URL

**https://konzatsu.app/** — ログイン不要、誰でも見られる。
`www.konzatsu.app` も同じ場所へ転送される。
`--push` するたびに `pages.yml` が走って更新される。

ドメインは Cloudflare で取得 (2026-11-28、初年度 $8.20 / 更新 $14.20)。
自動更新はオン。DNS も Cloudflare。

> **Cloudflare のプロキシ (オレンジの雲) は絶対にオンにしないこと。**
> GitHub Pages 側も証明書を出すため、二重になって証明書エラーのループに入る。
> apex と www のどちらも「DNS only」で運用している。

PWA はドメインに紐づく。ドメインを変えると、ホーム画面に追加した人の
アイコンが古い URL を指したまま残る。**変えないこと。**

### この PC から直接公開する場合

`local\publish.bat` が熱海と同じ cloudflared 方式で書いてある。
想定URL は **`ariake.shukuhakudaichou.com`**。事前に一度だけ:

```
cloudflared tunnel login
cloudflared tunnel create ariake
cloudflared tunnel route dns ariake ariake.shukuhakudaichou.com
```

`%USERPROFILE%\.cloudflared\config.yml` に転送先 `http://localhost:8787` を書く。

> **両方残すのを勧める。** PC が落ちている間も GitHub Pages は生き続ける。

---

## 10-2. 検索・AI への出し方（2026-11-29 に追加）

### なぜやったか

地図は canvas に描いているので、検索エンジンや AI から見れば画素の塊でしかない。
HTML に最初から入っている文字は **74文字** しかなく、「11月29日の有明は混むのか」
という問いに何も答えられなかった。競合の `odaibacrowdforecast.com` が Google の
AI に紹介されていて、こちらが紹介されない理由はこれ。

### 何を入れたか

| | 中身 | 作っている場所 |
|---|---|---|
| 予報の文章 | トップに470字 | `ariake/summary.py` → `build_site.py` |
| 日ごとのページ | `/2026-11-29/` 形式で8日分、各1200〜1700字 | 同上 |
| 構造化データ | 全ページに schema.org/Event | `summary.jsonld()` |
| sitemap.xml / robots.txt | 自動生成 | `build_site.write_pages()` |
| IndexNow | 配信後に Bing 等へ自動通知 | `pages.yml` の最後の手順 |

**書くときの約束**（`summary.py` の冒頭にも書いてある）:

- 数字だけを置かない。「混雑度72」は引用されないが「12時ごろから混み合う」は引用される
- 会場名とイベント名を省かない
- 予報であることと、いつ時点かを必ず書く

### 済んでいる登録

- **Google Search Console**: 所有権確認済み（DNS TXT）、`https://konzatsu.app/sitemap.xml` 送信済み、9ページ検出
- **IndexNow**: 鍵は `indexnow.key`（公開してよい。公開されていないと所有権の証明にならない）

### 数日後に見るところ

Search Console の「ページ」「検索パフォーマンス」。インデックス状況と、
どんな言葉で表示されたかが分かる。反映には数日〜数週間かかる。

---

## 10-3. 過去イベントの記録（2026-11-29 に追加）

`events_history.json` に **228件**（2026-01〜11）。`ariake/backfill.py` が作る。

### 要点

- **各会場は終わったイベントを消す。** ビッグサイトは `?ym=202601` を指定しても
  11月12月の予定を返す（パラメータが無視される）。だから**インターネット
  アーカイブ**から読んでいる
- **連投すると拒否される。** 1回ごとに5秒空け、拒否されたら待って4回まで試す。
  「届かなかった」と「保存版が無い」は別物として扱うこと（混同すると、
  取れるはずのものを無いと誤って諦める）。1時間に 100 回を超えるあたりから
  503 → タイムアウト → 接続拒否の順に悪化した（2026-11-29 実測）。
  当たったら 15 分ほど置くと戻る
- 走らせるたびに**増えるだけ**で、既にある記録は消さない
- 保存版には**前後の月の予定も載っている**（ビッグサイトの 6 ページ目は 3 週間先、
  四季の公演期間は 1 年）。保存された月で切らず、依頼した範囲に重なるものを
  全部拾う。同じイベントが複数の月の保存版に載っていても鍵が同じなら 1 件

### 走らせ方

Actions の `backfill` を手で実行（`dry_run` を外すとコミットまでする）。
RTX機なら `python ariake/backfill.py --from 2026-01 --dry-run`（書かずに件数だけ）、
`--dry-run` を外すと `events_history.json` に書く（コミットは手で）。
1回15〜30分かかる。会場ごとに終わった時点で 1 行出るので、途中で止めても
そこまでは読める。予測には使っていない。

### 会場ごとの取り方（2026-11-29 に直した）

- **ビッグサイト**: 一覧は 1 ページ 10 件で、2 ページ目以降は
  `search.php?page=N`。アーカイブに保存されているページ番号は月によってまばら
  （1 月は 6・7 ページ目だけ、10 月は 1〜5 ページ目、3 月は無し）なので、
  `archive_prefixes` で `search.php` 配下の保存版を月ごとに全部読む。
  結果: 月 10 件の頭打ちが 1 月 30 / 4 月 30 / 5 月 22 / 6 月 20 / 10 月 50 件に
- **有明コロシアム**: 抽出自体は取れていた（9 件）。0 件だったのは、保存版が
  2026 年は 4 月の 1 版しか無く、そこに載る予定が 4 月以外（5 月・11〜3 月）
  だったのを「その月の分だけ数える」フィルタが捨てていたため。範囲で拾う
  ようにして 2 件。あわせて日付の「令和8年5月17日」を西暦に直して読むようにした
  （毎時の収集にも効く。以前は年を今日基準で推定していた）
- **有明四季劇場**: 劇場ページ `theatres/4026/` は施設案内だけで公演の日付が無い
  （毎時の描画収集で取れていた 1 件も「団体チケットボックス」で、公演ではない）。
  公演はサイト全体の JSON `api_stage_list` にあり、劇場コード 4026 の行が有明。
  その JSON の保存版（月 1 版くらい）を読む。期間はロングランの 1 シーズン単位
  （保存版から 2026-01-01〜06-28 と 2026-07-01〜12-31 の 2 件。いまの JSON は
  2026-07-01〜2027-06-30 を返すので、来年は「公演期間」の切り方が変わるかもしれない）

### 取りこぼし（まだ残っているもの）

- ビッグサイトの 2・3・7・8 月は一覧ページ（10 件）しか保存されていない。
  アーカイブに無いものは取れない
- コロシアムの一覧（海上公園なび `park/03_08/event`）は有明以外の海上公園の
  催しも混ざる（野鳥公園フェスティバル等）。毎時の収集も同じ。会場で絞るなら
  各項目の `tags` を見る必要がある
- 四季の毎時収集は劇場ページを描画していて公演を取れていない。
  `api_stage_list` を読む方に切り替えれば直るが、未着手

---

## 10-4. アフィリエイト（2026-11-29 時点）

`offers.json` に表示ロジックだけ実装済み・検証済み。**IDが未取得なので止めてある。**

### 動かす手順

1. 下記で ID を取る
2. `offers.json` の `{SID}` 等を置き換える
3. その案件の `enabled` と、ファイル先頭の `enabled` を `true` にする
4. push すれば出る

`{...}` が残っている案件は**一切表示されない**（リンク切れを出さないため）。
1つずつ埋めれば順に有効化できる。

### 登録先（2026-11-29 に到達確認済み）

| 案件 | 登録URL | 埋める値 |
|---|---|---|
| 楽天トラベル | https://affiliate.rakuten.co.jp/ | `{RAKUTEN_ID}` |
| akippa (駐車場) | https://aff.valuecommerce.ne.jp/reg/affiliate_presignup | `{SID}` `{PID}` |
| 一休.comレストラン | https://media-console.a8.net/signup-mail-send?action=default | `{A8MAT}` |

- 楽天アフィリエイトは楽天アカウントだけで始められる（審査なし）
- **バリューコマースは NAINS AFFILIATE に名称変更**されている。検索すると
  古い名前の記事ばかり出るので注意
- 効き目が一番大きいと見ているのは **akippa**。大型イベントの日に車で来る人は
  実際に満車で困るため

### 守ること

景品表示法のステマ規制により、**「広告」の明示は外せない**。
`label_ad` の文言と `rel="noopener sponsored"` を消さないこと。

---

## 10-5. このセッションにしか無かったもの（引き継ぎ注意）

**Cloudflare の API トークンは、クラウドセッション側の環境に保存されている。
RTX機からは使えない。** ドメインや DNS を操作する必要が出たら、
Cloudflare のダッシュボードから手で行うか、新しいトークンを作ること。

権限は Account→Registrar→Admin / Account Settings→Read /
Zone→Zone→Read / Zone→DNS→Edit、Zone Resources は **All zones**
（新しく取ったドメインを含めるため）。

ゾーンID: `163374f6176b10d37dbc61023fa00d27`（konzatsu.app）

GitHub の push は RTX機側の認証で動くので、こちらは影響しない。

---

## 11. リポジトリの関係

| リポジトリ | 公開 | 中身 |
|---|---|---|
| `ceoshimaenaga/ariake-monitor` | **public** | この有明プロジェクト一式 |
| `ceoshimaenaga/atami-monitor` | private | 熱海モニター。有明の移行元（`ariake/` `designs/` が残っているが**こちらは古い**） |

有明の作業は**必ず `ariake-monitor` 側**でやる。`atami-monitor` の有明関連ワークフローは停止済み。

---

## 12. デザインについて

地図は4種類から選べる（ページ右上「デザイン」）。選択は端末に保存される。

| | 見た目 | 向いている場面 |
|---|---|---|
| 夜のベイ | ほぼ黒の地に青の混雑 | 既定。夜間・暗所 |
| 紙の地図 | 生成り色の紙に淡いグレーの水域 | 昼間・屋外 |
| レーダー | 黒紺＋シアンの海岸線 | 混雑の面が一番くっきり |
| **人流** | 建物と道路だけが光る | **人がどこにいるかが一番わかる** |

**人流だけ描き方が違う。** 他の3つは面（ガウス補間）だが、人流は
「人がいるのは建物の中と道の上」という考え方で、OSM の建物2,415棟と道路899本に**だけ**色を置く。
空き地や水面は塗らない。値も加重平均ではなく「人を送り込んでいる地点の混雑度を距離で減衰させた最大値」を使う。

色は CSS 変数（`--map-sea` など）に持たせて canvas が読む作りなので、
**5つ目を足すときも JS は触らなくていい**。`designs/5-atlas.html` の `:root[data-design="..."]` を増やすだけ。

建物イラストは「なし / 小 / 大」から選べる。既定は小。
