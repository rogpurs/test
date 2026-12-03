"""
Lulune 屋外NFCリーダー ケース（パラメトリック / CadQuery）

方式: 案A「上フック掛け + 下からいたずら防止ねじ1本（スイング式）」
形状: 案C「上半分（アンテナ部）だけ18°傾斜 + 下半分は垂直」、単3×3

座標系（全パーツ共通・組み立て状態）
  X : 左右（正面から見て右が +X）、0 = 中心
  Y : 壁からの距離。0 = 台座の裏面（VHBテープ面）、金属面は Y = -VHB_T
  Z : 高さ。0 = 本体の底面

実行:  python lulune_case.py      → out/ に STL / STEP / DXF / SVG を出力
"""
import math
import os

import cadquery as cq

# =====================================================================
# 1. パラメータ（ここだけ触れば寸法が変わる）
# =====================================================================

# --- 設置スペース（郵便受け正面の空き） ※未確定：実測値に置き換える ---
SPACE_W = 90.0
SPACE_H = 160.0

# --- 金属面・台座 ---
VHB_T = 1.1            # 3M VHB 5952 = 1.1mm
BASE_T = 3.0           # 台座の板厚（アンテナ距離の一部）
ANT_TO_METAL = 12.0    # PCB裏面(アンテナ上端) ～ 金属面 の最短距離 [10..15]

# --- 本体外形 ---
BODY_W = 55.0          # 横幅
TILT_DEG = 18.0        # 正面の上向き角度
WALL = 2.0             # 側面・天面・底面の肉厚
WALL_FRONT = 2.0       # 正面の肉厚（ステッカー凹み部で 2.0-0.5 = 1.5mm 均一）
STICKER_DEPTH = 0.5    # ステッカー凹み
HOOD_H = 5.0           # 正面上端から天面までの高さ（ひさし部）
HOOD_OVER = 3.0        # ひさしの張り出し
HOOD_EDGE = 2.0        # ひさし先端の厚み（天面は前へ下がる＝雨を前に流す）
SKIRT_GAP = 0.6        # 本体スカート後端と台座裏面の距離（金属に触れない）
FIT_CLR = 0.4          # はめ合いすき間（MJF 0.3..0.4）
FILLET_OUT = 1.2       # 側面形状の角R（≥R1）
FILLET_SIDE = 1.0      # 側面まわりの角R
CREASE_R = 12.0        # 斜面と垂直面の折れ目のR（なめらかに曲げる）

# --- PCB ---
PCB_W = 49.0           # アンテナ基板（前）。メイン基板は後ろに重ねる
PCB_T = 1.6
PCB_R = 2.0
PCB_FRONT_GAP = 1.2    # アンテナ基板表面～正面内壁（表面の部品は高さ0.9mm以下）
PCB_TOP_S = 4.0        # 正面上端から PCB上端までの斜面方向距離
ANT_SIZE = 45.0        # NFCアンテナ（正方形）[45..50]
ANT_MARGIN_TOP = 1.5   # PCB上端～アンテナ上端
PCB_BELOW_ANT = 9.0    # アンテナ下端～基板下端（LED・ESP32アンテナのはみ出し部）
SLOPE_BELOW_PCB = 4.0  # 基板下端から斜面の終わり（折れ目）まで
FERRITE_T = 0.3
ANT_BACK_MAX = 1.5     # アンテナ基板の裏、アンテナより下の帯に置く部品の最大高さ（PN7161 0.85mm）

# --- メイン基板（下の垂直部、電池の前に縦置き。部品は正面側） ---
MAIN_T = 1.6
MAIN_COMP_MAX = 3.5    # 部品の最大高さ（ESP32モジュール 3.1mm）
MAIN_Z0 = 8.0          # 下端
MAIN_TOP_CLR = 1.5     # 上端～斜面の終わり
MAIN_POST_IN = 3.5     # 固定穴の位置（角から）
MAIN_POST_D = 5.4

# ESP32-S3-WROOM-1（PCB裏面、アンテナ側をPCB下端へ）
ESP_W, ESP_L, ESP_ANT_L = 18.0, 25.5, 6.3

# --- 電池ボックス（単3×3 横並び・リード線付き）※型番確定後に実測値へ ---
BAT_L = 58.0           # 縦（Z）
BAT_W = 47.0           # 横（X）
BAT_T = 16.0           # 厚み（Y）
BAT_CLR = 0.4
SPONGE_GAP = 1.8       # 台座～電池ボックス裏（3mm EPDMスポンジを 0.5 凹みに貼り、約2.3mmに圧縮）
SPONGE_RECESS = 0.5
ANT_ABOVE_BAT = -5.0   # アンテナ下端と電池ボックス上端の高さの差（負=重なる。重なるのはボックス端のばね・樹脂部）

# --- 上フック（台座側：腕+立ち上がり / 本体側：垂れ壁） ---
HOOK_W = 34.0
HOOK_SLOT = 4.0
HOOK_RIB_BACK = 0.4    # 垂れ壁と台座表面のすき間（前側に1.4mm逃げ→約8°まで傾けられる）
HOOK_RIB_T = 2.2
HOOK_LIP_T = 2.4
HOOK_LIP_H = 4.5
HOOK_ARM_T = 3.0
HOOK_GAP = 0.6

# --- 合わせ面（座面）とパッキン ---
LEDGE_W = 3.6          # 本体側の座面の幅
LEDGE_D = 3.0          # 上辺の座面の厚み（フックの垂れ壁を支える）
LEDGE_D_SIDE = 1.4     # 左右の座面の厚み（電池の裏に回り込まない）
GASKET_W = 2.0         # φ2.0 シリコンスポンジ紐（台座の溝に入れる。本体を外しても残る）
GASKET_D = 1.4         # 圧縮率 約30%

