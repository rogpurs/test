"""
Lulune 屋外NFCリーダー ケース  ― RYRR30D 版（パラメトリック / CadQuery）

形は最初の案と同じ：上の部分（RYRR30D）だけ 18° 上向きに傾け、上にひさし、下は垂直の箱。

中身（正面から見て上から）
  1. REYAX RYRR30D（70×40、傾斜面の裏。アンテナ面を前に。柱に M2×5 で 4 本留め）
  2. 自分たちの基板（70×45、部品は裏＝電池側。正面の銅面は近づき検知の電極）
     その裏に 電池ボックス（単3×3、58×47×15、台座のツメで固定、開いた面が前）
  3. スピーカー（uxcell 70×30×17 箱型、コーンを前に。四隅の台に両面テープ。音は前の小部屋 → 底のスリット）

取り付けは今までと同じ：台座を VHB で貼る → 本体を上のフックに掛ける → 底から固定ねじ 1 本。

座標系（全パーツ共通・組み立て状態）
  X : 左右。0 = 中心。正面から見て左が +X（正面図の右 u = -X）
  Y : 壁からの距離。0 = 台座の裏面（VHB 面）
  Z : 高さ。0 = 本体の底面

実行:  python lulune_case_r30.py   → out_r30/ に STEP・STL・チェック結果・PNG、order_r30/ に発注用 STL
"""
import json
import math
import os
import sys

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))

# =====================================================================
# 1. パラメータ
# =====================================================================
SPACE_W, SPACE_H = 90.0, 160.0      # 郵便受け正面の空き（設置スペース）

VHB_T = 1.1
BASE_T = 3.0
WALL = 2.5
FIT = 0.4                            # はめ合いすき間
SB = 0.6                             # 本体のふち（スカート）後端と台座裏面の距離（金属に触れない）

SIDE_WALL = 3.5                      # 左右の壁（外側をがっちり。中の幅は変えない）
BODY_W = 2 * (38.0 + SIDE_WALL)
FILLET = 1.2

INNER_HW = BODY_W / 2 - SIDE_WALL

# --- 形（最初の案と同じ：上＝18°傾斜＋ひさし、下＝垂直の箱） ---
TILT_DEG = 18.0
HOOD_H, HOOD_OVER, HOOD_EDGE = 5.0, 3.0, 2.0
CREASE_R = 12.0
YFT = 19.5                           # 正面上端（傾斜の上端）の Y
Z_SE = 97.5                          # 傾斜と垂直面の折れ目の Z
S_MOD_TOP = 4.0                      # 傾斜の上端 ～ モジュール上端（斜面方向）
S_SLOPE_END = 49.0                   # 傾斜の長さ

# --- RYRR30D（データシート：70×40、穴 64×33 間隔・端から 3.5、表の部品 1.85、裏のコネクタ 4.25） ---
MOD_W, MOD_H, MOD_T = 70.0, 40.0, 1.6
MOD_HOLES = [(3.5, 3.5), (66.5, 3.5), (3.5, 36.5), (66.5, 36.5)]   # モジュール座標（表から見て左下原点）
MOD_TOP_PARTS = 1.85
MOD_BACK_PARTS = 4.25
MOD_POST = 2.2                       # 正面内面 ～ モジュール基板の表面（表の部品 1.85 + 0.35）
MOD_ANT = (27.5, 66.2, 1.1, 39.0)    # アンテナ銅箔の範囲（モジュール座標 x0,x1,y0,y1）
MOD_SCREW_PILOT = 1.6                # M2 タッピングの下穴
K_MF = WALL + MOD_POST               # モジュール表面の深さ（正面外面から法線方向）

A = math.radians(TILT_DEG)
sA, cA, tA = math.sin(A), math.cos(A), math.tan(A)
ZFT = Z_SE + S_SLOPE_END * cA
Y_V = YFT + S_SLOPE_END * sA         # 下の垂直面の Y
Y_FRONT = Y_V
Y_IN = Y_V - WALL
BODY_H = ZFT + HOOD_H
Y_HOOD = YFT + HOOD_OVER

