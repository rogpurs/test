"""Lulune 基板の回路（ネットリスト）と部品配置 ― 回路図と基板の両方をここから生成する

座標は「表から見た図」（ケースの DXF と同じ）：X 右、Y 上、原点＝基板の左下、単位 mm。
部品はすべて裏面（B.Cu）。表面は NFC アンテナの銅パターンだけ。
"""

BOARD_W, BOARD_H, BOARD_R = 49.0, 81.5, 2.0

# ---- NFC アンテナ（表面のコイル）
ANT_X0, ANT_X1, ANT_Y0, ANT_Y1 = 2.0, 47.0, 35.0, 80.0
ANT_TURNS, ANT_W, ANT_PITCH = 3, 0.5, 1.0
ANT_FEED_A_X = 40.0      # 外側の端（表面のまま下へ）
ANT_FEED_B_X = 42.5      # 内側の端（ビア → 裏面で外へ）
ANT_FEED_Y = 33.6        # 給電点（部品の帯の上端）

# ---- 左下の部品の位置（表から見た図、mm, 回転）
J1_POS, J1_ROT = (7.4, 5.2), 0          # JST-PH 4P（差し口は基板の下端向き）
J2_POS, J2_ROT = (6.6, 13.6), 0         # USB-C 縦型
R2_POS, R2_ROT = (12.2, 11.4), 90
R17_POS, R17_ROT = (12.2, 13.4), 90
C6_POS, C6_ROT = (14.5, 7.7), 90
C5_POS, C5_ROT = (14.5, 15.6), 90
R3_POS, R3_ROT = (14.5, 11.5), 90
C7_POS, C7_ROT = (14.5, 9.6), 90
R5_POS, R5_ROT = (13.2, 12.0), 90
R6_POS, R6_ROT = (13.2, 14.4), 90
C8_POS, C8_ROT = (12.2, 15.4), 90
U4_POS, U4_ROT = (5.0, 20.6), 90       # NS4168
C9_POS, C9_ROT = (1.4, 21.0), 90
C10_POS, C10_ROT = (9.2, 20.6), 90
Q1_POS, Q1_ROT = (12.5, 19.4), 0
R1_POS, R1_ROT = (12.5, 21.8), 0
D3_POS, D3_ROT = (12.4, 24.2), 0
U2_POS, U2_ROT = (7.6, 26.2), 0         # LDO
C1_POS, C1_ROT = (3.0, 26.2), 90
C2_POS, C2_ROT = (10.4, 27.2), 90
C3_POS, C3_ROT = (7.6, 29.0), 0
LED_Y = ANT_Y0 - 4.5     # LED（ケースの LED_S_BELOW_ANT と同じ）

# ---- ESP32 のアンテナの禁止域（両面とも銅なし）
ESP_KEEPOUT = (14.0, 35.0, 0.0, 6.8)

# 部品の定義
#   ref, value, footprint(lib:name), LCSC, {pad: net}, (X, Y), rot(deg, 表から見た向き), sym
#   sym = 回路図のシンボル。"RC2"/"L2"/"TP" は2端子・1端子、IC は (pin, name) のリスト
P = []


def part(ref, value, fp, lcsc, pins, pos, rot=0, sym=None, dnp=False, note=""):
    P.append(dict(ref=ref, value=value, fp=fp, lcsc=lcsc, pins=pins, pos=pos, rot=rot,
                  sym=sym, dnp=dnp, note=note))


R0402 = "Resistor_SMD:R_0402_1005Metric"
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"

# LCSC（確認済みの基本部品・IC）
L_100N, L_1U, L_10U_0603, L_22U_0805 = "C1525", "C52923", "C19702", "C45783"
L_10K, L_100K, L_1M, L_4K7, L_2K2, L_1K = "C25744", "C25741", "C26083", "C25900", "C25879", "C11702"
L_10P = "C32949"
L_5K1 = "C25905"
L_1N = "C1523"


def R(ref, val, a, b, pos, rot=0, lcsc="", fp=R0402):
    part(ref, val, fp, lcsc, {"1": a, "2": b}, pos, rot, "R")


def C(ref, val, a, b, pos, rot=0, lcsc="", fp=C0402, dnp=False, note=""):
    part(ref, val, fp, lcsc, {"1": a, "2": b}, pos, rot, "C", dnp, note)