# --- 下ねじ（いたずら防止 M3 ピン付きトルクス T10 ボタンヘッド × 10mm） ---
BASE_Z0 = 6.0          # 台座の下端 Z
BOSS_W, BOSS_D, BOSS_H = 18.0, 10.0, 8.0
INSERT_D = 4.0         # M3×5.7 熱圧入インサート用下穴
INSERT_L = 6.0
SCREW_CLR = 3.4
PAD_R = 6.0
PAD_H = 5.0            # 本体床のねじ座（ボス下面と 1.0mm すき間）
HEAD_D = 6.6           # ねじ頭ざぐり（ISO7380 M3 頭 φ5.7）
HEAD_RECESS = 2.2

# --- 盗難検知（押し棒 + 長ストロークのマイクロスイッチ Omron D2F 相当） ---
TAMPER_X = 18.0
TAMPER_Z = BASE_Z0 + 5.0
PIN_D = 3.0
PIN_HOLE = 4.2         # 台座の貫通穴（VHBテープにも同位置に穴）
TUBE_ID, TUBE_OD = 3.5, 6.0
PIN_HEAD_D, PIN_HEAD_T = 5.5, 1.5
PIN_RETRACT = 2.0      # 外したときに押し棒が戻れる量
SW_L, SW_ZT, SW_YT = 12.8, 5.8, 6.5   # D2F: 幅×奥行×高さ（プランジャ面が壁側）
SW_FACE_GAP = 7.1      # 台座表面～スイッチ本体のプランジャ面
SW_PRESSED = 0.4       # 押された状態でのプランジャ残り突出（OT中央に来るよう調整）
PIN_VARIANTS = (-0.4, 0.0, 0.4)  # 公差吸収用に長さ違いを3本出力

# --- スピーカー（底面下向き） ---
SPK_X, SPK_Y, SPK_T = 25.0, 15.0, 4.0   # 1525 薄型 8Ω
SPK_XC = -6.0          # スピーカー中心 X（ボス・検知スイッチを避ける）

# --- LED スリット・ステッカー ---
LED_X = 12.0
LED_S_BELOW_ANT = 4.5
SLIT_L, SLIT_W = 34.0, 1.2
LED_WIN_L, LED_WIN_W = 40.0, 6.0      # 裏の窓（PET/拡散フィルム）貼り付け凹み
NFC_STICKER = 47.0
LOGO_STICKER = (40.0, 12.0)   # 下の垂直面

# --- 基板固定（金属なし：上下のスナップ爪 4個 + 左右の受けリブ） ---
TAB_X, TAB_W = 21.5, 5.0      # 上の爪（フック金具の外側）
TAB_X_BOT = 17.0              # 下の爪
M2_INSERT_D, M2_INSERT_L = 3.2, 3.0   # メイン基板固定用 M2 インサート

# =====================================================================
# 2. 派生寸法
# =====================================================================
A = math.radians(TILT_DEG)
sA, cA, tA = math.sin(A), math.cos(A), math.tan(A)

S_ANT_TOP = PCB_TOP_S + ANT_MARGIN_TOP
S_ANT_BOT = S_ANT_TOP + ANT_SIZE
S_PCB_END = S_ANT_BOT + PCB_BELOW_ANT
S_SLOPE_END = S_PCB_END + SLOPE_BELOW_PCB
PCB_L = S_PCB_END - PCB_TOP_S
K_PCB_F = WALL_FRONT + PCB_FRONT_GAP       # PCB表面の深さ（正面外面から法線方向）
K_PCB_B = K_PCB_F + PCB_T                  # PCB裏面の深さ


SW_Y0 = BASE_T + SW_FACE_GAP
SHELF_Z0 = TAMPER_Z + SW_ZT / 2 + 0.6
BAT_Z0 = SHELF_Z0 + 2.0
BAT_Z1 = BAT_Z0 + BAT_L
BAT_Y0 = BASE_T + SPONGE_GAP
FRONT_STOP_Y = BAT_Y0 + BAT_T + BAT_CLR

# 正面上端 F0=(YFT, ZFT) を、アンテナ距離と電池位置から逆算
ZFT = BAT_Z1 + ANT_ABOVE_BAT + S_ANT_BOT * cA + K_PCB_B * sA
YFT = (ANT_TO_METAL - VHB_T) - S_ANT_TOP * sA + K_PCB_B * cA
BODY_H = ZFT + HOOD_H
Y_HOOD = YFT + HOOD_OVER
SB = SKIRT_GAP
Z_SE = ZFT - S_SLOPE_END * cA       # 斜面の終わり（折れ目）の高さ
Y_V = YFT + S_SLOPE_END * sA        # 下の垂直面の Y


def yf(z):
    """正面外面の Y（高さ z）"""
    return YFT + (ZFT - z) * tA if z >= Z_SE else Y_V


def fp(s, k, x=0.0):
    """斜面座標 → 世界座標. s=正面上端から斜面下向き, k=外面から内向き深さ"""
    return (x, YFT + s * sA - k * cA, ZFT - s * cA - k * sA)


_K_TOP = HOOD_EDGE / (Y_HOOD - SB)


def top_out(y):
    return BODY_H - (y - SB) * _K_TOP


def top_in(y):
    return top_out(y) - WALL


BASE_TOP = top_in(BASE_T) - FIT_CLR
BASE_HW = BODY_W / 2 - WALL - FIT_CLR
INNER_HW = BODY_W / 2 - WALL

HOOK_LIP_TOP = BASE_TOP - LEDGE_W - HOOK_GAP
HOOK_Z = HOOK_LIP_TOP - HOOK_LIP_H        # 腕の上面 = 本体垂れ壁が乗る面

