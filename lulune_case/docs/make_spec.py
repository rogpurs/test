"""全部入りの仕様書 docs/LULUNE_SPEC.md を作る（ケース・基板・部品・運用・画像生成 AI 用プロンプト）
ケースの寸法と基板の部品表は lulune_case_r30.py / pcb/design.py から読むので、設計を変えたら再実行するだけ。"""
import collections
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pcb"))
import lulune_case_r30 as C  # noqa: E402
import design as D  # noqa: E402

o = []
w = o.append

w("# Lulune 端末 仕様書（全部入り）\n")
w("お店の入口の郵便受けに付ける、屋外用の NFC リーダー。カーポートの下に設置。"
  "予約したお客さまやスタッフが、スマホ（Apple Wallet / Google Wallet のパス）をかざすと読み取り、Wi-Fi で知らせる。"
  "呼び出しボタン（インターホン代わり）・マイク・スピーカー・温湿度センサー付き。電池（単3 リチウム ×3）で動く。\n")

# ---------------------------------------------------------------- 運用
w("## 1. 運用イメージ\n")
w("""### 設置
- 場所：お店の入口、郵便受けの正面（金属）。カーポートの下で、強風のときだけ雨がかかる程度。
- 取り付け：台座を VHB 両面テープで郵便受けに貼る → 本体を上のフックに掛ける → 下からいたずら防止ねじ 1 本で固定。
- 見た目：グレーのマットな樹脂の箱（幅 83 × 高さ 149 × 奥行 36 mm）、厚みのあるがっちりした形。上の 1/3 が手前に 18° 傾いた斜面で、上端に小さなひさし。

### お客さま（予約あり、1 日 0〜5 組くらい）
1. 端末の前に立つ。スマホや手が近づくと、端末が自動で目を覚ます（上の帯の電極が近づきを検知）。
2. Wallet に入れたパスを表示したスマホを、斜面の **NFC マーク**にかざす。
3. 読み取れたら **緑の LED** が光り、スピーカーから「ピッ」/ 案内の音声。
4. お店のスタッフのスマホ等に、Wi-Fi 経由で「〇〇さま 到着」の通知。
5. 読めない・予約がないとき → **赤の LED** と案内の音声。

### かざしたときの流れ（解錠・音声）
1. RYRR30D がスマホを検知 → 「ピッ」＋緑 LED 点滅 → 音声「そのままお待ちください」（同時に Wi-Fi 接続・サーバー確認）
2. サーバーがパスの ID → お客さま（LINE ユーザー）→ 予約を確認し、結果を返す
3. 結果ごとの動き：

| 状況 | 端末の音声 | ほかの動き |
|---|---|---|
| 予約時間内 | 「解錠されました」（緑 LED 点灯） | スマートロックを解錠 → 解錠の確認後に音声 |
| 予約時間外・ドロップイン可 | 「現在ドロップイン利用が可能です。LINE にご利用案内を送信しましたので、ご確認ください」 | LINE で案内を送る（解錠はしない） |
| ドロップインのパスで時間前 | 「〇時からご利用いただけます」 | — |
| 予約時間外・空きなし | 「現在空きがございません。またの機会にお越しください」 | — |
| 読み取れない | 「もう一度かざしてください」（赤 LED） | — |
| 通信エラー / 8 秒以上 | 「LINE のミニアプリから解錠してください」 | 予備の手段＝今の LINE ミニアプリ |

- パスの種類：
  - **会員**：パスは LINE からだけ登録できる会員証（1 人 1 枚）。予約ごとには作らない。予約の有無はかざした時にサーバーが判断。
  - **未会員のドロップイン**：Web で支払い → その予約用のパスを発行（最初から NFC の値入り）。時間外にかざされたらサーバーが断り、「〇時からご利用いただけます」と案内（パスの更新待ちが起きない）。
- 知らないパス・パスなしでかざされたとき：「LINE から会員登録してください」等の案内（文言は要検討）。
- 目標：かざしてから解錠まで 5 秒以内（見込み 2〜4 秒、試作で測定）。
- 音声は端末のフラッシュに保存（番号で再生）。どれを流すかはサーバーが決める。夜は音量を下げる。

### 呼び出し（インターホン代わり）
- 正面の丸い **呼び出しボタン**（くぼみ＋ベルの刻印）を触ると、スタッフに通知＋チャイム。
- マイクとスピーカーがあるので、将来は会話（通話）もできる設計（ファームは後から）。

### スタッフ
- スタッフ用のパスでかざすと、出入りの記録。

### 見守り
- 電池の残量・温度・湿度を定期的に送る。電池が減ったら通知。
- 電池交換：下のねじを外して本体を持ち上げる → 台座側の電池ボックスで交換。
- 書き込み（ファーム更新）：本体を外して、基板の裏の USB-C に差す（Wi-Fi 経由の更新も可能）。

### 電池の持ち（見込み）
- 単3 リチウム（Energizer Ultimate Lithium）×3 で **約 2〜4 か月**（使い方しだい）。
- 普段は ESP32-S3 が眠っていて、RYRR30D（NFC）の電源は切ってある。近づいたときだけ起きる。
""")