def TP(ref, net, pos, size="1.5x1.5"):
    part(ref, net, f"TestPoint:TestPoint_Pad_{size}mm", "", {"1": net}, pos, 0, "TP")


# =====================================================================
# 電源：電池（単3×3）または USB-C の 5V → VBAT → LDO 3.3V / PN7161 / アンプ
#   電池は逆接続保護の P-MOSFET（Q1）。USB をつなぐと Q1 のゲートが上がって電池側を切る
#   （電池への逆流なし）。USB の 5V はショットキー D3 で VBAT へ
# =====================================================================
# 電池＋スピーカーの 4 ピン JST-PH（横向き・表面実装）。線付きケーブルを差して WAGO でつなぐ
part("J1", "S4B-PH-SM4-TB", "Connector_JST:JST_PH_S4B-PH-SM4-TB_1x04-1MP_P2.00mm_Horizontal",
     "C265102", {"1": "BAT_IN", "2": "GND", "3": "SPK+", "4": "SPK-", "MP": ""}, J1_POS, J1_ROT,
     [("1", "BAT+"), ("2", "BAT-"), ("3", "SPK+"), ("4", "SPK-")], note="JST-PH 4P（電池 +/−、スピーカー +/−）")
part("Q1", "AO3401A", "Package_TO_SOT_SMD:SOT-23", "C15127",
     {"1": "VBUS", "2": "VBAT", "3": "BAT_IN"}, Q1_POS, Q1_ROT,
     [("1", "G"), ("2", "S"), ("3", "D")], note="逆接続保護・USB 優先の P-MOSFET")
R("R1", "10k", "VBUS", "GND", R1_POS, R1_ROT, L_10K)
part("D3", "B5819W", "Diode_SMD:D_SOD-123", "C8598", {"1": "VBAT", "2": "VBUS"}, D3_POS, D3_ROT,
     [("1", "K"), ("2", "A")], note="USB 5V → VBAT（ショットキー）")
C("C1", "22uF", "VBAT", "GND", C1_POS, C1_ROT, L_22U_0805, C0805)
part("U2", "ME6211C33M5G-N", "Package_TO_SOT_SMD:SOT-23-5", "C82942",
     {"1": "VBAT", "2": "GND", "3": "VBAT", "4": "", "5": "+3V3"}, U2_POS, U2_ROT,
     [("1", "VIN"), ("3", "CE"), ("2", "GND"), ("5", "VOUT"), ("4", "NC")], note="LDO 3.3V 500mA")
C("C2", "1uF", "VBAT", "GND", C2_POS, C2_ROT, L_1U)
C("C3", "22uF", "+3V3", "GND", C3_POS, C3_ROT, L_22U_0805, C0805)

# USB-C（縦向き＝裏から差す）。ESP32-S3 の USB に直結（書き込み・ログ）
part("J2", "GT-USB-7051A", "Connector_USB:USB_C_Receptacle_G-Switch_GT-USB-7051x", "C2843970",
     {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "S1": "GND",
      "A4": "VBUS", "B4": "VBUS", "A9": "VBUS", "B9": "VBUS",
      "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN",
      "A8": "", "B8": ""}, J2_POS, J2_ROT,
     [("A4", "VBUS"), ("A5", "CC1"), ("B5", "CC2"), ("A6", "D+"), ("A7", "D-"), ("A1", "GND"), ("S1", "SHIELD")],
     note="USB-C 縦型（裏から差す）")
R("R2", "5.1k", "CC1", "GND", R2_POS, R2_ROT, L_5K1)
R("R17", "5.1k", "CC2", "GND", R17_POS, R17_ROT, L_5K1)

# =====================================================================
# ESP32-S3-WROOM-1-N16R2（裏面、アンテナを基板の下端へ。USB 内蔵）
# =====================================================================
esp_names = {"1": "GND", "2": "3V3", "3": "EN", "4": "IO4", "5": "IO5", "6": "IO6", "7": "IO7",
             "8": "IO15", "9": "IO16", "10": "IO17", "11": "IO18", "12": "IO8", "13": "IO19/D-",
             "14": "IO20/D+", "15": "IO3", "16": "IO46", "17": "IO9", "18": "IO10", "19": "IO11",
             "20": "IO12", "21": "IO13", "22": "IO14", "23": "IO21", "24": "IO47", "25": "IO48",
             "26": "IO45", "27": "IO0", "28": "IO35", "29": "IO36", "30": "IO37", "31": "IO38",
             "32": "IO39", "33": "IO40", "34": "IO41", "35": "IO42", "36": "RXD0", "37": "TXD0",
             "38": "IO2", "39": "IO1", "40": "GND", "41": "GND_PAD"}