PIN_FRONT_Y = SW_Y0 - SW_PRESSED
PIN_LEN = PIN_FRONT_Y + VHB_T            # 金属面（Y=-VHB_T）からヘッド前面まで
TUBE_Y1 = PIN_FRONT_Y - PIN_HEAD_T - PIN_RETRACT

BOSS_Y = BASE_T + BOSS_D / 2
LOGO_Z = Z_SE * 0.55
MAIN_Y0 = FRONT_STOP_Y + 2 + 0.3       # メイン基板の裏面（電池の前止めのすぐ前）
MAIN_Z1 = Z_SE - MAIN_TOP_CLR
GASKET_XC = BASE_HW - 1.8
GASKET_ZC = BASE_TOP - 1.8


# =====================================================================
# 3. ヘルパー
# =====================================================================
def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def prism_yz(pts, x0, x1):
    """YZ平面の多角形を X 方向 [x0,x1] に押し出し"""
    w = (cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0))
    return w.translate((x0, 0, 0))


def rounded_prism_yz(pts, radii, x0, x1):
    """角ごとに半径を指定した角丸多角形（YZ）を X 方向に押し出し"""
    n = len(pts)
    segs = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        r = radii[i]
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        u1, u2 = (v1[0] / l1, v1[1] / l1), (v2[0] / l2, v2[1] / l2)
        ang = math.acos(max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1])))
        d = r / math.tan(ang / 2)
        t1 = (p1[0] + u1[0] * d, p1[1] + u1[1] * d)
        t2 = (p1[0] + u2[0] * d, p1[1] + u2[1] * d)
        bis = (u1[0] + u2[0], u1[1] + u2[1])
        bl = math.hypot(*bis)
        h = r / math.sin(ang / 2)
        c = (p1[0] + bis[0] / bl * h, p1[1] + bis[1] / bl * h)
        mid = (c[0] - bis[0] / bl * r, c[1] - bis[1] / bl * r)
        segs.append((t1, mid, t2))
    wp = cq.Workplane("YZ").moveTo(*segs[0][2])
    for i in range(1, n + 1):
        t1, mid, t2 = segs[i % n]
        wp = wp.lineTo(*t1).threePointArc(mid, t2)
    return wp.close().extrude(x1 - x0).translate((x0, 0, 0))


def face_prism(sk_pts, x0, x1):
    """斜面座標 (s,k) の多角形を X 方向に押し出し"""
    pts = [fp(s, k)[1:] for s, k in sk_pts]
    return prism_yz(pts, x0, x1)


def face_wp(s, k, x=0.0):
    """斜面上の作業平面（法線=外向き、ローカルx=X、ローカルy=斜面下向き）"""
    o = fp(s, k, x)
    return cq.Workplane(cq.Plane(origin=o, xDir=(1, 0, 0), normal=(0, cA, sA)))


def logo_wp(depth):
    """下の垂直面上の作業平面（法線 +Y）"""
    return cq.Workplane(cq.Plane(origin=(0, Y_V - depth, LOGO_Z), xDir=(1, 0, 0), normal=(0, 1, 0)))


def cyl_y(x, z, r, y0, y1):
    return (cq.Workplane("XZ", origin=(0, y0, 0)).center(x, z)
            .circle(r).extrude(-(y1 - y0)))


def cyl_z(x, y, r, z0, z1):
    return cq.Workplane("XY", origin=(0, 0, z0)).center(x, y).circle(r).extrude(z1 - z0)


# =====================================================================
# 4. 台座
# =====================================================================
def make_base():
    plate = (cq.Workplane("XZ", origin=(0, 0, 0))
             .center(0, (BASE_Z0 + BASE_TOP) / 2)
             .rect(2 * BASE_HW, BASE_TOP - BASE_Z0)
             .extrude(-BASE_T)
             .edges("|Y").fillet(3.0))
    try:
        plate = plate.faces(">Y").edges().fillet(0.6)
    except Exception:
        pass

    # 上フック：腕 + 立ち上がり
    arm = box(-HOOK_W / 2, HOOK_W / 2, BASE_T - 0.01, BASE_T + HOOK_SLOT + HOOK_LIP_T,
              HOOK_Z - HOOK_ARM_T, HOOK_Z)
    lip = box(-HOOK_W / 2, HOOK_W / 2, BASE_T + HOOK_SLOT, BASE_T + HOOK_SLOT + HOOK_LIP_T,
              HOOK_Z - 0.01, HOOK_LIP_TOP)
    hook = arm.union(lip)
    try:
        hook = hook.edges("|X").edges(">Z").fillet(0.8)
    except Exception:
        pass
    base = plate.union(hook)

    # 下ボス（M3インサートを下から熱圧入）
    boss = box(-BOSS_W / 2, BOSS_W / 2, BASE_T - 0.01, BASE_T + BOSS_D,
               BASE_Z0, BASE_Z0 + BOSS_H)
    try:
        boss = boss.edges("|Z").edges(">Y").fillet(2.0)
    except Exception:
        pass
    base = base.union(boss)
    base = base.cut(cyl_z(0, BOSS_Y, INSERT_D / 2, BASE_Z0 - 1, BASE_Z0 + INSERT_L))
    base = base.cut(cyl_z(0, BOSS_Y, SCREW_CLR / 2, BASE_Z0, BASE_Z0 + BOSS_H + 1))
    # インサート入口の面取り
    base = base.cut(cq.Workplane("XY", origin=(0, BOSS_Y, BASE_Z0 - 0.01))
                    .circle(INSERT_D / 2 + 0.5).workplane(offset=0.5)
                    .circle(INSERT_D / 2).loft())

    # 盗難検知 押し棒の貫通穴
    base = base.cut(cyl_y(TAMPER_X, TAMPER_Z, PIN_HOLE / 2, -1, BASE_T + 1))

    # パッキン溝（上辺 + 左右、下は開放＝水抜き）
    gxc, gzc = GASKET_XC, GASKET_ZC
    gy0, gy1 = BASE_T - GASKET_D, BASE_T + 1
    base = base.cut(box(-gxc - GASKET_W / 2, gxc + GASKET_W / 2, gy0, gy1,
                        gzc - GASKET_W / 2, gzc + GASKET_W / 2))
    for sx in (-1, 1):
        base = base.cut(box(sx * gxc - GASKET_W / 2, sx * gxc + GASKET_W / 2, gy0, gy1,
                            BASE_Z0 - 1, gzc + GASKET_W / 2))

    # 電池押さえスポンジの貼り付け凹み
    sp = box(-BAT_W / 2 + 3, BAT_W / 2 - 3, BASE_T - SPONGE_RECESS, BASE_T + 1,
             BAT_Z0 + 5, BAT_Z1 - 5)
    base = base.cut(sp)
    return base


