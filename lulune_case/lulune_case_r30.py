"""
Lulune 屋外NFCリーダー ケース  ― RYRR30D 版（パラメトリック / CadQuery）

中身（正面から見て上から）
  1. REYAX RYRR30D（70×40、アンテナ面を前に。本体の正面内側の柱に M2×5 で 4 本留め）
  2. 自分たちの基板（70×45、部品は裏＝電池側。正面の銅面は近づき検知の電極）
     その裏に 電池ボックス（単3×3、58×47×15、台座のツメで固定、開いた面が前）
  3. スピーカー（uxcell 70×30×17 箱型、コーンを前に。音は前の小部屋 → 底のスリット）

取り付けは今までと同じ：台座を VHB で貼る → 本体を上のフックに掛ける → 底から固定ねじ 1 本。

座標系（全パーツ共通・組み立て状態）
  X : 左右。0 = 中心。正面から見て左が +X（正面図の右 u = -X）
  Y : 壁からの距離。0 = 台座の裏面（VHB 面）
  Z : 高さ。0 = 本体の底面

実行:  python lulune_case_r30.py   → out_r30/ に STEP・STL・チェック結果・PNG、order_r30/ に発注用 STL
"""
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
WALL = 2.0
FIT = 0.4                            # はめ合いすき間
SB = 0.6                             # 本体のふち（スカート）後端と台座裏面の距離（金属に触れない）

BODY_W = 80.0
Y_FRONT = 27.0                       # 正面外面の Y
HOOD = 3.0                           # ひさしの張り出し
HOOD_BOT_DZ = 6.5                    # ひさしの下面 = 天面の内側 - この値
TOP_IN = 138.0                       # 天面の内側 Z
TOP_OUT_BACK = 143.0                 # 天面の外側 Z（壁側。前に向かって下がる＝雨を前に流す）
TOP_OUT_FRONT = 140.5                # 天面の外側 Z（ひさしの先）
FILLET = 1.2

INNER_HW = BODY_W / 2 - WALL
Y_IN = Y_FRONT - WALL                # 正面の内面

# --- RYRR30D（データシート：70×40、穴 64×33 間隔・端から 3.5、表の部品 1.85、裏のコネクタ 4.25） ---
MOD_W, MOD_H, MOD_T = 70.0, 40.0, 1.6
MOD_HOLES = [(3.5, 3.5), (66.5, 3.5), (3.5, 36.5), (66.5, 36.5)]   # モジュール座標（表から見て左下原点）
MOD_TOP_PARTS = 1.85
MOD_BACK_PARTS = 4.25
MOD_POST = 2.2                       # 正面内面 ～ モジュール基板の表面（表の部品 1.85 + 0.35）
MOD_Z0 = 96.0                        # モジュール下端 Z
MOD_ANT = (27.5, 66.2, 1.1, 39.0)    # アンテナ銅箔の範囲（モジュール座標 x0,x1,y0,y1）
MOD_SCREW_PILOT = 1.6                # M2 タッピングの下穴
Y_MOD_FACE = Y_IN - MOD_POST         # モジュール基板の表面（アンテナ面）

# --- 自分たちの基板（仮：70×45。部品は裏、最大 3.5mm） ---
PCB_W, PCB_H, PCB_T = 70.0, 45.0, 1.6
PCB_Z0 = 48.5
PCB_GAP = 1.0                        # 正面内面 ～ 基板の表面（表は銅の電極だけ）
PCB_PARTS = 3.5
PCB_PARTS_HW = 27.0                  # 裏の部品を置ける左右の範囲（電池ツメの逃げ）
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
SPK_Z0 = 14.6
SPK_GAP = 3.0                        # コーンの面 ～ 正面内面（音の小部屋）
SPK_HOLES = [(-32.0, -11.0), (32.0, -11.0), (-32.0, 11.0), (32.0, 11.0)]  # 中心から（仮）
SPK_PILOT = 2.2                      # M2.6 タッピングの下穴
Y_SPK_FACE = Y_IN - SPK_GAP

# --- 上フック（台座：腕 + 立ち上がり / 本体：垂れ壁） ---
HOOK_W = 34.0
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