# --- 自分たちの基板（仮：70×45。部品は裏、最大 3.5mm） ---
PCB_W, PCB_H, PCB_T = 70.0, 45.0, 1.6
PCB_Z0 = 48.5
PCB_GAP = 1.0                        # 正面内面 ～ 基板の表面（表は銅の電極だけ）
# 裏の部品の外形と高さ（pcb/parts3d.py が基板から書き出す）・マイク・ボタン・LED の位置
PCB_INFO = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pcb", "parts_3d.json")))
MIC_HOLE_D, MIC_TUBE_OD = 1.6, 4.0   # マイクの音の穴（正面）＋ 基板の表まで届く筒（音がケース内に回らない）
BTN_DISH_D, BTN_DISH_DEPTH = 18.0, 0.6   # タッチボタン：指が収まる浅い皿形のくぼみ（ステッカー不要）
BTN_ICON_DEPTH = 0.3                 # くぼみの底に彫るベルのマーク
SIDE_FILLET = 3.0                    # 側面まわりの角の丸み
TIE_W, TIE_T = 3.0, 1.5              # 結束バンドの通し穴（2.5mm 幅のバンド用）
TIE_Z = 43.0                         # 結束バンド留めの高さ（基板の下の辺〜スピーカーの上のすき間）
PCB_HOLES = [(-31.5, -18.5), (31.5, -18.5), (-31.5, 18.5), (31.5, 18.5)]   # 基板中心から
Y_PCB_FACE = Y_IN - PCB_GAP

# --- 電池ボックス（YFFSFDC 単3×3：58×47×15。電池は横向き、開いた面を前に）---
BAT_W, BAT_H, BAT_T = 58.0, 47.0, 15.0
BAT_CLR = 0.4
BAT_Z0 = 47.5
BAT_ARM_T, BAT_ARM_W, BAT_LIP = 1.2, 8.0, 0.8
BAT_ARM_Z = (BAT_Z0 + 10.0, BAT_Z0 + BAT_H - 10.0)

# --- スピーカー（uxcell 70×30×17、PH2.0 付き。穴位置は仮 → 実測で直す） ---
SPK_W, SPK_H, SPK_D = 70.0, 30.0, 17.0
SPK_Z0 = 8.0
SPK_GAP = 3.0                        # コーンの面 ～ 正面内面（音の小部屋）
SPK_PADS = [(-31.5, -11.0), (31.5, -11.0), (-31.5, 11.0), (31.5, 11.0)]  # 両面テープを貼る台（中心から）
SPK_TAPE = 1.0                       # 両面テープ（VHB 等）の厚み
Y_SPK_FACE = Y_IN - SPK_GAP

# --- 上フック（台座：腕 + 立ち上がり / 本体：垂れ壁） ---
HOOK_W = 44.0
HOOK_SLOT = 4.0
HOOK_RIB_BACK = 0.4
HOOK_RIB_T = 2.2
HOOK_LIP_T = 2.4
HOOK_LIP_H = 4.5
HOOK_ARM_T = 3.0
HOOK_GAP = 0.6
LEDGE_W = 1.8
LEDGE_D = 3.0
LEDGE_D_SIDE = 1.4

# --- 下ねじ（いたずら防止 M3 ピン付きトルクス タッピング × 10mm、台座に直接ねじ込む） ---
BASE_Z0 = 6.0
BOSS_W, BOSS_D, BOSS_H = 18.0, 8.5, 8.0
TAP_PILOT = 2.5                      # M3 タッピング（いたずら防止ねじ）の下穴
SCREW_CLR = 3.4
PAD_R, PAD_H = 6.0, 5.0
HEAD_D, HEAD_RECESS = 6.6, 2.2

# --- 正面の飾り・窓 ---
STICKER_DEPTH = 0.5
NFC_STICKER = 40.0
LOGO_STICKER = (50.0, 14.0)
LED_Z = PCB_Z0 + PCB_H - 4.0         # LED の高さ（基板の上の方）
SLIT_L, SLIT_W = 30.0, 1.5
LED_WIN_L, LED_WIN_W = 36.0, 6.0


# =====================================================================
# 2. ヘルパー
# =====================================================================
def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def cyl_z(x, y, r, z0, z1):
    return cq.Workplane("XY", origin=(0, 0, z0)).center(x, y).circle(r).extrude(z1 - z0)


def cyl_y(x, z, r, y0, y1):
    pl = cq.Plane(origin=(x, y0, z), xDir=(1, 0, 0), normal=(0, 1, 0))
    return cq.Workplane(pl).circle(r).extrude(y1 - y0)


def front_wp(y, x=0.0, z=0.0):
    """下の垂直面に平行な作業平面（法線 +Y）"""
    return cq.Workplane(cq.Plane(origin=(x, y, z), xDir=(1, 0, 0), normal=(0, 1, 0)))