# =====================================================================
# 5. 本体
# =====================================================================
def _chk(label, w):
    """LULUNE_DEBUG=1 で各工程後のソリッド妥当性を表示"""
    if os.environ.get("LULUNE_DEBUG"):
        print(label, w.val().isValid())
    return w


def make_body():
    # ---- 外形（上：18°斜面 + ひさし / 下：垂直面）
    outer_pts = [(SB, 0), (Y_V, 0), (Y_V, Z_SE), (YFT, ZFT), (Y_HOOD, ZFT),
                 (Y_HOOD, BODY_H - HOOD_EDGE), (SB, BODY_H)]
    radii = [FILLET_OUT, FILLET_OUT, CREASE_R, FILLET_OUT, FILLET_OUT, FILLET_OUT, FILLET_OUT]
    body = (rounded_prism_yz(outer_pts, radii, -BODY_W / 2, BODY_W / 2)
            .faces("<X or >X").edges().fillet(FILLET_SIDE))
    _chk('outer', body)
    # ---- 内部空洞（外形を肉厚分だけ内側にオフセット、背面は全面開口）
    inner = (cq.Workplane("YZ").polyline(outer_pts).close().offset2D(-WALL, "intersection")
             .extrude(2 * INNER_HW).translate((-INNER_HW, 0, 0)))
    body = body.cut(inner)
    body = body.cut(box(-INNER_HW, INNER_HW, -5, SB + WALL + 0.5, WALL, top_in(SB + WALL + 0.5)))

    _chk('before 合わせ面', body)
    # ---- 合わせ面（台座に当たる座面）：上辺 + 左右
    top_ledge = box(-INNER_HW - 0.01, INNER_HW + 0.01, BASE_T, BASE_T + LEDGE_D,
                    BASE_TOP - LEDGE_W, top_in(BASE_T + LEDGE_D) + 0.5)
    side_l = box(-INNER_HW - 0.01, -INNER_HW + LEDGE_W, BASE_T, BASE_T + LEDGE_D_SIDE,
                 BASE_Z0, BASE_TOP)
    side_r = side_l.mirror("YZ")
    body = body.union(top_ledge).union(side_l).union(side_r)

    _chk('before 上フック（本体側', body)
    # ---- 上フック（本体側の垂れ壁）
    rib_y0 = BASE_T + HOOK_RIB_BACK
    rib = box(-HOOK_W / 2 + 1, HOOK_W / 2 - 1, rib_y0, rib_y0 + HOOK_RIB_T,
              HOOK_Z, BASE_TOP - LEDGE_W + 0.01)
    try:
        rib = rib.faces("<Z").edges("|X").chamfer(0.6)
    except Exception:
        pass
    body = body.union(rib)

    _chk('before 電池ポケット', body)
    # ---- 電池ポケット（左右ガイド・前止め・棚）
    gx = BAT_W / 2 + BAT_CLR
    # PCB裏面の部品域（+0.5mm）は避ける
    keep = (face_wp((PCB_TOP_S + S_PCB_END) / 2, K_PCB_B + ANT_BACK_MAX + 0.5)
            .rect(PCB_W + 4, PCB_L + 4).extrude(PCB_T + ANT_BACK_MAX + 0.5))
    for sgn in (-1, 1):
        g = box(gx, INNER_HW + 0.01, BASE_T, FRONT_STOP_Y + 2, SHELF_Z0, BAT_Z1).cut(keep)
        shelf_a = box(10.5, INNER_HW + 0.01, BASE_T, BASE_T + 5.5, SHELF_Z0, BAT_Z0)
        shelf_b = box(10.5, INNER_HW + 0.01, SW_Y0 + SW_YT + 1.5, FRONT_STOP_Y + 2,
                      SHELF_Z0, BAT_Z0)
        if sgn < 0:
            g, shelf_a, shelf_b = (s.mirror("YZ") for s in (g, shelf_a, shelf_b))
            shelf_a = box(-INNER_HW - 0.01, -10.5, BASE_T, FRONT_STOP_Y + 2, SHELF_Z0, BAT_Z0)
            shelf_b = None
        body = body.union(g).union(shelf_a)
        if shelf_b is not None:
            body = body.union(shelf_b)
    for zc in (BAT_Z0 + 7.5, BAT_Z1 - 10.5):
        bar = box(-gx - 0.01, gx + 0.01, FRONT_STOP_Y, FRONT_STOP_Y + 2, zc - 1.5, zc + 1.5)
        body = body.union(bar)
    # 下段の棚を左右つなぐ補強（電池下端を受ける）
    body = body.union(box(-10.5, 10.5, FRONT_STOP_Y - 3, FRONT_STOP_Y + 2, SHELF_Z0, BAT_Z0))

    _chk('before 下ねじ座', body)
    # ---- 下ねじ座 + ざぐり
    body = body.union(cyl_z(0, BOSS_Y, PAD_R, 0.5, PAD_H))
    body = body.cut(cyl_z(0, BOSS_Y, SCREW_CLR / 2, -1, PAD_H + 1))
    body = body.cut(cyl_z(0, BOSS_Y, HEAD_D / 2, -1, HEAD_RECESS))

    _chk('before 盗難検知：', body)
    # ---- 盗難検知：押し棒ガイド筒 + スイッチ受け
    tube = cyl_y(TAMPER_X, TAMPER_Z, TUBE_OD / 2, BASE_T + 0.6, TUBE_Y1)
    tube_rib = box(TAMPER_X - 1, TAMPER_X + 1, BASE_T + 0.6, TUBE_Y1, WALL - 0.01, TAMPER_Z)
    body = body.union(tube).union(tube_rib)
    body = body.cut(cyl_y(TAMPER_X, TAMPER_Z, TUBE_ID / 2, BASE_T, TUBE_Y1 + 1))
    swx0, swx1 = TAMPER_X - SW_L / 2, TAMPER_X + SW_L / 2
    swz0, swz1 = TAMPER_Z - SW_ZT / 2, TAMPER_Z + SW_ZT / 2
    sw_y1 = SW_Y0 + SW_YT
    for (x0, x1) in ((swx0 - 1.4, swx0 - 0.2), (swx1 + 0.2, swx1 + 1.4)):
        body = body.union(box(x0, x1, SW_Y0 - 1.2, sw_y1 + 1.2, WALL - 0.01, swz1))
    for (x0, x1) in ((swx0 - 0.3, swx0 + 2.5), (swx1 - 2.5, swx1 + 0.3)):
        body = body.union(box(x0, x1, SW_Y0 - 1.2, SW_Y0, WALL - 0.01, swz1))          # 後ろ止め
        body = body.union(box(x0, x1, sw_y1 + 0.2, sw_y1 + 1.2, WALL - 0.01, swz1))    # 前止め
    body = body.union(box(swx0 + 2.5, swx1 - 2.5, SW_Y0, sw_y1, WALL - 0.01, swz0 - 0.1))  # 受け台

    _chk('before スピーカー', body)
    # ---- スピーカー（底面・下向き）：位置決めL字 + 音孔 + 通気膜の平らな面
    spk_yc = max(BOSS_Y + PAD_R, BASE_T + BOSS_D) + 0.8 + SPK_Y / 2
    hx, hy = SPK_X / 2 + 0.3, SPK_Y / 2 + 0.3
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = SPK_XC + sx * hx, spk_yc + sy * hy
            body = body.union(box(min(cx, cx + sx * 1.2), max(cx, cx + sx * 1.2),
                                  min(cy, cy - sy * 5), max(cy, cy - sy * 5),
                                  WALL - 0.01, WALL + 3))
            body = body.union(box(min(cx - sx * 5, cx + sx * 1.2), max(cx - sx * 5, cx + sx * 1.2),
                                  min(cy, cy + sy * 1.2), max(cy, cy + sy * 1.2),
                                  WALL - 0.01, WALL + 3))
    holes = (cq.Workplane("XY", origin=(0, 0, -1))
             .rarray(4.0, 4.0, 4, 2).circle(0.75).extrude(WALL + 2)
             .translate((SPK_XC, spk_yc, 0)))
    body = body.cut(holes)

    _chk('before 水抜き', body)
    # ---- 水抜き（底面の後ろ側＝台座の真下、前側の角）
    for x in (-INNER_HW + 3, -12, 12, INNER_HW - 3):
        body = body.cut(cq.Workplane("XY", origin=(x, SB + 1.4, -1))
                        .slot2D(5.0, 1.6).extrude(WALL + 2))
    for x in (-INNER_HW + 3, INNER_HW - 3):
        body = body.cut(cyl_z(x, Y_V - WALL - 2.5, 1.2, -1, WALL + 1))

    _chk('before 基板固定', body)
    # ---- メイン基板の柱（4本、M2インサート。NFCアンテナから十分離れた下部）
    for x, z in main_posts():
        post = cyl_y(x, z, MAIN_POST_D / 2, MAIN_Y0 + MAIN_T, Y_V - WALL + 0.5)
        body = body.union(post)
        body = body.cut(cyl_y(x, z, M2_INSERT_D / 2, MAIN_Y0 + MAIN_T - 0.01, MAIN_Y0 + MAIN_T + M2_INSERT_L))
    # ---- 基板固定：左右の受けリブ（アンテナの外側）
    for sx in (-1, 1):
        x0 = sx * (PCB_W / 2 - 0.75) - 0.75
        rib_s = face_prism([(PCB_TOP_S + 6, WALL_FRONT - 0.3), (S_PCB_END - 2, WALL_FRONT - 0.3),
                            (S_PCB_END - 2, K_PCB_F), (PCB_TOP_S + 6, K_PCB_F)], x0, x0 + 1.5)
        body = body.union(rib_s)
    # ---- スナップ爪：上2個（フック金具の外側）+ 下2個（ESP32アンテナの外側）
    s0, s1 = PCB_TOP_S, S_PCB_END
    kb = K_PCB_B
    for sx in (-1, 1):
        x0 = sx * TAB_X - TAB_W / 2
        beam = face_prism([(s0 - 0.25 - 1.2, WALL_FRONT - 0.3), (s0 - 0.25, WALL_FRONT - 0.3),
                           (s0 - 0.25, kb + 1.6), (s0 - 0.25 - 1.2, kb + 1.6)], x0, x0 + TAB_W)
        hook = face_prism([(s0 - 0.3, kb + 0.05), (s0 + 0.9, kb + 0.05),
                           (s0 - 0.3, kb + 1.6)], x0, x0 + TAB_W)
        body = body.union(beam).union(hook)
        x0 = sx * TAB_X_BOT - TAB_W / 2
        beam = face_prism([(s1 + 0.25, WALL_FRONT - 0.3), (s1 + 0.25 + 1.2, WALL_FRONT - 0.3),
                           (s1 + 0.25 + 1.2, kb + 1.6), (s1 + 0.25, kb + 1.6)], x0, x0 + TAB_W)
        hook = face_prism([(s1 + 0.3, kb + 0.05), (s1 - 0.9, kb + 0.05),
                           (s1 + 0.3, kb + 1.6)], x0, x0 + TAB_W)
        body = body.union(beam).union(hook)

    _chk('before LED', body)
    # ---- LED スリット + 裏の窓貼り付け凹み
    s_led = S_ANT_BOT + LED_S_BELOW_ANT
    body = body.cut(face_wp(s_led, WALL_FRONT + 0.5).rect(SLIT_L, SLIT_W).extrude(3))
    # 窓凹み: 内面から 0.5mm（深さ WALL_FRONT-0.5 まで）
    body = body.cut(face_wp(s_led, WALL_FRONT + 1.0).rect(LED_WIN_L, LED_WIN_W).extrude(1.5))

    _chk('before ステッカー凹み', body)
    # ---- ステッカー凹み（NFCマーク：アンテナ正面 / ロゴ：下部）
    s_nfc = (S_ANT_TOP + S_ANT_BOT) / 2
    body = body.cut(face_wp(s_nfc, STICKER_DEPTH)
                    .placeSketch(cq.Sketch().rect(NFC_STICKER, NFC_STICKER).vertices().fillet(5.0))
                    .extrude(2))
    body = body.cut(logo_wp(STICKER_DEPTH)
                    .placeSketch(cq.Sketch().rect(*LOGO_STICKER).vertices().fillet(3.0))
                    .extrude(2))

    _chk('final', body)
    return body


