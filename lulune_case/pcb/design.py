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

J1_POS, J1_ROT = (5.0, 3.65), 0
J9_POS, J9_ROT = (8.95, 3.4), 270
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
L_1N = "C1523"


def R(ref, val, a, b, pos, rot=0, lcsc="", fp=R0402):
    part(ref, val, fp, lcsc, {"1": a, "2": b}, pos, rot, "R")


def C(ref, val, a, b, pos, rot=0, lcsc="", fp=C0402, dnp=False, note=""):
    part(ref, val, fp, lcsc, {"1": a, "2": b}, pos, rot, "C", dnp, note)


def TP(ref, net, pos, size="1.5x1.5"):
    part(ref, net, f"TestPoint:TestPoint_Pad_{size}mm", "", {"1": net}, pos, 0, "TP")


# =====================================================================
# 電源：電池（単3×3）→ 逆接続保護 → VBAT。VBAT → 昇降圧 3.3V / PN7161 / アンプ
# =====================================================================
# 電池ボックスのバラ線をそのままネジで締める端子台（2.54mm 2P、18〜26AWG、裏面に THT 実装）
part("J1", "KF128-2.54-2P", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MPT-0,5-2-2.54_1x02_P2.54mm_Horizontal",
     "C474920", {"1": "BAT_IN", "2": "GND"}, J1_POS, J1_ROT, [("1", "BAT+"), ("2", "BAT-")],
     note="ネジ止め端子台（電池 + / −）")
part("Q1", "AO3401A", "Package_TO_SOT_SMD:SOT-23", "C15127",
     {"1": "GND", "2": "VBAT", "3": "BAT_IN"}, (13.0, 7.4), 90,
     [("1", "G"), ("2", "S"), ("3", "D")], note="逆接続保護 P-MOSFET")
C("C1", "22uF", "VBAT", "GND", (2.6, 9.2), 90, L_22U_0805, C0805)

part("U2", "TPS63802DLAR", "lulune:TI_VSON-HR-10_DLA0010A", "C2845237",
     {"1": "VBAT", "2": "GND", "3": "GND", "4": "FB", "5": "", "6": "+3V3",
      "7": "SW2", "8": "GND", "9": "SW1", "10": "VBAT"}, (6.2, 15.4), 0,
     [("10", "VIN"), ("1", "EN"), ("2", "MODE"), ("9", "L1"), ("7", "L2"),
      ("6", "VOUT"), ("4", "FB"), ("5", "PG"), ("3", "AGND"), ("8", "GND")],
     note="昇降圧 3.3V（2A）")
part("L1", "0.47uH", "Inductor_SMD:L_Murata_DFE201610P", "C668312",
     {"1": "SW1", "2": "SW2"}, (9.6, 15.4), 90, "L", note="DFE201612E-R47M")
C("C2", "10uF", "VBAT", "GND", (3.0, 15.4), 90, L_10U_0603, C0603)
C("C3", "22uF", "+3V3", "GND", (4.4, 19.6), 0, L_22U_0805, C0805)
C("C4", "22uF", "+3V3", "GND", (8.4, 19.6), 0, L_22U_0805, C0805)
R("R1", "510k", "+3V3", "FB", (12.4, 17.4), 90, "C11616")   # Vout = 0.5 × (1 + 510/91) = 3.30 V
R("R2", "91k", "FB", "GND", (12.4, 14.6), 90, "C4147")

# =====================================================================
# ESP32-WROOM-32D-N16（裏面、アンテナを基板の下端へ）
# =====================================================================
esp = {"1": "GND", "2": "+3V3", "3": "EN", "6": "VBAT_ADC",
       "10": "I2S_LRCK", "11": "I2S_BCLK", "12": "I2S_DIN", "13": "AMP_SD",
       "15": "GND", "16": "LED_R", "25": "IO0", "26": "NFC_IRQ", "27": "NFC_VEN",
       "28": "NFC_DWL", "30": "LED_G", "33": "I2C_SDA", "34": "RXD0", "35": "TXD0",
       "36": "I2C_SCL", "38": "GND", "39": "GND"}