def fp(s, k, x=0.0):
    """斜面座標 → 世界座標。s = 正面上端から斜面下向き、k = 外面から内向きの深さ"""
    return (x, YFT + s * sA - k * cA, ZFT - s * cA - k * sA)


def face_wp(s, k, x=0.0):
    """斜面上の作業平面（法線 = 外向き）"""
    return cq.Workplane(cq.Plane(origin=fp(s, k, x), xDir=(1, 0, 0), normal=(0, cA, sA)))


def slope_cyl(s, x, r, k_in, k_out):
    """斜面に垂直な円柱（深さ k_in → k_out、k_in > k_out）"""
    return face_wp(s, k_in, x).circle(r).extrude(k_in - k_out)


def mod_sx(mx, my):
    """モジュール座標 → 斜面座標 (s, x)"""
    return S_MOD_TOP + (MOD_H - my), -(mx - MOD_W / 2)


def top_out(y):
    return BODY_H - (y - SB) * HOOD_EDGE / (Y_HOOD - SB)


def top_in(y):
    return top_out(y) - WALL


def safe_fillet(w, sel, r):
    try:
        return w.edges(sel).fillet(r)
    except Exception:
        return w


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


# --- 派生 ---
BASE_TOP = top_in(BASE_T) - FIT
BASE_HW = INNER_HW - FIT
HOOK_LIP_TOP = BASE_TOP - LEDGE_W - HOOK_GAP
HOOK_Z = HOOK_LIP_TOP - HOOK_LIP_H
BOSS_Y = BASE_T + BOSS_D / 2
BAT_Y0 = BASE_T
SPK_ZC = SPK_Z0 + SPK_H / 2
PCB_ZC = PCB_Z0 + PCB_H / 2


# =====================================================================
# 3. 台座
# =====================================================================
def make_base():
    plate = (box(-BASE_HW, BASE_HW, 0, BASE_T, BASE_Z0, BASE_TOP))
    plate = safe_fillet(plate, "|Y", 3.0)

    # 上フック：腕 + 立ち上がり
    arm = box(-HOOK_W / 2, HOOK_W / 2, BASE_T - 0.01, BASE_T + HOOK_SLOT + HOOK_LIP_T,
              HOOK_Z - HOOK_ARM_T, HOOK_Z)
    lip = box(-HOOK_W / 2, HOOK_W / 2, BASE_T + HOOK_SLOT, BASE_T + HOOK_SLOT + HOOK_LIP_T,
              HOOK_Z - 0.01, HOOK_LIP_TOP)
    base = plate.union(arm).union(lip)

    # 下ボス（M3 タッピングのいたずら防止ねじを下からねじ込む。インサート不要）
    boss = box(-BOSS_W / 2, BOSS_W / 2, BASE_T - 0.01, BASE_T + BOSS_D, BASE_Z0, BASE_Z0 + BOSS_H)
    base = base.union(safe_fillet(boss, "|Z and >Y", 2.0))
    base = base.cut(cyl_z(0, BOSS_Y, TAP_PILOT / 2, BASE_Z0 - 1, BASE_Z0 + BOSS_H - 0.8))

    # 電池ボックス：下に受け棚、左右のスナップ腕（爪が開いた面の縁に掛かる）
    gx = BAT_W / 2 + BAT_CLR
    base = base.union(box(-20, 20, BASE_T - 0.01, BAT_Y0 + 6, BAT_Z0 - BAT_CLR - 2.0, BAT_Z0 - BAT_CLR))
    yt = BAT_Y0 + BAT_T + BAT_CLR
    for sgn in (-1, 1):
        for zc in BAT_ARM_Z:
            z0 = zc - BAT_ARM_W / 2
            a = box(gx, gx + BAT_ARM_T, BASE_T - 0.01, yt + 1.6, z0, z0 + BAT_ARM_W)
            lp = (cq.Workplane("XY", origin=(0, 0, z0))
                  .polyline([(gx + 0.01, yt), (gx - BAT_LIP, yt), (gx - BAT_LIP, yt + 0.8),
                             (gx, yt + 1.6)]).close().extrude(BAT_ARM_W))
            a = a.union(lp)
            if sgn < 0:
                a = a.mirror("YZ")
            base = base.union(a)
    return base