# =====================================================================
# 6. 押し棒（盗難検知）/ PCB押さえワッシャ
# =====================================================================
def make_pin(delta=0.0):
    L = PIN_LEN + delta
    shaft = cq.Workplane("XY").circle(PIN_D / 2).extrude(L - PIN_HEAD_T)
    head = cq.Workplane("XY", origin=(0, 0, L - PIN_HEAD_T)).circle(PIN_HEAD_D / 2).extrude(PIN_HEAD_T)
    pin = shaft.union(head)
    try:
        pin = pin.faces("<Z").edges().chamfer(0.5)
    except Exception:
        pass
    return pin


def pin_in_assembly(pin):
    # ローカルZ(先端=0) → 世界Y（先端 = 金属面）
    return (pin.rotate((0, 0, 0), (1, 0, 0), -90)
            .translate((TAMPER_X, -VHB_T, TAMPER_Z)))


# =====================================================================
# 7. 参考形状（干渉確認用：PCB・電池・スイッチ）
# =====================================================================
def make_pcb_ref():
    """アンテナ基板（前）"""
    s_mid = (PCB_TOP_S + S_PCB_END) / 2
    return (face_wp(s_mid, K_PCB_B)
            .placeSketch(cq.Sketch().rect(PCB_W, PCB_L).vertices().fillet(PCB_R))
            .extrude(PCB_T))