# --- 下ねじ（いたずら防止 M3 ピン付きトルクス T10 × 10mm + M3 熱圧入インサート） ---
BASE_Z0 = 6.0
BOSS_W, BOSS_D, BOSS_H = 18.0, 10.0, 8.0
INSERT_D, INSERT_L = 4.0, 6.0
SCREW_CLR = 3.4
PAD_R, PAD_H = 6.0, 5.0
HEAD_D, HEAD_RECESS = 6.6, 2.2

# --- 正面の飾り・窓 ---
STICKER_DEPTH = 0.5
NFC_STICKER = 40.0
LOGO_STICKER = (50.0, 14.0)
LED_Z = PCB_Z0 + PCB_H - 4.0         # LED の高さ（基板の上の方）
SLIT_L, SLIT_W = 30.0, 1.2
LED_WIN_L, LED_WIN_W = 36.0, 6.0

# --- 派生 ---
BASE_TOP = TOP_IN - FIT
BASE_HW = INNER_HW - FIT
HOOK_LIP_TOP = BASE_TOP - LEDGE_W - HOOK_GAP
HOOK_Z = HOOK_LIP_TOP - HOOK_LIP_H
BOSS_Y = BASE_T + BOSS_D / 2
BAT_Y0 = BASE_T
SPK_ZC = SPK_Z0 + SPK_H / 2
PCB_ZC = PCB_Z0 + PCB_H / 2
BODY_H = TOP_OUT_BACK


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
    """正面に平行な作業平面（法線 +Y、ローカル x = ケース X、ローカル y = Z）"""
    return cq.Workplane(cq.Plane(origin=(x, y, z), xDir=(1, 0, 0), normal=(0, 1, 0)))


def mod_to_case(mx, my):
    """モジュール座標（表から見て左下原点）→ ケース (X, Z)"""
    return -(mx - MOD_W / 2), MOD_Z0 + my


def top_out(y):
    t = (y - SB) / (Y_FRONT + HOOD - SB)
    return TOP_OUT_BACK + (TOP_OUT_FRONT - TOP_OUT_BACK) * t