# ---------------------------------------------------------------- ケース
w("## 2. ケース（JLC3DP）\n")
w(f"""### 外形・構造
| 項目 | 値 |
|---|---|
| 本体 外形 | 幅 {C.BODY_W:.0f} × 高さ {C.BODY_H:.1f} × 奥行 {C.Y_V + C.VHB_T:.1f} mm（上端の奥行 {C.Y_HOOD + C.VHB_T:.1f}） |
| 形 | 下は垂直の正面、Z={C.Z_SE:.1f} mm から上は手前に {C.TILT_DEG:.0f}° 傾いた斜面（折れ目は R{C.CREASE_R:.0f} の丸み）、上端にひさし（{C.HOOD_H:.0f} mm） |
| 壁の厚さ | 正面・斜面・底 {C.WALL} mm / 左右 {C.SIDE_WALL} mm（外をがっちり） |
| 台座 | {2 * C.BASE_HW:.1f} × {C.BASE_TOP - C.BASE_Z0:.1f} × {C.BASE_T:.0f} mm。VHB で郵便受けに貼る |
| 固定 | 上：台座のフックに本体を掛ける / 下：M3 いたずら防止タッピングねじ 1 本（インサートなし） |
| 素材 | MJF PA12、グレー、染色・仕上げなし（約 85 g、約 $23） |
| 防水 | ひさし＋水切り溝、底の水抜き穴、内部に乾燥剤。パッキンなし（湿気がこもるため） |

### 正面の部品（外から見えるもの）
| もの | 場所 | 大きさ |
|---|---|---|
| ① NFC ステッカー | 斜面（RYRR30D のアンテナの真正面） | 凹み 40×40 mm、深さ 0.5 |
| 呼び出しボタン | 正面 左下（見る人から見て） | 指が収まる浅い皿形のくぼみ φ18・深さ 0.6 ＋ ベルの刻印（ステッカー不要） |
| ② ロゴ ステッカー | 正面 下（スピーカーの前） | 凹み 50×14 mm |
| LED スリット | 斜面のすぐ下 | 30×1.2 mm（内側に透明フィルム 36×6） |
| マイクの穴 | ボタンの右 | φ1.2 mm（内側の筒で基板のマイクへ） |
| スピーカーの音 | 底のスリット（11 本） | |

### 中の配置（上から）
1. RYRR30D（NFC モジュール 70×40）：斜面の裏、表面から {C.K_MF:.1f} mm。4 本の柱に M2 ねじ。
2. 自作の基板（70×45）：その下、正面の内側に 1 mm 空けて M2 ねじ 4 本。表は電極だけ、部品は裏。
3. 電池ボックス（単3×3）：台座側、基板の後ろ。台座のツメで留める。
4. スピーカー（70×30×17）：いちばん下、両面テープで台に貼る＋下の受け・左右のガイドで囲む。

### 中の固定・作業のしやすさ
- RYRR30D・基板の柱は太め（φ6〜6.4）、ねじ穴は外面から 1 mm 残して深く。
- 基板の下の辺を受ける棚 3 か所（ねじがゆるんでも下がらない）。
- 結束バンド留め（左右の内壁、基板の下の辺の高さ）：電池・スピーカーの線をまとめる。
- 乾燥剤ポケット（左の内壁・スピーカーの後ろ、上が開いた箱、シリカゲル 1〜2 g）。
- 取り付け：上のフック（幅 44 mm）に下側を少し開いて引っ掛け → フックを支点に下側を壁へ押し込む → 下からねじ。この動きで干渉がないことを確認済み。

### チェック結果
```
{open(os.path.join(ROOT, "out_r30", "check_report.txt")).read().strip()}
```

### ファイル
| ファイル | 中身 |
|---|---|
| `order_r30/lulune_body.stl` / `lulune_base.stl` | **JLC3DP に発注するファイル**（本体・台座） |
| `out_r30/lulune_body.step` / `lulune_base.step` | 同じ形の STEP（CAD 用） |
| `out_r30/lulune_assembly.step` | 組み立て図（中身の位置確認用） |
| `lulune_case_r30.py` | ケースを作るプログラム（CadQuery） |
| `print/lulune_a4_actual_size.pdf` | A4 実寸図（ステッカーの型つき） |
| 3D プレビュー | https://claude.ai/artifact/KaLBLZcLpqMk3HHPU21AcK |

![外観](img/pv_ext.png) ![中身](img/pv_inside.png) ![分解](img/pv_explode.png) ![断面](img/pv_section.png)
""")

