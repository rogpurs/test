# Lulune 端末 仕様書（全部入り）

お店の入口の郵便受けに付ける、屋外用の NFC リーダー。カーポートの下に設置。予約したお客さまやスタッフが、スマホ（Apple Wallet / Google Wallet のパス）をかざすと読み取り、Wi-Fi で知らせる。呼び出しボタン（インターホン代わり）・マイク・スピーカー・温湿度センサー付き。電池（単3 リチウム ×3）で動く。

## 1. 運用イメージ

### 設置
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

## 2. ケース（JLC3DP）

### 外形・構造
| 項目 | 値 |
|---|---|
| 本体 外形 | 幅 83 × 高さ 149.1 × 奥行 35.7 mm（上端の奥行 23.6） |
| 形 | 下は垂直の正面、Z=97.5 mm から上は手前に 18° 傾いた斜面（折れ目は R12 の丸み）、上端にひさし（5 mm） |
| 壁の厚さ | 正面・斜面・底 2.5 mm / 左右 3.5 mm（外をがっちり） |
| 台座 | 75.2 × 140.0 × 3 mm。VHB で郵便受けに貼る |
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
1. RYRR30D（NFC モジュール 70×40）：斜面の裏、表面から 4.7 mm。4 本の柱に M2 ねじ。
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
本体 外形 W×H×D = 83.0 × 149.1 × 35.7 mm（奥行は金属面から下の垂直面まで。上端は 23.6）、傾斜 18°、折れ目 Z=97.5
台座 75.2 × 140.0 × 3.0 mm、VHB 面積 / 本体投影 = 85 %
NFC アンテナ（モジュール表面）～金属: 上端 17.4 / 下端 29.7 mm、～斜面の外面 4.7 mm（ステッカー部 4.2）
近づき検知の電極（基板の表面）～正面外面 3.5 mm
設置スペース 90.0×160.0 に収まる: True
RYRR30D の形: メーカー STEP
干渉体積 [mm3]（0 が正常）
  body × base: 0.00
  body × module: 0.00
  body × pcb: 0.00
  body × pcb_parts: 0.00
  body × battery: 0.00
  body × speaker: 0.00
  base × module: 0.00
  base × pcb: 0.00
  base × pcb_parts: 0.00
  base × battery: 0.00
  base × speaker: 0.00
  module × pcb: 0.00
  module × pcb_parts: 0.00
  module × battery: 0.00
  module × speaker: 0.00
  pcb × battery: 0.00
  pcb × speaker: 0.00
  pcb_parts × battery: 0.00
  pcb_parts × speaker: 0.00
  battery × speaker: 0.00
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

## 3. 基板（JLCPCB 実装まで）

### 概要
- 大きさ 70 × 45 mm、2 層、1.6 mm。部品はすべて裏面（電池側）、表面は静電センサーの電極だけ。
- M2 のネジ穴 4 個（(3.5, 4.0), (66.5, 4.0), (3.5, 41.0), (66.5, 41.0)、表から見て左下が原点）。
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

| EN | EN |
| IO4 | VBAT_ADC |
| IO5 | I2C_SDA |
| IO6 | I2C_SCL |
| IO7 | MIC_SD |
| IO15 | AMP_SD |
| IO16 | I2S_WS |
| IO17 | I2S_BCLK |
| IO18 | I2S_DOUT |
| IO19 (USB D-) | USB_DN |
| IO20 (USB D+) | USB_DP |
| IO9 | LED_R |
| IO48 | LED_G |
| IO0 | IO0 |
| IO38 | NFC_PWR |
| IO39 | NFC_RST |
| IO40 | NFC_IND |
| IO41 | NFC_TX |
| IO42 | NFC_RX |
| IO2 | TOUCH_BTN |
| IO1 | TOUCH_PROX |

### 全部品（回路図の番号・つながり）