def make_main_ref():
    """メイン基板（縦置き）+ 正面側の部品の最大高さの範囲"""
    m = box(-PCB_W / 2, PCB_W / 2, MAIN_Y0, MAIN_Y0 + MAIN_T + MAIN_COMP_MAX, MAIN_Z0, MAIN_Z1)
    for x, z in main_posts():   # 柱の位置は部品なし（穴）
        m = m.cut(cyl_y(x, z, MAIN_POST_D / 2 + 0.4, MAIN_Y0 - 1, MAIN_Y0 + 10))
    return m


def make_antback_ref():
    """アンテナ基板の裏、アンテナより下の帯の部品域"""
    s_mid = (S_ANT_BOT + 1 + S_PCB_END - 1.5) / 2
    return (face_wp(s_mid, K_PCB_B + ANT_BACK_MAX).rect(PCB_W - 2, S_PCB_END - S_ANT_BOT - 2.5)
            .extrude(ANT_BACK_MAX))


def make_ferrite_ref():
    s_mid = (S_ANT_TOP + S_ANT_BOT + 1) / 2
    return face_wp(s_mid, K_PCB_B + FERRITE_T).rect(ANT_SIZE + 2, ANT_SIZE + 1).extrude(FERRITE_T)


def main_posts():
    xs = (-(PCB_W / 2 - MAIN_POST_IN), PCB_W / 2 - MAIN_POST_IN)
    zs = (MAIN_Z0 + MAIN_POST_IN, MAIN_Z1 - MAIN_POST_IN)
    return [(x, z) for x in xs for z in zs]


def make_bat_ref():
    return box(-BAT_W / 2, BAT_W / 2, BAT_Y0, BAT_Y0 + BAT_T, BAT_Z0, BAT_Z1)


def make_sw_ref():
    return box(TAMPER_X - SW_L / 2, TAMPER_X + SW_L / 2, SW_Y0, SW_Y0 + SW_YT,
               TAMPER_Z - SW_ZT / 2, TAMPER_Z + SW_ZT / 2)