esp = {"1": "GND", "2": "+3V3", "3": "EN", "4": "VBAT_ADC",
       "8": "AMP_SD", "9": "I2S_LRCK", "10": "I2S_BCLK", "11": "I2S_DIN",
       "13": "USB_DN", "14": "USB_DP", "17": "LED_R", "25": "LED_G", "27": "IO0",
       "33": "NFC_DWL", "34": "NFC_VEN", "35": "NFC_IRQ", "38": "I2C_SDA", "39": "I2C_SCL",
       "40": "GND", "41": "GND"}
for k in esp_names:
    esp.setdefault(k, "")
part("U1", "ESP32-S3-WROOM-1-N16R2", "RF_Module:ESP32-S3-WROOM-1", "C2913205", esp,
     (24.5, 12.25), 180, [(k, v) for k, v in esp_names.items()], note="16MB フラッシュ + 2MB PSRAM")
C("C5", "10uF", "+3V3", "GND", C5_POS, C5_ROT, L_10U_0603, C0603)
C("C6", "100nF", "+3V3", "GND", C6_POS, C6_ROT, L_100N)
R("R3", "10k", "+3V3", "EN", R3_POS, R3_ROT, L_10K)
C("C7", "1uF", "EN", "GND", C7_POS, C7_ROT, L_1U)
R("R4", "10k", "+3V3", "IO0", (33.2, 29.0), 0, L_10K)
# 書き込みモードに入れないときの非常用：IO0 と GND のパッドをピンセットでつないで USB を差す
TP("J3", "IO0", (29.6, 29.0))
TP("J4", "GND", (27.0, 29.0))

# 電池電圧の測定（1M / 1M、IO4 = ADC1_CH3）
R("R5", "1M", "VBAT", "VBAT_ADC", R5_POS, R5_ROT, L_1M)
R("R6", "1M", "VBAT_ADC", "GND", R6_POS, R6_ROT, L_1M)
C("C8", "100nF", "VBAT_ADC", "GND", C8_POS, C8_ROT, L_100N)

# =====================================================================
# 音声：NS4168（I2S D 級アンプ、VDD = VBAT）→ スピーカー 8Ω
#   CTRL（AMP_SD）：0V＝停止、3.3V＝右チャンネル（ファームはモノラルを左右に出す）
# =====================================================================
part("U4", "NS4168", "Package_SO:HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm", "C910588",
     {"1": "AMP_SD", "2": "I2S_LRCK", "3": "I2S_BCLK", "4": "I2S_DIN", "5": "SPK-",
      "6": "VBAT", "7": "GND", "8": "SPK+", "9": "GND"}, U4_POS, U4_ROT,
     [("1", "CTRL"), ("2", "LRCLK"), ("3", "BCLK"), ("4", "SDATA"), ("6", "VDD"),
      ("8", "VOP"), ("5", "VON"), ("7", "GND"), ("9", "EP")])
C("C9", "10uF", "VBAT", "GND", C9_POS, C9_ROT, L_10U_0603, C0603)
C("C10", "100nF", "VBAT", "GND", C10_POS, C10_ROT, L_100N)

# =====================================================================
# LED（裏面リバースマウント、基板の φ2 穴から表へ光る）
# =====================================================================
part("D1", "RED", "LED_SMD:LED_1206_3216Metric_ReverseMount_Hole1.8x2.4mm", "C3646938",
     {"1": "GND", "2": "LED_R_A"}, (12.5, LED_Y), 0, "LED", note="XL-3216SURC-FB（リバースマウント 赤）")
part("D2", "GREEN", "LED_SMD:LED_1206_3216Metric_ReverseMount_Hole1.8x2.4mm", "C3646940",
     {"1": "GND", "2": "LED_G_A"}, (36.5, LED_Y), 0, "LED", note="XL-3216SYGC-FB（リバースマウント 黄緑）")