# =====================================================================
# 4. 本体
# =====================================================================
def bell_icon(x, z, y0):
    """ベルのマーク（正面から見た形、幅 8.4 × 高さ 9）を y0 から外へ押し出した立体（彫り込み用）"""
    pl = cq.Plane(origin=(x, y0, z), xDir=(-1, 0, 0), normal=(0, 1, 0))
    pts = [(-4.2, -2.6), (4.2, -2.6), (3.4, -1.6), (3.0, 1.0), (2.4, 2.6), (1.2, 3.5), (0, 3.8),
           (-1.2, 3.5), (-2.4, 2.6), (-3.0, 1.0), (-3.4, -1.6)]
    # この平面の y 軸は上（+Z）向き（xDir=-X, normal=+Y → yDir = normal × xDir = +Z）
    w = cq.Workplane(pl).polyline(pts).close().extrude(3)
    w = w.union(cq.Workplane(pl).center(0, -3.5).circle(0.9).extrude(3))
    w = w.union(cq.Workplane(pl).center(0, 4.3).circle(0.6).extrude(3))
    return w


def make_body():
    pts = [(SB, 0), (Y_V, 0), (Y_V, Z_SE), (YFT, ZFT), (Y_HOOD, ZFT),
           (Y_HOOD, BODY_H - HOOD_EDGE), (SB, BODY_H)]
    radii = [FILLET, FILLET, CREASE_R, FILLET, FILLET, FILLET, FILLET]
    body = rounded_prism_yz(pts, radii, -BODY_W / 2, BODY_W / 2)
    for r in (SIDE_FILLET, 2.0, 1.5, 1.0):
        try:
            body = body.faces("<X or >X").edges().fillet(r)
            break
        except Exception:
            continue
    # 中を抜く（外形を肉厚分だけ内側に、背面は全面開口）
    inner = (cq.Workplane("YZ").polyline(pts).close().offset2D(-WALL, "intersection")
             .extrude(2 * INNER_HW).translate((-INNER_HW, 0, 0)))
    body = body.cut(inner)
    body = body.cut(box(-INNER_HW, INNER_HW, -5, SB + WALL + 0.5, WALL, top_in(SB + WALL + 0.5)))
    # ひさしの下の水切り溝
    body = body.cut(box(-BODY_W / 2 - 1, BODY_W / 2 + 1, Y_HOOD - 2.0, Y_HOOD - 1.2, ZFT - 0.01, ZFT + 0.8))

    # 合わせ面（台座の前面が当たる座面）：上辺 + 左右
    body = body.union(box(-INNER_HW - 0.01, INNER_HW + 0.01, BASE_T, BASE_T + LEDGE_D,
                          BASE_TOP - LEDGE_W, top_in(BASE_T + LEDGE_D) + 0.5))
    for s in (-1, 1):
        sl = box(INNER_HW - LEDGE_W, INNER_HW + 0.01, BASE_T, BASE_T + LEDGE_D_SIDE, BASE_Z0, BASE_TOP)
        body = body.union(sl if s > 0 else sl.mirror("YZ"))

    # 上フック（垂れ壁）
    ry = BASE_T + HOOK_RIB_BACK
    rib = box(-HOOK_W / 2 + 1, HOOK_W / 2 - 1, ry, ry + HOOK_RIB_T, HOOK_Z, BASE_TOP - LEDGE_W + 0.01)
    body = body.union(rib)

    # 下ねじ座 + ざぐり
    body = body.union(cyl_z(0, BOSS_Y, PAD_R, WALL - 0.01, PAD_H))
    body = body.cut(cyl_z(0, BOSS_Y, SCREW_CLR / 2, -1, PAD_H + 1))
    body = body.cut(cyl_z(0, BOSS_Y, HEAD_D / 2, -1, HEAD_RECESS))

    # RYRR30D の柱（斜面の内面から 2.2mm、M2 下穴）
    for mx, my in MOD_HOLES:
        ss, x = mod_sx(mx, my)
        body = body.union(slope_cyl(ss, x, 3.0, K_MF, WALL - 0.3))
        body = body.cut(slope_cyl(ss, x, MOD_SCREW_PILOT / 2, K_MF + 0.1, 1.0))   # 外面から 1mm 残して深く

    # 自分たちの基板の柱（1.0mm、M2 下穴）
    for dx, dz in PCB_HOLES:
        body = body.union(cyl_y(dx, PCB_ZC + dz, 3.2, Y_PCB_FACE, Y_IN + 0.01))
        body = body.cut(cyl_y(dx, PCB_ZC + dz, MOD_SCREW_PILOT / 2, Y_PCB_FACE - 0.1, Y_FRONT - 1.0))
    # 基板の下の辺を受ける棚（ねじがゆるんでも基板が下がらない）
    for x in (-32.0, 0.0, 32.0):
        body = body.union(box(x - 3, x + 3, Y_PCB_FACE - PCB_T - 1.5, Y_IN + 0.01, PCB_Z0 - 2.5, PCB_Z0 - 0.3))

    # スピーカー：両面テープの台（四隅の耳）+ 下の受け + 音の小部屋の仕切り（上と左右）
    for dx, dz in SPK_PADS:
        body = body.union(cyl_y(dx, SPK_ZC + dz, 5.0, Y_SPK_FACE + SPK_TAPE, Y_IN + 0.01))
    for sx in (-1, 1):
        body = body.union(box(sx * 30 - 2, sx * 30 + 2, Y_SPK_FACE - 10, Y_SPK_FACE + 0.01,
                              WALL - 0.01, SPK_Z0 - 0.3))
    hw = SPK_W / 2 + 0.6
    body = body.union(box(-hw - 1.2, hw + 1.2, Y_SPK_FACE + 0.2, Y_IN + 0.01,
                          SPK_Z0 + SPK_H + 0.4, SPK_Z0 + SPK_H + 1.6))
    for s in (-1, 1):
        r = box(hw, hw + 1.2, Y_SPK_FACE + 0.2, Y_IN + 0.01, WALL - 0.01, SPK_Z0 + SPK_H + 1.6)
        body = body.union(r if s > 0 else r.mirror("YZ"))
    # スピーカーの左右ガイド（横ずれ・脱落を防ぐ。テープ＋下の受け＋左右で囲む）
    for sx in (-1, 1):
        g = box(SPK_W / 2 + 0.4, INNER_HW + 0.01, Y_SPK_FACE - 12, Y_SPK_FACE, SPK_Z0 + 5, SPK_Z0 + SPK_H - 5)
        body = body.union(g if sx > 0 else g.mirror("YZ"))

    # 底の音の出口（スリット。前の小部屋の真下）
    for i in range(11):
        x = -25.0 + 5.0 * i
        body = body.cut(cq.Workplane("XY", origin=(x, (Y_SPK_FACE + Y_IN) / 2 - 1.5, -1))
                        .slot2D(8.0, 1.6, angle=90).extrude(WALL + 2))

    # 水抜き（底の後ろ側＝台座の真下、左右の角）
    for x in (-INNER_HW + 4, -14, 14, INNER_HW - 4):
        body = body.cut(cq.Workplane("XY", origin=(x, SB + 1.6, -1)).slot2D(5.0, 1.6).extrude(WALL + 2))

    # LED スリット + 裏の窓（透明フィルムを貼る凹み）
    body = body.cut(front_wp(Y_IN - 1, 0, LED_Z).rect(SLIT_L, SLIT_W).extrude(WALL + 2))
    body = body.cut(front_wp(Y_IN - 0.5, 0, LED_Z).rect(LED_WIN_L, LED_WIN_W).extrude(1.0))

    # マイク：正面の小穴 + 内側の筒（基板の表、マイクの音の穴を囲む）
    mx, mz = pcb_xz(PCB_INFO["mic"][0], PCB_INFO["mic"][1] + PCB_INFO["mic_port_dy"])
    body = body.union(cyl_y(mx, mz, MIC_TUBE_OD / 2, Y_PCB_FACE + 0.15, Y_IN + 0.01))
    body = body.cut(cyl_y(mx, mz, MIC_HOLE_D / 2, Y_PCB_FACE - 1, Y_FRONT + 1))
    # タッチボタン：電極の真正面に浅い皿形のくぼみ＋ベルの刻印（触る場所が指でわかる。穴は開けない）
    bx, bz = pcb_xz(*PCB_INFO["btn"])
    rr, dd = BTN_DISH_D / 2, BTN_DISH_DEPTH
    rs = (rr * rr + dd * dd) / (2 * dd)
    body = body.cut(cq.Workplane("XY").sphere(rs).translate((bx, Y_FRONT - dd + rs, bz)))
    body = body.cut(bell_icon(bx, bz, Y_FRONT - dd - BTN_ICON_DEPTH))

    # 結束バンド留め（左右の内壁、基板の下の辺の高さ）：電池・スピーカーの線をまとめる
    for sx in (-1, 1):
        t = box(INNER_HW - 3.5, INNER_HW + 0.01, 14.0, 20.0, TIE_Z - 1.5, TIE_Z + 1.5)
        t = t.cut(box(INNER_HW - 2.5, INNER_HW - 2.5 + TIE_T, 17.0 - TIE_W / 2, 17.0 + TIE_W / 2, TIE_Z - 3, TIE_Z + 3))
        body = body.union(t if sx > 0 else t.mirror("YZ"))

    # 乾燥剤ポケット（左の内壁・スピーカーの後ろ。上が開いた箱、シリカゲル 1〜2g の小袋用）
    pk = box(10.0, INNER_HW + 0.01, 4.0, 11.5, 14.0, 34.0)
    pk = pk.cut(box(11.2, INNER_HW + 0.02, 5.2, 10.3, 15.2, 35.0))
    body = body.union(pk)

    # ステッカー凹み：NFC マーク（斜面・アンテナの真正面）/ ロゴ（スピーカーの前）
    ax0, ax1, ay0, ay1 = MOD_ANT
    ss, xa = mod_sx((ax0 + ax1) / 2, (ay0 + ay1) / 2)
    body = body.cut(face_wp(ss, STICKER_DEPTH, xa)
                    .placeSketch(cq.Sketch().rect(NFC_STICKER, NFC_STICKER).vertices().fillet(5.0))
                    .extrude(2))
    body = body.cut(front_wp(Y_FRONT - STICKER_DEPTH, 0, SPK_ZC)
                    .placeSketch(cq.Sketch().rect(*LOGO_STICKER).vertices().fillet(3.0))
                    .extrude(2))
    return body