# ---------------------------------------------------------------- 基板
w("## 3. 基板（JLCPCB 実装まで）\n")
w(f"""### 概要
- 大きさ {D.BOARD_W:.0f} × {D.BOARD_H:.0f} mm、2 層、1.6 mm。部品はすべて裏面（電池側）、表面は静電センサーの電極だけ。
- M2 のネジ穴 4 個（{", ".join(f"({x}, {y})" for x, y in D.HOLES)}、表から見て左下が原点）。
- 配線は EasyEDA Pro の自動配線で行う（部品の配置まで済み）。

### 回路のブロック
| ブロック | 中身 |
|---|---|
| 電源 | 電池（単3×3、3.0〜5.4 V）→ 逆接続保護 P-FET（Q1、USB を差すと電池を切る）→ VBAT → LDO ME6211 で 3.3 V |
| USB-C | 縦型（裏から差す）。5 V → ショットキー → VBAT。データは ESP32-S3 の USB に直結（書き込み・ログ） |
| 電池残量 | VBAT を 1M/1M で半分にして IO4（ADC）で測る |
| マイコン | ESP32-S3-WROOM-1-N16R2（Wi-Fi / BLE、16 MB フラッシュ、2 MB PSRAM）。アンテナは右端、下に銅を置かない |
| NFC | RYRR30D へ 5.1 V：P-FET（Q2）で入口ごと切る → MT3608 昇圧。UART（1k 直列）、リセット、読み取り合図。1.25 mm 6P（PicoBlade） |
| 音 | I2S アンプ NS4168（VBAT 直結）→ スピーカー（JST-PH 2P）。I2S マイク ICS-43434（BCLK/WS 共用） |
| センサー | 温湿度 SHT40（I2C 0x44）、基板の下の辺（底の通気側） |
| タッチ | 表の銅：上の帯＝近づき検知（IO1）、左下の丸 φ16＝呼び出しボタン（IO2）。510 Ω 経由 |
| LED | 赤・緑のリバースマウント（基板の穴越しに表へ光る）→ ケースの LED スリット |

### ESP32-S3 のピン割り当て
| GPIO | 用途 |
|---|---|
""")
gp = {"4": "IO4", "5": "IO5", "6": "IO6", "7": "IO7", "8": "IO15", "9": "IO16", "10": "IO17", "11": "IO18",
      "13": "IO19 (USB D-)", "14": "IO20 (USB D+)", "17": "IO9", "25": "IO48", "27": "IO0", "31": "IO38",
      "32": "IO39", "33": "IO40", "34": "IO41", "35": "IO42", "38": "IO2", "39": "IO1", "3": "EN"}