| 番号 | 部品 | LCSC | 位置 (mm) | 端子 → ネット | メモ |
|---|---|---|---|---|---|
| J1 | S2B-PH-SM4-TB | C295747 | (10.0, 5.5) | 1:BAT_IN, 2:GND | 電池 JST-PH 2P（下の辺向き） |
| Q1 | AO3401A | C15127 | (13.0, 26.0) | 1:VBUS, 2:VBAT, 3:BAT_IN | 逆接続保護・USB 優先の P-MOSFET |
| R1 | 10k | C25744 | (9.5, 29.0) | 1:VBUS, 2:GND |  |
| D3 | B5819W | C8598 | (16.0, 30.5) | 1:VBAT, 2:VBUS | USB 5V → VBAT（ショットキー） |
| C1 | 22uF | C45783 | (16.5, 26.0) | 1:VBAT, 2:GND |  |
| U2 | ME6211C33M5G-N | C82942 | (38.0, 27.5) | 1:VBAT, 2:GND, 3:VBAT, 5:+3V3 | LDO 3.3V 500mA |
| C2 | 1uF | C52923 | (35.0, 27.5) | 1:VBAT, 2:GND |  |
| C3 | 22uF | C45783 | (41.6, 27.5) | 1:+3V3, 2:GND |  |
| J4 | GT-USB-7051A | C2843970 | (27.0, 22.0) | A1:GND, B1:GND, A12:GND, B12:GND, S1:GND, A4:VBUS, B4:VBUS, A9:VBUS, B9:VBUS, A5:CC1, B5:CC2, A6:USB_DP, B6:USB_DP, A7:USB_DN, B7:USB_DN | USB-C 縦型（裏から差す） |
| R2 | 5.1k | C25905 | (21.0, 25.5) | 1:CC1, 2:GND |  |
| R17 | 5.1k | C25905 | (33.0, 25.5) | 1:CC2, 2:GND |  |
| R5 | 1M | C26083 | (41.5, 20.0) | 1:VBAT, 2:VBAT_ADC |  |
| R6 | 1M | C26083 | (41.5, 17.5) | 1:VBAT_ADC, 2:GND |  |
| C8 | 100nF | C1525 | (40.3, 17.5) | 1:VBAT_ADC, 2:GND |  |
| Q2 | AO3401A | C15127 | (11.0, 32.5) | 1:NFC_SW_G, 2:VBAT, 3:BST_IN | RYRR30D 電源スイッチ |
| R20 | 100k | C25741 | (8.0, 35.5) | 1:VBAT, 2:NFC_SW_G |  |
| Q3 | 2N7002 | C8545 | (11.5, 41.5) | 1:NFC_PWR, 2:GND, 3:NFC_SW_G |  |
| R21 | 100k | C25741 | (8.0, 39.5) | 1:NFC_PWR, 2:GND |  |
| U5 | MT3608 | C84817 | (16.0, 37.8) | 1:BST_SW, 2:GND, 3:BST_FB, 4:BST_IN, 5:BST_IN | 昇圧 5.1V |
| C40 | 22uF | C45783 | (11.5, 37.5) | 1:BST_IN, 2:GND |  |
| L1 | 10uH | C167967 | (22.0, 33.0) | 1:BST_IN, 2:BST_SW | FNR5040S100MT |
| D4 | B5819W | C8598 | (22.0, 37.6) | 1:NFC_5V, 2:BST_SW |  |
| R22 | 75k | C25798 | (16.0, 41.0) | 1:NFC_5V, 2:BST_FB |  |
| R23 | 10k | C25744 | (16.0, 42.5) | 1:BST_FB, 2:GND |  |
| C41 | 22uF | C45783 | (26.5, 33.5) | 1:NFC_5V, 2:GND |  |
| C42 | 22uF | C45783 | (26.5, 37.2) | 1:NFC_5V, 2:GND |  |
| J3 | 53261-0671 | C17393620 | (35.0, 35.2) | 1:NFC_5V, 2:GND, 3:NFC_IND_M, 4:NFC_TXD_M, 5:NFC_RXD_M, 6:NFC_RST_M | RYRR30D（PicoBlade 6P） |
| R24 | 1k | C11702 | (44.5, 36.0) | 1:NFC_IND, 2:NFC_IND_M |  |
| R25 | 1k | C11702 | (45.7, 36.0) | 1:NFC_RX, 2:NFC_TXD_M |  |
| R26 | 1k | C11702 | (46.9, 36.0) | 1:NFC_TX, 2:NFC_RXD_M |  |
| R27 | 1k | C11702 | (48.1, 36.0) | 1:NFC_RST, 2:NFC_RST_M |  |
| U1 | ESP32-S3-WROOM-1-N16R2 | C2913205 | (57.0, 23.0) | 1:GND, 2:+3V3, 3:EN, 4:VBAT_ADC, 5:I2C_SDA, 6:I2C_SCL, 7:MIC_SD, 8:AMP_SD, 9:I2S_WS, 10:I2S_BCLK, 11:I2S_DOUT, 13:USB_DN, 14:USB_DP, 17:LED_R, 25:LED_G, 27:IO0, 31:NFC_PWR, 32:NFC_RST, 33:NFC_IND, 34:NFC_TX, 35:NFC_RX, 38:TOUCH_BTN, 39:TOUCH_PROX, 40:GND, 41:GND | Wi-Fi、16MB フラッシュ + 2MB PSRAM |
| C5 | 10uF | C19702 | (38.0, 30.4) | 1:+3V3, 2:GND |  |
| C6 | 100nF | C1525 | (34.7, 30.4) | 1:+3V3, 2:GND |  |
| R3 | 10k | C25744 | (32.6, 30.4) | 1:+3V3, 2:EN |  |
| C7 | 1uF | C52923 | (30.5, 30.4) | 1:EN, 2:GND |  |
| R4 | 10k | C25744 | (57.5, 12.5) | 1:+3V3, 2:IO0 |  |
| J5 | IO0 | — | (60.0, 11.0) | 1:IO0 |  |
| J6 | GND | — | (62.5, 11.0) | 1:GND |  |
| U4 | NS4168 | C910588 | (45.0, 8.0) | 1:AMP_SD, 2:I2S_WS, 3:I2S_BCLK, 4:I2S_DOUT, 5:SPK-, 6:VBAT, 7:GND, 8:SPK+, 9:GND |  |
| C9 | 10uF | C19702 | (40.5, 8.0) | 1:VBAT, 2:GND |  |
| C10 | 100nF | C1525 | (41.8, 8.0) | 1:VBAT, 2:GND |  |
| J2 | S2B-PH-SM4-TB | C295747 | (53.0, 5.5) | 1:SPK+, 2:SPK- | スピーカー JST-PH 2P（下の辺向き） |
| U6 | ICS-43434 | C5656610 | (30.0, 7.0) | 1:MIC_WS, 2:GND, 3:GND, 4:I2S_BCLK, 5:+3V3, 6:MIC_SD | I2S MEMS マイク（下面に音の穴 → 基板の穴 → ケース正面の小穴） |
| R28 | 0 | C17168 | (33.5, 7.0) | 1:I2S_WS, 2:MIC_WS |  |
| C43 | 100nF | C1525 | (26.5, 7.0) | 1:+3V3, 2:GND |  |
| U7 | SHT40-AD1B | C2909890 | (20.0, 2.5) | 1:I2C_SDA, 2:I2C_SCL, 3:+3V3, 4:GND | 温湿度センサー |
| C44 | 100nF | C1525 | (22.5, 2.5) | 1:+3V3, 2:GND |  |
| R9 | 4.7k | C25900 | (24.0, 5.0) | 1:+3V3, 2:I2C_SDA |  |
| R10 | 4.7k | C25900 | (25.2, 5.0) | 1:+3V3, 2:I2C_SCL |  |
| R29 | 510 | C25123 | (5.5, 33.0) | 1:TOUCH_PROX, 2:PROX_E |  |
| R30 | 510 | C25123 | (17.0, 12.0) | 1:TOUCH_BTN, 2:BTN_E |  |
| D1 | RED | C3646938 | (23.0, 41.0) | 1:GND, 2:LED_R_A | XL-3216SURC-FB（リバースマウント 赤） |
| D2 | GREEN | C3646940 | (47.0, 41.0) | 1:GND, 2:LED_G_A | XL-3216SYGC-FB（リバースマウント 黄緑） |
| R7 | 330 | C25104 | (19.0, 42.0) | 1:LED_R, 2:LED_R_A |  |
| R8 | 330 | C25104 | (50.5, 41.0) | 1:LED_G, 2:LED_G_A |  |