# =====================================================================
# 8. PCB 外形 DXF（KiCad取り込み用）
# =====================================================================
def export_pcb_dxf(path):
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    layers = {"Edge.Cuts": 7, "HOLES_NPTH": 1, "POST_KEEPOUT": 1, "ANT_BACK_PARTS": 4, "ESP32_FRONT": 5,
              "NFC_ANTENNA": 3, "FERRITE_BACK": 8,
              "ESP32_BACK": 5, "ESP32_ANT_KEEPOUT": 1, "LED_FRONT": 2, "TAB_KEEPOUT": 6,
              "NOTES": 7}
    for n, c in layers.items():
        doc.layers.add(n, color=c)

    # 原点 = PCB 左下、+Y = PCB上端方向（正面から見た向き）
    def Y(s):
        return S_PCB_END - s

    def rrect(x0, y0, x1, y1, r, layer):
        pts = [(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
               (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r)]
        b = math.tan(math.radians(90) / 4)
        lw = msp.add_lwpolyline([], dxfattribs={"layer": layer, "closed": True})
        lw.set_points([(pts[0][0], pts[0][1], 0, 0, 0), (pts[1][0], pts[1][1], 0, 0, b),
                       (pts[2][0], pts[2][1], 0, 0, 0), (pts[3][0], pts[3][1], 0, 0, b),
                       (pts[4][0], pts[4][1], 0, 0, 0), (pts[5][0], pts[5][1], 0, 0, b),
                       (pts[6][0], pts[6][1], 0, 0, 0), (pts[7][0], pts[7][1], 0, 0, b)],
                      format="xyseb")

    def rect(x0, y0, x1, y1, layer):
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
                           dxfattribs={"layer": layer})

    W, L = PCB_W, PCB_L
    cx = W / 2
    # ---- (1) アンテナ基板：原点 = 左下、正面から見た向き
    rrect(0, 0, W, L, PCB_R, "Edge.Cuts")
    rect(cx - ANT_SIZE / 2, Y(S_ANT_BOT), cx + ANT_SIZE / 2, Y(S_ANT_TOP), "NFC_ANTENNA")
    rect(cx - ANT_SIZE / 2 - 1, Y(S_ANT_BOT + 1), cx + ANT_SIZE / 2 + 1, Y(S_ANT_TOP),
         "FERRITE_BACK")
    for sx in (-1, 1):
        rect(cx + sx * LED_X - 1, Y(S_ANT_BOT + LED_S_BELOW_ANT) - 1,
             cx + sx * LED_X + 1, Y(S_ANT_BOT + LED_S_BELOW_ANT) + 1, "LED_FRONT")
        rect(cx + sx * TAB_X - TAB_W / 2 - 0.5, L - 1.5, cx + sx * TAB_X + TAB_W / 2 + 0.5, L,
             "TAB_KEEPOUT")
        rect(cx + sx * TAB_X_BOT - TAB_W / 2 - 0.5, 0, cx + sx * TAB_X_BOT + TAB_W / 2 + 0.5, 1.5,
             "TAB_KEEPOUT")
    msp.add_text("ANTENNA BOARD (front)", height=2, dxfattribs={"layer": "NOTES"}).set_placement((0, L + 3))

    # ---- アンテナ基板の裏：PN7161 などの帯（アンテナより下）
    rect(1, 1.5, W - 1, Y(S_ANT_BOT + 1), "ANT_BACK_PARTS")

    # ---- (2) メイン基板：アンテナ基板の右に並べて描く（正面から見た向き、部品は正面側）
    ox = W + 15
    ML = MAIN_Z1 - MAIN_Z0
    rrect(ox, 0, ox + W, ML, PCB_R, "Edge.Cuts")
    for x, z in main_posts():
        msp.add_circle((ox + cx + x, z - MAIN_Z0), 1.2, dxfattribs={"layer": "HOLES_NPTH"})
        msp.add_circle((ox + cx + x, z - MAIN_Z0), MAIN_POST_D / 2 + 0.4, dxfattribs={"layer": "POST_KEEPOUT"})
    ex0 = ox + cx - ESP_W / 2
    rect(ex0, ML - ESP_L, ex0 + ESP_W, ML, "ESP32_FRONT")
    rect(ex0 - 1, ML - ESP_ANT_L, ex0 + ESP_W + 1, ML, "ESP32_ANT_KEEPOUT")
    msp.add_text("MAIN BOARD (vertical, in front of battery)", height=2,
                 dxfattribs={"layer": "NOTES"}).set_placement((ox, L + 3))
    notes = [
        f"ANTENNA BOARD {W:.1f} x {L:.1f} x {PCB_T} mm (on 18 deg slope): FRONT = NFC antenna + WS2812B-2020 x2 (max {PCB_FRONT_GAP - 0.3:.1f} mm)",
        f"   BACK = ferrite {FERRITE_T} mm over antenna; PN7161 + matching in ANT_BACK_PARTS strip (max {ANT_BACK_MAX} mm).",
        "   Snap tabs grip 0.9 mm of top and bottom edges (TAB_KEEPOUT). No holes.",
        f"MAIN BOARD {W:.1f} x {ML:.1f} x {MAIN_T} mm (vertical): parts on FRONT side (toward outside), max {MAIN_COMP_MAX} mm.",
        "   ESP32-S3-WROOM-1 antenna end at TOP edge. 4x M2 screws (holes 2.4) into brass inserts.",
        "   JST-PH: battery, speaker, tamper switch. Boards linked by FPC / 1.0 mm cable (RF-free: SPI/I2C + LED).",
        "Origins: bottom-left of each board, front view.",
    ]
    for i, t in enumerate(notes):
        msp.add_text(t, height=1.5, dxfattribs={"layer": "NOTES"}).set_placement((0, -4 - 2.5 * i))
    doc.saveas(path)