# =====================================================================
# 5. 参考形状（干渉チェック用）
# =====================================================================
RYRR_STEP = os.environ.get(
    "RYRR30D_STEP",
    "/tmp/claude-0/-home-user-test/cb2924d4-05d0-5fc5-b9ab-6a96e72237a8/scratchpad/ryrr3d/RYRR30D_3D.step")


def make_module_ref():
    """RYRR30D：メーカー STEP があればそれを置く（無ければ外形の箱）"""
    if os.path.exists(RYRR_STEP):
        s = cq.importers.importStep(RYRR_STEP).val()
        # (mx, my, mz) → 斜面座標 s = S_MOD_TOP + 40 - my, k = K_MF - (mz - 1.6)
        s0, k0 = S_MOD_TOP + MOD_H, K_MF + MOD_T
        m = cq.Matrix([[-1, 0, 0, MOD_W / 2],
                       [0, -sA, cA, YFT + s0 * sA - k0 * cA],
                       [0, cA, sA, ZFT - s0 * cA - k0 * sA]])
        return cq.Workplane().add(s.transformGeometry(m)), True
    sc = S_MOD_TOP + MOD_H / 2
    w = face_wp(sc, K_MF + MOD_T + MOD_BACK_PARTS).rect(MOD_W, MOD_H).extrude(MOD_T + MOD_BACK_PARTS + MOD_TOP_PARTS)
    return w, False