def safe_fillet(w, sel, r):
    try:
        return w.edges(sel).fillet(r)
    except Exception:
        return w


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

    # 下ボス（M3 インサートを下から熱圧入）
    boss = box(-BOSS_W / 2, BOSS_W / 2, BASE_T - 0.01, BASE_T + BOSS_D, BASE_Z0, BASE_Z0 + BOSS_H)
    base = base.union(safe_fillet(boss, "|Z and >Y", 2.0))
    base = base.cut(cyl_z(0, BOSS_Y, INSERT_D / 2, BASE_Z0 - 1, BASE_Z0 + INSERT_L))
    base = base.cut(cyl_z(0, BOSS_Y, SCREW_CLR / 2, BASE_Z0, BASE_Z0 + BOSS_H + 1))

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
def make_body():
    hood_bot = TOP_IN - HOOD_BOT_DZ
    yh = Y_FRONT + HOOD
    prof = [(SB, 0), (Y_FRONT, 0), (Y_FRONT, hood_bot), (yh, hood_bot),
            (yh, TOP_OUT_FRONT), (SB, TOP_OUT_BACK)]
    body = (cq.Workplane("YZ", origin=(-BODY_W / 2, 0, 0)).polyline(prof).close().extrude(BODY_W))
    body = safe_fillet(body, "|X and (not <Y)", FILLET)
    body = safe_fillet(body, "|Y or |Z", FILLET)

    # 中を抜く（背面は全面開口）
    body = body.cut(box(-INNER_HW, INNER_HW, -1, Y_IN, WALL, TOP_IN))

    # ひさしの下の水切り溝（ひさしの先から 1.5mm）
    body = body.cut(box(-BODY_W / 2 - 1, BODY_W / 2 + 1, yh - 2.2, yh - 1.4, hood_bot - 0.8, hood_bot + 0.01))

    # 合わせ面（台座の前面が当たる座面）：上辺 + 左右
    body = body.union(box(-INNER_HW - 0.01, INNER_HW + 0.01, BASE_T, BASE_T + LEDGE_D,
                          BASE_TOP - LEDGE_W, TOP_IN + 0.01))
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

    # RYRR30D の柱（正面内面から 2.2mm、M2 下穴）
    for mx, my in MOD_HOLES:
        x, z = mod_to_case(mx, my)
        body = body.union(cyl_y(x, z, 2.6, Y_MOD_FACE, Y_IN + 0.01))
        body = body.cut(cyl_y(x, z, MOD_SCREW_PILOT / 2, Y_MOD_FACE - 0.1, Y_MOD_FACE + 3.6))

    # 自分たちの基板の柱（1.0mm、M2 下穴）
    for dx, dz in PCB_HOLES:
        body = body.union(cyl_y(dx, PCB_ZC + dz, 2.6, Y_PCB_FACE, Y_IN + 0.01))
        body = body.cut(cyl_y(dx, PCB_ZC + dz, MOD_SCREW_PILOT / 2, Y_PCB_FACE - 0.1, Y_PCB_FACE + 2.6))

    # スピーカー：柱（M2.6 下穴）+ 音の小部屋の仕切り（上と左右）
    for dx, dz in SPK_HOLES:
        body = body.union(cyl_y(dx, SPK_ZC + dz, 2.8, Y_SPK_FACE, Y_IN + 0.01))
        body = body.cut(cyl_y(dx, SPK_ZC + dz, SPK_PILOT / 2, Y_SPK_FACE - 0.1, Y_SPK_FACE + 4.5))
    hw = SPK_W / 2 + 0.6
    body = body.union(box(-hw - 1.2, hw + 1.2, Y_SPK_FACE + 0.2, Y_IN + 0.01,
                          SPK_Z0 + SPK_H + 0.4, SPK_Z0 + SPK_H + 1.6))
    for s in (-1, 1):
        r = box(hw, hw + 1.2, Y_SPK_FACE + 0.2, Y_IN + 0.01, WALL - 0.01, SPK_Z0 + SPK_H + 1.6)
        body = body.union(r if s > 0 else r.mirror("YZ"))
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

    # ステッカー凹み：NFC マーク（アンテナの真正面）/ ロゴ（スピーカーの前）
    ax0, ax1, ay0, ay1 = MOD_ANT
    xa, za = mod_to_case((ax0 + ax1) / 2, (ay0 + ay1) / 2)
    body = body.cut(front_wp(Y_FRONT - STICKER_DEPTH, xa, za)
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
        # (mx, my, mz) → X = -(mx - 35), Y = Y_MOD_FACE - MOD_T + mz, Z = MOD_Z0 + my
        m = cq.Matrix([[-1, 0, 0, MOD_W / 2],
                       [0, 0, 1, Y_MOD_FACE - MOD_T],
                       [0, 1, 0, MOD_Z0]])
        return cq.Workplane().add(s.transformGeometry(m)), True
    w = box(-MOD_W / 2, MOD_W / 2, Y_MOD_FACE - MOD_T - MOD_BACK_PARTS, Y_MOD_FACE + MOD_TOP_PARTS,
            MOD_Z0, MOD_Z0 + MOD_H)
    return w, False


def make_pcb_ref():
    b = box(-PCB_W / 2, PCB_W / 2, Y_PCB_FACE - PCB_T, Y_PCB_FACE, PCB_Z0, PCB_Z0 + PCB_H)
    for dx, dz in PCB_HOLES:
        b = b.cut(cyl_y(dx, PCB_ZC + dz, 1.1, Y_PCB_FACE - 5, Y_PCB_FACE + 1))
    return b


def make_pcb_parts_ref():
    y1 = Y_PCB_FACE - PCB_T
    return box(-PCB_PARTS_HW, PCB_PARTS_HW, y1 - PCB_PARTS, y1, PCB_Z0 + 1, PCB_Z0 + PCB_H - 1)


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
    out.append(f"本体 外形 W×H×D = {BODY_W:.1f} × {BODY_H:.1f} × {Y_FRONT + VHB_T:.1f} mm"
               f"（奥行は金属面から正面まで。ひさしの先は {Y_FRONT + HOOD + VHB_T:.1f}）")
    out.append(f"台座 {2 * BASE_HW:.1f} × {BASE_TOP - BASE_Z0:.1f} × {BASE_T} mm、VHB 面積 / 本体投影 = "
               f"{2 * BASE_HW * (BASE_TOP - BASE_Z0) / (BODY_W * BODY_H) * 100:.0f} %")
    out.append(f"NFC アンテナ（モジュール表面）～金属 {Y_MOD_FACE + VHB_T:.1f} mm、～正面外面 {Y_FRONT - Y_MOD_FACE:.1f} mm"
               f"（ステッカー部 {Y_FRONT - STICKER_DEPTH - Y_MOD_FACE:.1f}）")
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