# =====================================================================
# 9. チェック
# =====================================================================
def report(base, body, pcb, bat, sw, main_b, antback):
    def iv(a, b):
        try:
            return a.intersect(b).val().Volume()
        except Exception:
            return 0.0

    out = []
    out.append(f"本体 外形 W×H×D = {BODY_W:.1f} × {BODY_H:.1f} × {Y_V + VHB_T:.1f} mm"
               f"（奥行は金属面から下の垂直面まで。上端は {Y_HOOD + VHB_T:.1f}）")
    out.append(f"斜面の終わり（折れ目）Z = {Z_SE:.1f}")
    out.append(f"台座 {2 * BASE_HW:.1f} × {BASE_TOP - BASE_Z0:.1f} × {BASE_T} mm")
    ratio = (2 * BASE_HW * (BASE_TOP - BASE_Z0) - math.pi * (PIN_HOLE / 2 + 1) ** 2) / (BODY_W * BODY_H)
    out.append(f"VHB 貼り付け面積 / 本体投影面積 = {ratio * 100:.0f} %")
    _, ya, za = fp(S_ANT_TOP, K_PCB_B)
    _, yb, zb = fp(S_ANT_BOT, K_PCB_B)
    out.append(f"アンテナ（PCB裏面）～金属: 上端 {ya + VHB_T:.1f} mm / 下端 {yb + VHB_T:.1f} mm")
    out.append(f"フェライト裏～金属（最短） {ya - FERRITE_T + VHB_T:.1f} mm")
    out.append(f"アンテナ下端 Z={zb:.1f} / 電池ボックス上端 Z={BAT_Z1:.1f}")
    out.append(f"メイン基板 {PCB_W:.0f} × {MAIN_Z1 - MAIN_Z0:.1f} mm（縦置き、Y={MAIN_Y0:.1f}、Z={MAIN_Z0:.0f}..{MAIN_Z1:.1f}）")
    out.append(f"ESP32アンテナ（メイン基板上端）～金属 {MAIN_Y0 + MAIN_T + VHB_T:.1f} mm / ～NFCアンテナ下端 Z差 {zb - MAIN_Z1:.1f} mm")
    lip_front = BASE_T + HOOK_SLOT + HOOK_LIP_T
    out.append(f"フック立ち上がり前面 Y={lip_front:.1f} / フェライト裏 Y={ya - FERRITE_T:.1f} → すき間 "
               f"{ya - FERRITE_T - lip_front:.1f} mm")
    out.append(f"押し棒 長さ {PIN_LEN:.2f} mm（±0.4 の3本）")
    fit = BODY_W <= SPACE_W and BODY_H <= SPACE_H
    out.append(f"設置スペース {SPACE_W}×{SPACE_H} に収まる: {fit}")
    out.append("干渉体積 [mm3]（0 が正常）")
    out.append(f"  本体×台座 {iv(body, base):.2f} / 本体×PCB {iv(body, pcb):.2f} / "
               f"本体×電池 {iv(body, bat):.2f} / 本体×スイッチ {iv(body, sw):.2f}")
    out.append(f"  台座×PCB {iv(base, pcb):.2f} / 台座×電池 {iv(base, bat):.2f} / PCB×電池 {iv(pcb, bat):.2f}")
    out.append(f"  メイン基板+部品域×電池 {iv(main_b, bat):.2f} / ×本体 {iv(main_b, body):.2f} / "
               f"×台座 {iv(main_b, base):.2f} / ×スイッチ {iv(main_b, sw):.2f} / ×アンテナ基板 {iv(main_b, pcb):.2f}")
    out.append(f"  アンテナ基板裏の部品帯×電池 {iv(antback, bat):.2f} / ×本体 {iv(antback, body):.2f} / ×メイン基板 {iv(antback, main_b):.2f}")
    return "\n".join(out)


# =====================================================================
# 10. 出力
# =====================================================================
def main(stages=("parts", "check", "views")):
    here = os.path.dirname(os.path.abspath(__file__))
    od = os.path.join(here, "out")
    os.makedirs(od, exist_ok=True)

    base = make_base()
    body = make_body()
    pcb, bat, sw = make_pcb_ref(), make_bat_ref(), make_sw_ref()
    main_b, fer, antback = make_main_ref(), make_ferrite_ref(), make_antback_ref()
    pins = {d: make_pin(d) for d in PIN_VARIANTS}
    pin_a = pin_in_assembly(pins[0.0])

    def exp(shape, name):
        cq.exporters.export(shape, os.path.join(od, name + ".step"))
        cq.exporters.export(shape, os.path.join(od, name + ".stl"), tolerance=0.02, angularTolerance=0.1)

    if "parts" in stages:
        exp(base, "lulune_base")
        exp(body, "lulune_body")
        for d, p in pins.items():
            exp(p, f"lulune_tamper_pin_L{PIN_LEN + d:.1f}")
        asm = cq.Assembly(name="lulune_reader")
        asm.add(base, name="base", color=cq.Color(0.12, 0.14, 0.13))
        asm.add(body, name="body", color=cq.Color(0.12, 0.14, 0.13))
        asm.add(pcb, name="antenna_board_ref", color=cq.Color(0.1, 0.45, 0.2))
        asm.add(fer, name="ferrite_ref", color=cq.Color(0.35, 0.35, 0.35))
        asm.add(main_b, name="main_board_envelope_ref", color=cq.Color(0.15, 0.3, 0.6))
        asm.add(bat, name="battery_ref", color=cq.Color(0.65, 0.54, 0.39))
        asm.add(sw, name="switch_ref", color=cq.Color(0.2, 0.2, 0.8))
        asm.add(pin_a, name="tamper_pin", color=cq.Color(0.9, 0.9, 0.9))
        asm.export(os.path.join(od, "lulune_assembly.step"))
        export_pcb_dxf(os.path.join(od, "lulune_pcb_outline.dxf"))

    if "check" in stages:
        txt = report(base, body, pcb, bat, sw, main_b, antback)
        with open(os.path.join(od, "check_report.txt"), "w") as f:
            f.write(txt + "\n")
        print(txt)


if __name__ == "__main__":
    import sys
    main(tuple(sys.argv[1:]) or ("parts", "check"))