esp = next(p for p in D.P if p["ref"] == "U1")["pins"]
for pin, g in sorted(gp.items(), key=lambda kv: int(kv[0])):
    if esp.get(pin):
        w(f"| {g} | {esp[pin]} |")
w("")

w("### 全部品（回路図の番号・つながり）\n")
w("| 番号 | 部品 | LCSC | 位置 (mm) | 端子 → ネット | メモ |")
w("|---|---|---|---|---|---|")
for p in D.P:
    nets = ", ".join(f"{k}:{v}" for k, v in p["pins"].items() if v)
    w(f"| {p['ref']} | {p['value']} | {p['lcsc'] or '—'} | ({p['pos'][0]:.1f}, {p['pos'][1]:.1f}) | {nets} | {p.get('note', '')} |")
w("")

w("### BOM（JLC 実装用、同じ部品をまとめたもの）\n")
rows = list(csv.reader(open(os.path.join(ROOT, "pcb", "release", "lulune_board_BOM.csv"), encoding="utf-8")))
w("| " + " | ".join(rows[0]) + " |")
w("|" + "---|" * len(rows[0]))
for r in rows[1:]:
    w("| " + " | ".join(r) + " |")
w("""
**未確認の LCSC 番号**（EasyEDA で BOM を読み込んだときに確認）：R22 75k（C25798）・R28 0Ω（C17168）・R29/R30 510Ω（C25123）・Q3 2N7002（C8545）・L1 10µH（C167967）。
USB-C（GT-USB-7051A）の高さは未確認（ケースでは 9 mm と仮定、電池まで 2.5 mm の余裕）。

### ファイル
| ファイル | 中身 |
|---|---|
| `pcb/release/lulune_board_v8.zip` | **EasyEDA Pro に取り込む** KiCad 一式（回路図・基板） |
| `pcb/release/lulune_board_BOM.csv` / `_CPL.csv` | JLC 実装の部品表・位置 |
| `pcb/design.py` | 回路と配置の元データ（ここを直して再生成） |
| `pcb/build_pcb.py` / `build_sch.py` / `export.py` | 基板・回路図・発注ファイルを作るプログラム |
| `pcb/parts_3d.json` | 部品の外形と高さ（ケースの干渉チェック用） |

![基板 裏（部品側）](img/board_back.png) ![基板 表（電極）](img/board_front.png)
""")

# ---------------------------------------------------------------- 買う物
w("## 4. 部品・購入リスト（基板とケース以外）\n")
w("""| もの | 品名 | 状態 |
|---|---|---|
| NFC モジュール | REYAX RYRR30D 評価キット（Apple VAS / Google Smart Tap） | 購入済み |
| 電池 | Energizer Ultimate Lithium 単3 ×3 | 購入済み |
| 電池ボックス | YFFSFDC 単3×3（58×47×15、線のみ） | 購入済み |
| スピーカー | uxcell 70×30×17、4Ω 3W、PH2.0 コネクタ付き | 購入済み |
| 中継 | WAGO WFR-2BP | 購入済み |
| 電池の線 | 予備スピーカーの PH2.0 線を切って使う | 手持ち |
| ねじ | Kisata M2 / M2.6 タッピングセット | 購入済み |
| 下のねじ | M3 いたずら防止（ピン付きトルクス）タッピング ×10 mm | 要確認 |
| 6P ケーブル | 1.25 mm（MX1.25 / PicoBlade）6P 両端コネクタ | キットに入っているか確認 → なければ購入 |
| 乾燥剤 | シリカゲル 小袋 | 未購入 |
| 透明フィルム | LED 窓（36×6、内側に貼る） | 手持ちで可 |
| 両面テープ | VHB（台座用・スピーカー用） | |
| ステッカー | ① NFC 39×39（金属なし）② ロゴ 49×13（屋外用・0.5 mm 以下） | 作成予定 |
""")