esp_names = {"1": "GND", "2": "3V3", "3": "EN", "4": "SENSOR_VP", "5": "SENSOR_VN", "6": "IO34",
             "7": "IO35", "8": "IO32", "9": "IO33", "10": "IO25", "11": "IO26", "12": "IO27",
             "13": "IO14", "14": "IO12", "15": "GND", "16": "IO13", "17": "SD2", "18": "SD3",
             "19": "CMD", "20": "CLK", "21": "SD0", "22": "SD1", "23": "IO15", "24": "IO2",
             "25": "IO0", "26": "IO4", "27": "IO16", "28": "IO17", "29": "IO5", "30": "IO18",
             "31": "IO19", "32": "NC", "33": "IO21", "34": "RXD0", "35": "TXD0", "36": "IO22",
             "37": "IO23", "38": "GND", "39": "GND_PAD"}
for k in esp_names:
    esp.setdefault(k, "")
part("U1", "ESP32-WROOM-32D-N16", "RF_Module:ESP32-WROOM-32D", "C529578", esp,
     (24.5, 15.74), 180, [(k, v) for k, v in esp_names.items()])
C("C5", "10uF", "+3V3", "GND", (13.9, 13.2), 90, L_10U_0603, C0603)
C("C6", "100nF", "+3V3", "GND", (13.9, 10.5), 90, L_100N)
R("R3", "10k", "+3V3", "EN", (11.0, 12.4), 0, L_10K)
C("C7", "1uF", "EN", "GND", (11.0, 11.2), 0, L_1U)
R("R4", "10k", "+3V3", "IO0", (33.2, 29.0), 0, L_10K)
# 書き込み用パッド（UART）：USB-シリアル変換を外付け
for i, (ref, net) in enumerate((("J3", "+3V3"), ("J4", "GND"), ("J5", "TXD0"), ("J6", "RXD0"),
                                ("J7", "EN"), ("J8", "IO0"))):
    TP(ref, net, (16.8 + 2.6 * i, 29.0))

# 電池電圧の測定（1M / 1M、IO34）
R("R5", "1M", "VBAT", "VBAT_ADC", (12.4, 22.0), 90, L_1M)
R("R6", "1M", "VBAT_ADC", "GND", (13.6, 19.6), 90, L_1M)
C("C8", "100nF", "VBAT_ADC", "GND", (12.4, 19.6), 90, L_100N)

# =====================================================================
# 音声：MAX98357A（I2S、ゲイン 12dB、VDD = VBAT）→ スピーカー 8Ω
# =====================================================================
part("U4", "MAX98357AETE+T", "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm", "C910544",
     {"1": "I2S_DIN", "2": "GND", "3": "GND", "4": "AMP_SD", "5": "", "6": "", "7": "VBAT", "8": "VBAT",
      "9": "SPK+", "10": "SPK-", "11": "GND", "12": "", "13": "", "14": "I2S_LRCK", "15": "GND",
      "16": "I2S_BCLK", "17": "GND"}, (7.6, 9.5), 0,
     [("1", "DIN"), ("16", "BCLK"), ("14", "LRCLK"), ("4", "SD_MODE"), ("2", "GAIN_SLOT"),
      ("7", "VDD"), ("8", "VDD"), ("9", "OUTP"), ("10", "OUTN"), ("3", "GND"), ("11", "GND"),
      ("15", "GND"), ("17", "EP"), ("5", "NC"), ("6", "NC"), ("12", "NC"), ("13", "NC")])
C("C9", "10uF", "VBAT", "GND", (4.4, 11.0), 90, L_10U_0603, C0603)
C("C10", "100nF", "VBAT", "GND", (4.4, 8.6), 90, L_100N)
# スピーカー：2.54mm 2P オスピンヘッダ（裏面に THT 実装、ジャンパ線のメスで差し込み）
part("J9", "PZ254V-11-02P", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", "C492401",
     {"1": "SPK+", "2": "SPK-"}, J9_POS, J9_ROT, [("1", "SPK+"), ("2", "SPK-")], note="2.54mm 1x2 オスヘッダ")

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
POWER_NETS = {"VBAT", "BAT_IN", "+3V3", "GND", "SW1", "SW2", "TVDD", "TX1", "TX2", "EMC1", "EMC2",
              "MATCH1", "MATCH2", "ANT1", "ANT2", "SPK+", "SPK-", "VDDD"}