def make_pcb_ref():
    b = box(-PCB_W / 2, PCB_W / 2, Y_PCB_FACE - PCB_T, Y_PCB_FACE, PCB_Z0, PCB_Z0 + PCB_H)
    for dx, dz in PCB_HOLES:
        b = b.cut(cyl_y(dx, PCB_ZC + dz, 1.1, Y_PCB_FACE - 5, Y_PCB_FACE + 1))
    return b


def pcb_xz(bx, by):
    """基板の「表から見た図」の座標 → ケースの (X, Z)（表から見て右 = ケースの −X）"""
    return -(bx - PCB_W / 2), PCB_Z0 + by


def make_pcb_parts_ref():
    y1 = Y_PCB_FACE - PCB_T
    w = None
    for p in PCB_INFO["parts"]:
        xa, za = pcb_xz(p["x0"], p["y0"])
        xb, zb = pcb_xz(p["x1"], p["y1"])
        b = box(min(xa, xb), max(xa, xb), y1 - p["h"], y1, za, zb)
        w = b if w is None else w.union(b)
    return w


def make_bat_ref():
    return box(-BAT_W / 2, BAT_W / 2, BAT_Y0, BAT_Y0 + BAT_T, BAT_Z0, BAT_Z0 + BAT_H)


def make_spk_ref():
    return box(-SPK_W / 2, SPK_W / 2, Y_SPK_FACE - SPK_D, Y_SPK_FACE, SPK_Z0, SPK_Z0 + SPK_H)