### BOM（JLC 実装用、同じ部品をまとめたもの）

| Comment | Designator | Footprint | LCSC Part # | Qty | Note |
|---|---|---|---|---|---|
| S2B-PH-SM4-TB | J1 | JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal | C295747 | 1 | 電池 JST-PH 2P（下の辺向き） |
| AO3401A | Q1 | SOT-23 | C15127 | 1 | 逆接続保護・USB 優先の P-MOSFET |
| 10k | R1,R23,R3,R4 | R_0402_1005Metric | C25744 | 4 |  |
| B5819W | D3 | D_SOD-123 | C8598 | 1 | USB 5V → VBAT（ショットキー） |
| 22uF | C1,C3,C40,C41,C42 | C_0805_2012Metric | C45783 | 5 |  |
| ME6211C33M5G-N | U2 | SOT-23-5 | C82942 | 1 | LDO 3.3V 500mA |
| 1uF | C2,C7 | C_0402_1005Metric | C52923 | 2 |  |
| GT-USB-7051A | J4 | USB_C_Receptacle_G-Switch_GT-USB-7051x | C2843970 | 1 | USB-C 縦型（裏から差す） |
| 5.1k | R2,R17 | R_0402_1005Metric | C25905 | 2 |  |
| 1M | R5,R6 | R_0402_1005Metric | C26083 | 2 |  |
| 100nF | C8,C6,C10,C43,C44 | C_0402_1005Metric | C1525 | 5 |  |
| AO3401A | Q2 | SOT-23 | C15127 | 1 | RYRR30D 電源スイッチ |
| 100k | R20,R21 | R_0402_1005Metric | C25741 | 2 |  |
| 2N7002 | Q3 | SOT-23 | C8545 | 1 |  |
| MT3608 | U5 | SOT-23-6 | C84817 | 1 | 昇圧 5.1V |
| 10uH | L1 | L_Changjiang_FNR5040S | C167967 | 1 | FNR5040S100MT |
| B5819W | D4 | D_SOD-123 | C8598 | 1 |  |
| 75k | R22 | R_0402_1005Metric | C25798 | 1 |  |
| 53261-0671 | J3 | Molex_PicoBlade_53261-0671_1x06-1MP_P1.25mm_Horizontal | C17393620 | 1 | RYRR30D（PicoBlade 6P） |
| 1k | R24,R25,R26,R27 | R_0402_1005Metric | C11702 | 4 |  |
| ESP32-S3-WROOM-1-N16R2 | U1 | ESP32-S3-WROOM-1 | C2913205 | 1 | Wi-Fi、16MB フラッシュ + 2MB PSRAM |
| 10uF | C5,C9 | C_0603_1608Metric | C19702 | 2 |  |
| NS4168 | U4 | HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm | C910588 | 1 |  |
| S2B-PH-SM4-TB | J2 | JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal | C295747 | 1 | スピーカー JST-PH 2P（下の辺向き） |
| ICS-43434 | U6 | InvenSense_ICS-43434-6_3.5x2.65mm | C5656610 | 1 | I2S MEMS マイク（下面に音の穴 → 基板の穴 → ケース正面の小穴） |
| 0 | R28 | R_0402_1005Metric | C17168 | 1 |  |
| SHT40-AD1B | U7 | Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad | C2909890 | 1 | 温湿度センサー |
| 4.7k | R9,R10 | R_0402_1005Metric | C25900 | 2 |  |
| 510 | R29,R30 | R_0402_1005Metric | C25123 | 2 |  |
| RED | D1 | LED_1206_3216Metric_ReverseMount_Hole1.8x2.4mm | C3646938 | 1 | XL-3216SURC-FB（リバースマウント 赤） |
| GREEN | D2 | LED_1206_3216Metric_ReverseMount_Hole1.8x2.4mm | C3646940 | 1 | XL-3216SYGC-FB（リバースマウント 黄緑） |
| 330 | R7,R8 | R_0402_1005Metric | C25104 | 2 |  |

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

## 4. 部品・購入リスト（基板とケース以外）

| もの | 品名 | 状態 |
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

## 5. 費用の目安

| 項目 | 目安 |
|---|---|
| ケース（JLC3DP、MJF PA12 グレー） | 約 $23 |
| 基板（5 枚・部品実装込み） | 1 枚 約 2,600〜3,000 円（拡張部品の追加料金込み、要カート確認） |
| 発注 | JLCPCB と JLC3DP はまとめて発注・同梱（カートで確認） |

## 6. 画像生成 AI 用のプロンプト

添付するとよい画像：`img/pv_ext.png`（外観）・`img/pv_section.png`（横から）・`img/a4_actual_size.png`（寸法）。

### 共通の説明（最初に貼る）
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