w("## 5. 費用の目安\n")
w("""| 項目 | 目安 |
|---|---|
| ケース（JLC3DP、MJF PA12 グレー） | 約 $23 |
| 基板（5 枚・部品実装込み） | 1 枚 約 2,600〜3,000 円（拡張部品の追加料金込み、要カート確認） |
| 発注 | JLCPCB と JLC3DP はまとめて発注・同梱（カートで確認） |
""")

# ---------------------------------------------------------------- 画像生成
w("## 6. 画像生成 AI 用のプロンプト\n")
w("添付するとよい画像：`img/pv_ext.png`（外観）・`img/pv_section.png`（横から）・`img/a4_actual_size.png`（寸法）。\n")
w("""### 共通の説明（最初に貼る）
```
A small outdoor NFC reader device mounted on the front of a metal mailbox at a shop entrance, under a carport.
The device is a sturdy, thick-walled matte grey 3D-printed nylon (MJF PA12) box, 83 mm wide, 149 mm tall, 36 mm deep (about the size of a large smartphone standing up, but thicker).
Shape: the lower two-thirds is a flat vertical front; the upper third tilts back toward the wall by 18 degrees, forming a slightly angled reading surface, with a small overhanging hood (5 mm) at the very top. Softly rounded edges.
On the angled upper face: a 40x40 mm square sticker with an NFC / "tap your phone here" icon.
Just below the angle: a thin horizontal light slit (30 x 1.2 mm) that glows green or red.
On the vertical front: a shallow round finger dish (18 mm) with an engraved bell icon (call button, touch-sensitive, no physical button) at the lower left, a tiny microphone pinhole next to it, and a 50x14 mm logo sticker near the bottom. Speaker slots on the underside.
No screen, no visible screws on the front. Minimal, clean, Japanese small-shop style.
```

### シーン 1：お客さまがかざす
```
A customer holds an iPhone showing a wallet pass close to the angled NFC sticker on the device. The light slit glows soft green. Evening, warm carport light, shop entrance in the background, realistic photo, shallow depth of field.
```

### シーン 2：呼び出しボタン
```
A visitor touches the round engraved bell dish on the front of the device with one finger, like an intercom. Daytime, mailbox at a small Japanese shop entrance, realistic photo.
```

### シーン 3：スタッフ側の通知
```
Inside the shop, a staff member looks at a smartphone notification: "Lulune: 〇〇様が到着しました" with battery 82%, 18°C, 60%. Clean UI, realistic photo.
```

### シーン 4：設置の様子
```
Side view of the device stuck on a metal mailbox with double-sided tape, under a carport roof, light rain in the background but the device stays dry under the roof. Realistic product photo.
```

### 日本語版（共通）
```
店の入口、カーポートの下にある金属の郵便受けの正面に貼られた、小さな屋外用 NFC リーダー。
グレーのマットな 3D プリント樹脂の箱。幅 83 mm・高さ 149 mm・奥行 36 mm、壁が厚くがっちりした印象。
下の 2/3 は垂直な正面、上の 1/3 は壁側へ 18° 傾いた斜面で、いちばん上に 5 mm の小さなひさし。角は丸い。
斜面に 40 mm 角の NFC マークのステッカー（「ここにかざす」）。その下に細い横長の光るスリット（緑／赤に光る）。
正面の左下に直径 18 mm の浅い皿形のくぼみとベルの刻印（触るだけのタッチボタン）、その横に小さなマイク穴、下の方に 50×14 mm のロゴステッカー。
画面なし、正面にねじは見えない。シンプルで清潔な、日本の小さなお店の雰囲気。
```
""")

open(os.path.join(HERE, "LULUNE_SPEC.md"), "w", encoding="utf-8").write("\n".join(o) + "\n")
print("ok")