# =====================================================================
# 6. チェック
# =====================================================================
def report(parts):
    def iv(a, b):
        try:
            return a.intersect(b).val().Volume()
        except Exception:
            return 0.0

    out = []
    out.append(f"本体 外形 W×H×D = {BODY_W:.1f} × {BODY_H:.1f} × {Y_V + VHB_T:.1f} mm"
               f"（奥行は金属面から下の垂直面まで。上端は {Y_HOOD + VHB_T:.1f}）、傾斜 {TILT_DEG:.0f}°、折れ目 Z={Z_SE:.1f}")
    out.append(f"台座 {2 * BASE_HW:.1f} × {BASE_TOP - BASE_Z0:.1f} × {BASE_T} mm、VHB 面積 / 本体投影 = "
               f"{2 * BASE_HW * (BASE_TOP - BASE_Z0) / (BODY_W * BODY_H) * 100:.0f} %")
    ya = fp(S_MOD_TOP, K_MF)[1]
    yb = fp(S_MOD_TOP + MOD_H, K_MF)[1]
    out.append(f"NFC アンテナ（モジュール表面）～金属: 上端 {ya + VHB_T:.1f} / 下端 {yb + VHB_T:.1f} mm、"
               f"～斜面の外面 {K_MF:.1f} mm（ステッカー部 {K_MF - STICKER_DEPTH:.1f}）")
    out.append(f"近づき検知の電極（基板の表面）～正面外面 {Y_FRONT - Y_PCB_FACE:.1f} mm")
    out.append(f"設置スペース {SPACE_W}×{SPACE_H} に収まる: {BODY_W <= SPACE_W and BODY_H <= SPACE_H}")
    out.append(f"RYRR30D の形: {'メーカー STEP' if parts['module_is_step'] else '外形の箱（STEP なし）'}")
    out.append("干渉体積 [mm3]（0 が正常）")
    names = ["body", "base", "module", "pcb", "pcb_parts", "battery", "speaker"]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if {a, b} == {"pcb", "pcb_parts"}:
                continue
            v = iv(parts[a], parts[b])
            out.append(f"  {a} × {b}: {v:.2f}")
    return "\n".join(out)


# =====================================================================
# 7. 出力
# =====================================================================
def build():
    mod, is_step = make_module_ref()
    return {
        "body": make_body(), "base": make_base(), "module": mod, "module_is_step": is_step,
        "pcb": make_pcb_ref(), "pcb_parts": make_pcb_parts_ref(),
        "battery": make_bat_ref(), "speaker": make_spk_ref(),
    }


def main(stages):
    od = os.path.join(HERE, "out_r30")
    orddir = os.path.join(HERE, "order_r30")
    os.makedirs(od, exist_ok=True)
    os.makedirs(orddir, exist_ok=True)
    P = build()
    if "parts" in stages:
        for k in ("base", "body"):
            cq.exporters.export(P[k], os.path.join(od, f"lulune_{k}.step"))
            cq.exporters.export(P[k], os.path.join(orddir, f"lulune_{k}.stl"),
                                tolerance=0.02, angularTolerance=0.1)
        asm = cq.Assembly(name="lulune_reader_r30")
        dark = cq.Color(0.12, 0.14, 0.13)
        asm.add(P["base"], name="base", color=dark)
        asm.add(P["body"], name="body", color=dark)
        asm.add(P["pcb"], name="board_ref", color=cq.Color(0.1, 0.45, 0.2))
        asm.add(P["battery"], name="battery_ref", color=cq.Color(0.65, 0.54, 0.39))
        asm.add(P["speaker"], name="speaker_ref", color=cq.Color(0.2, 0.2, 0.2))
        if not P["module_is_step"]:
            asm.add(P["module"], name="ryrr30d_ref", color=cq.Color(0.1, 0.2, 0.5))
        asm.export(os.path.join(od, "lulune_assembly.step"))
    if "check" in stages:
        txt = report(P)
        with open(os.path.join(od, "check_report.txt"), "w") as f:
            f.write(txt + "\n")
        print(txt)
    return P


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("parts", "check"))