R("R7", "330", "LED_R", "LED_R_A", (12.5, LED_Y + 2.4), 0, "C25104")
R("R8", "330", "LED_G", "LED_G_A", (36.5, LED_Y + 2.4), 0, "C25104")

# =====================================================================
# NFC：PN7161（I2C アドレス 0x28）
# =====================================================================
pn = {"1": "GND", "2": "NFC_DWL", "3": "GND", "4": "GND", "5": "I2C_SDA", "6": "+3V3",
      "7": "I2C_SCL", "8": "NFC_IRQ", "9": "GND", "10": "NFC_VEN", "11": "", "12": "VBAT",
      "13": "VBAT", "14": "TVDD", "15": "RXN", "16": "RXP", "17": "VMID", "18": "TVDD",
      "19": "TX2", "20": "GND", "21": "TX1", "22": "TVDD", "23": "", "24": "", "25": "",
      "26": "VDDD", "27": "VDDD", "28": "VBAT", "29": "XTAL2", "30": "XTAL1", "31": "VDDD",
      "32": "", "33": "", "34": "", "35": "", "36": "", "37": "", "38": "", "39": "GND",
      "40": "", "41": "GND"}
pn_names = {"1": "I2C_ADR0", "2": "DWL_REQ", "3": "I2C_ADR1", "4": "VSS(PAD)", "5": "I2C_SDA",
            "6": "VDD(PAD)", "7": "I2C_SCL", "8": "IRQ", "9": "VSS(A)", "10": "VEN", "11": "i.c.",
            "12": "VBAT2", "13": "VDD(UP)", "14": "VDD(TX)", "15": "RXN", "16": "RXP",
            "17": "VDD(VMID)", "18": "TVDD_IN", "19": "TX2", "20": "VSS(TX)", "21": "TX1",
            "22": "TVDD_IN2", "23": "ANT1", "24": "ANT2", "25": "VDD(HF)", "26": "VDD(A)", "27": "VDD",
            "28": "VBAT", "29": "XTAL2", "30": "NFC_CLK_XTAL1", "31": "VDD(D)", "32": "n.c.",
            "33": "n.c.", "34": "n.c.", "35": "n.c.", "36": "n.c.", "37": "DCDC_EN", "38": "i.c.",
            "39": "WKUP_REQ", "40": "CLK_REQ", "41": "VSS"}
part("U3", "PN7161A1HN/C100Y", "Package_DFN_QFN:HVQFN-40-1EP_6x6mm_P0.5mm_EP4.1x4.1mm", "C3303785",
     pn, (41.5, 10.0), 180, [(k, v) for k, v in pn_names.items()])
part("Y1", "27.12MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "C29975",
     {"1": "XTAL1", "2": "GND", "3": "XTAL2", "4": "GND"}, (45.6, 3.4), 90,
     [("1", "1"), ("3", "2"), ("2", "GND"), ("4", "GND")], note="X32252712MMB4SI CL=10pF ±10ppm")
C("C11", "10pF", "XTAL1", "GND", (42.6, 4.6), 0, L_10P)
C("C12", "10pF", "XTAL2", "GND", (42.6, 2.4), 0, L_10P)
# 電源のパスコン（NXP 参考回路どおり）
C("C13", "10uF", "VBAT", "GND", (38.1, 21.0), 90, L_10U_0603, C0603)      # VBAT / VBAT2
C("C14", "100nF", "VBAT", "GND", (46.2, 8.75), 180, L_100N)
C("C15", "10uF", "VBAT", "GND", (38.1, 17.9), 90, L_10U_0603, C0603)     # VDD(UP)
C("C16", "100nF", "VBAT", "GND", (39.3, 16.0), 90, L_100N)
C("C17", "10uF", "TVDD", "GND", (46.65, 12.75), 180, L_10U_0603, C0603)      # VDD(TX)
C("C18", "100nF", "TVDD", "GND", (40.3, 16.0), 90, L_100N)
C("C19", "10uF", "VDDD", "GND", (46.65, 10.95), 180, L_10U_0603, C0603)       # VDD / VDD(A) / VDD(D)
C("C20", "100nF", "VDDD", "GND", (46.2, 9.75), 180, L_100N)
C("C21", "1uF", "+3V3", "GND", (39.4, 4.6), 0, L_1U)                     # VDD(PAD)
C("C22", "100nF", "+3V3", "GND", (39.4, 5.6), 0, L_100N)
C("C23", "100nF", "VMID", "GND", (43.0, 16.0), 90, L_100N)               # VDD(VMID)
# 制御線
R("R9", "4.7k", "+3V3", "I2C_SDA", (36.8, 3.6), 0, L_4K7)
R("R10", "4.7k", "+3V3", "I2C_SCL", (36.8, 2.6), 0, L_4K7)
R("R11", "100k", "NFC_VEN", "GND", (36.8, 5.6), 0, L_100K)
R("R12", "10k", "NFC_DWL", "GND", (36.8, 4.6), 0, L_10K)

# ---- アンテナ整合（差動・対称）。TX → EMC フィルタ(L0, C0) → 直列 C1 → 並列 C2 → ダンピング R → コイル
# 値はコイル 1.0µH・目標 20Ω の計算値。実機で VNA を当てて C1b / C2b で微調整する
# 並べ方：EMC 側の足を縦 1 列（x=e）、MATCH 側の足をその右の縦 1 列（x=m）にそろえ、縦線 1 本ずつでつながるようにする
#   段 0: L0（TX → EMC）
#   段 1: C0（EMC-GND、左）  C2a（MATCH-GND、右）
#   段 2: C1a（EMC-MATCH）   段 3: C1b（EMC-MATCH、調整用）
#   段 4: Rrx（EMC→RXA、左） C2b（MATCH-GND、右、調整用）
#   段 5: Crx（RXA→RX、左）  段 6: Rd（MATCH→ANT、0603）
for side, (tx, rx, e) in {"1": ("TX1", "RXN", 46.0), "2": ("TX2", "RXP", 41.0)}.items():
    emc, mt, an = f"EMC{side}", f"MATCH{side}", f"ANT{side}"
    s = 1 if side == "1" else 2
    m = e + 0.96
    y0, y1, y2, y3, y4, y5, y6 = 19.0, 20.2, 21.2, 22.2, 23.2, 24.2, 25.6
    if s == 1:   # TX1 は U3 の右側から上がってくるので、L0 の TX 側を左に
        lpos, lrot = (e - 0.79, y0), 180
    else:
        lpos, lrot = (e + 0.79, y0), 0
    part(f"L{1 + s}", "160nH", "Inductor_SMD:L_0603_1608Metric", "C437367",
         {"1": tx, "2": emc}, lpos, lrot, "L", note="LQW18CNR16J00D (1A)")
    C(f"C{23 + s}", "330pF", emc, "GND", (e - 0.48, y1), 0, "C76965", note="C0G ±5%")
    C(f"C{29 + s}", "180pF", mt, "GND", (m + 0.48, y1), 180, "C97862", note="C0G ±5%")
    C(f"C{25 + s}", "68pF", emc, mt, (e + 0.48, y2), 180, "C694156", note="C0G ±5%")
    C(f"C{27 + s}", "10pF", emc, mt, (e + 0.48, y3), 180, L_10P, note="C0G 調整用")
    R(f"R{14 + s}", "2.2k", emc, f"RXA{side}", (e - 0.51, y4), 0, L_2K2)
    C(f"C{31 + s}", "10pF", mt, "GND", (m + 0.48, y4), 180, L_10P, note="C0G 調整用")
    C(f"C{33 + s}", "1nF", f"RXA{side}", rx, (e - 1.50, y5), 0, L_1N)
    R(f"R{12 + s}", "1.5", mt, an, (m - 0.83, y6), 0, "C365463", R0603)

# 給電点（コイルの両端）を部品として扱わず、配線で直接つなぐ（ANT1=外側 / ANT2=内側）
ANT_NETS = ("ANT2", "ANT1")    # (外側の端=FEED_A, 内側の端=FEED_B)

# 太い配線にするネット
SILK_TEXT = [("B+", 10.4, 10.55), ("B-", 8.4, 10.55), ("S+", 6.4, 10.55), ("S-", 4.4, 10.55)]
POWER_NETS = {"VBUS", "VBAT", "BAT_IN", "+3V3", "GND", "SW1", "SW2", "TVDD", "TX1", "TX2", "EMC1", "EMC2",
              "MATCH1", "MATCH2", "ANT1", "ANT2", "SPK+", "SPK-", "VDDD"}
