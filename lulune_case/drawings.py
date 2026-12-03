"""部品ごとの寸法入り図面（各方向から見た図 + 仕様メモ）を docs/ と out/ に出力

    python drawings.py          → docs/10〜16_*.png と out/lulune_drawings.pdf

図はモデル（lulune_case.py）から隠れ線処理つきで投影し、寸法の数値もモデルから計算する。
投影は第三角法（正面図の上に上面図、下に下面図、右に右側面図）。
"""
import math
import os
import sys
from datetime import date

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Rectangle, FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lulune_case as L  # noqa: E402
import drawproj as D  # noqa: E402

DOCS = os.path.join(HERE, "docs")
OUT = os.path.join(HERE, "out")

SHEET_W, SHEET_H = 420.0, 297.0      # A3 横（mm）
C_LINE = "#111111"
C_HID = "#9aa0a6"
C_DIM = "#1f5fbf"
C_NOTE = "#b3261e"
C_CL = "#2e7d32"
C_SEC = "#d6dde3"
FS = 7.5                              # 寸法文字（pt）


def f1(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


# =====================================================================
# 図面の土台
# =====================================================================
class Sheet:
    def __init__(self, title, part, qty, material, scale_note, number):
        self.fig = plt.figure(figsize=(SHEET_W / 25.4, SHEET_H / 25.4), dpi=150)
        ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, SHEET_W)
        ax.set_ylim(0, SHEET_H)
        ax.set_aspect("equal")
        ax.axis("off")
        self.ax = ax
        ax.add_patch(Rectangle((5, 5), SHEET_W - 10, SHEET_H - 10, fill=False, lw=1.0, ec=C_LINE))
        ax.text(10, SHEET_H - 12, title, fontsize=15, weight="bold", va="center")
        self._title_block(part, qty, material, scale_note, number)

    def _title_block(self, part, qty, material, scale_note, number):
        ax = self.ax
        x0, y0, w, h = SHEET_W - 135, 5, 130, 30
        ax.add_patch(Rectangle((x0, y0), w, h, fill=False, lw=0.8, ec=C_LINE))
        rows = [("部品名", part), ("材質", material), ("数量", qty),
                ("尺度 / 単位", scale_note), ("図番 / 日付", f"{number} / {date.today():%Y-%m-%d}")]
        for i, (k, v) in enumerate(rows):
            y = y0 + h - 3 - i * 6
            ax.text(x0 + 2, y, k, fontsize=6.5, color="#555", va="center")
            ax.text(x0 + 26, y, v, fontsize=7.5, va="center")
            if i:
                ax.plot([x0, x0 + w], [y + 3, y + 3], lw=0.3, color="#888")
        ax.plot([x0 + 24, x0 + 24], [y0, y0 + h], lw=0.3, color="#888")

    def notes(self, lines, x=10, y=40, title="仕様・注意", width=None, fs=7.2):
        ax = self.ax
        ax.text(x, y, "■ " + title, fontsize=8.5, weight="bold", va="top")
        for i, t in enumerate(lines):
            ax.text(x + 2, y - 5 - i * 4.1, t, fontsize=fs, va="top")

    def save(self, name, pdf=None):
        self.fig.savefig(os.path.join(DOCS, name))
        if pdf is not None:
            pdf.savefig(self.fig)
        plt.close(self.fig)


class View:
    """1つの投影図。モデル座標(mm) → 図面座標(mm) を p() で変換"""

    def __init__(self, sheet, shape, view, ox, oy, s, label=None, hidden=True,
                 section_x=None, lw=0.7, extra=()):
        self.sh, self.ax, self.view, self.ox, self.oy, self.s = sheet, sheet.ax, view, ox, oy, s
        if shape is not None:
            vis, hid = D.project(shape, view)
            self._lines(vis, C_LINE, lw)
            if hidden:
                self._lines(hid, C_HID, 0.35, (0, (3, 2)))
        if section_x is not None:
            self.fill_section(shape, section_x)
        for shp, col, alpha in extra:
            self.fill_shape(shp, col, alpha)
        if label:
            self.label = label

    # ---- 座標
    def p(self, x, y, z):
        u, v = D.to2d((x, y, z), self.view)
        return np.array([self.ox + self.s * u, self.oy + self.s * v])

    def _lines(self, lines, color, lw, ls="solid"):
        segs = [np.c_[self.ox + self.s * ln[:, 0], self.oy + self.s * ln[:, 1]] for ln in lines]
        self.ax.add_collection(LineCollection(segs, colors=color, linewidths=lw, linestyles=ls,
                                              capstyle="round", zorder=3))

    def fill_section(self, shape, xc, color=C_SEC):
        """X=xc の切断面（X<xc を取り除いた形の切り口）を塗る"""
        tris = []
        for f in shape.faces().vals():
            n = f.normalAt()
            if abs(n.x) > 0.999 and abs(f.Center().x - xc) < 1e-3:
                vs, ts = f.tessellate(0.05)
                P = np.array([self.p(*v.toTuple()) for v in vs])
                tris += [P[list(t)] for t in ts]
        if tris:
            self.ax.add_collection(PolyCollection(tris, facecolors=color, edgecolors=color,
                                                  linewidths=0.2, zorder=1))
            self.ax.add_collection(PolyCollection(tris, facecolors="none", edgecolors="none",
                                                  hatch="////", zorder=1))

    def fill_shape(self, shape, color, alpha=0.35):
        """参考形状（基板・電池など）を薄く塗る（向こう側の面の投影）"""
        polys = []
        for f in shape.faces().vals():
            vs, ts = f.tessellate(0.1)
            P = np.array([self.p(*v.toTuple()) for v in vs])
            polys += [P[list(t)] for t in ts]
        self.ax.add_collection(PolyCollection(polys, facecolors=color, edgecolors="none",
                                              alpha=alpha, zorder=0.5))

    def title(self, text, x3=None, dy=8):
        lo, hi = self.bounds
        self.ax.text((lo[0] + hi[0]) / 2, hi[1] + dy, text, ha="center", fontsize=9.5, weight="bold")

    def set_bounds(self, pts3):
        P = np.array([self.p(*q) for q in pts3])
        self.bounds = (P.min(0), P.max(0))

    # ---- 寸法
    def dim(self, a3, b3, off, orient="h", text=None, pre="", suf="", tol=None, fs=FS):
        dim2(self.ax, self.p(*a3), self.p(*b3), off, orient, self.s, text, pre, suf, fs)

    def leader(self, at3, dx, dy, text, color=C_NOTE, fs=7, ha=None):
        leader2(self.ax, self.p(*at3), dx, dy, text, color, fs, ha)

    def cl(self, a3, b3, ext=3):
        a, b = self.p(*a3), self.p(*b3)
        d = (b - a) / (np.linalg.norm(b - a) + 1e-9)
        a, b = a - d * ext, b + d * ext
        self.ax.plot([a[0], b[0]], [a[1], b[1]], color=C_CL, lw=0.4, ls=(0, (8, 2, 1.5, 2)), zorder=2)

    def circle_cl(self, c3, r):
        c = self.p(*c3)
        rr = r * self.s + 1.5
        self.ax.plot([c[0] - rr, c[0] + rr], [c[1], c[1]], color=C_CL, lw=0.35, zorder=2)
        self.ax.plot([c[0], c[0]], [c[1] - rr, c[1] + rr], color=C_CL, lw=0.35, zorder=2)


def dim2(ax, a, b, off, orient, scale, text=None, pre="", suf="", fs=FS):
    """寸法線。orient: h=水平, v=垂直, a=2点に平行。off: 図面上のずらし量(mm, 符号で向き)"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if orient == "h":
        u = np.array([1.0, 0])
    elif orient == "v":
        u = np.array([0, 1.0])
    else:
        u = (b - a) / np.linalg.norm(b - a)
    n = np.array([-u[1], u[0]])
    la, lb = a @ n, b @ n
    lev = (max(la, lb) + off) if off > 0 else (min(la, lb) + off)
    qa, qb = a + (lev - la) * n, b + (lev - lb) * n
    sg = 1 if off > 0 else -1
    for p, q in ((a, qa), (b, qb)):
        if np.linalg.norm(q - p) > 0.8:
            s0 = p + sg * n * 0.8
            s1 = q + sg * n * 1.2
            ax.plot([s0[0], s1[0]], [s0[1], s1[1]], color=C_DIM, lw=0.3, zorder=4)
    val = abs((b - a) @ u) / scale
    ax.annotate("", xy=qa, xytext=qb, arrowprops=dict(arrowstyle="<|-|>", color=C_DIM, lw=0.45,
                                                      shrinkA=0, shrinkB=0, mutation_scale=5),
                zorder=4)
    t = text if text is not None else f"{pre}{f1(val)}{suf}"
    ang = math.degrees(math.atan2(u[1], u[0]))
    if ang > 90.1:
        ang -= 180
    if ang < -89.9:
        ang += 180
    m = (qa + qb) / 2 + sg * n * 0.6
    ax.text(m[0], m[1], t, fontsize=fs, color=C_DIM, rotation=ang, rotation_mode="anchor",
            ha="center", va="bottom" if sg > 0 else "top", zorder=5,
            bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.85))


def leader2(ax, at, dx, dy, text, color=C_NOTE, fs=7, ha=None):
    at = np.asarray(at, float)
    tp = at + np.array([dx, dy])
    ha = ha or ("left" if dx >= 0 else "right")
    ax.annotate(text, xy=at, xytext=tp, fontsize=fs, color=color, ha=ha, va="center",
                arrowprops=dict(arrowstyle="-|>", color=color, lw=0.45, mutation_scale=5,
                                shrinkA=1, shrinkB=0),
                bbox=dict(fc="white", ec=color, lw=0.4, boxstyle="round,pad=0.25"), zorder=6)
    ax.plot(*at, "o", ms=1.6, color=color, zorder=6)


def angle_mark(ax, c, r, a0, a1, text, fs=FS):
    t = np.radians(np.linspace(a0, a1, 30))
    ax.plot(c[0] + r * np.cos(t), c[1] + r * np.sin(t), color=C_DIM, lw=0.45, zorder=4)
    am = np.radians((a0 + a1) / 2)
    ax.text(c[0] + (r + 2.5) * np.cos(am), c[1] + (r + 2.5) * np.sin(am), text, fontsize=fs,
            color=C_DIM, ha="center", va="center", zorder=5,
            bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.85))


def half(shape, xc=0.0):
    """X<xc を取り除く（右側面から見た断面用）"""
    return shape.cut(L.box(-200, xc, -200, 200, -200, 300))


MAT = "PA12（MJF）黒染め"
GENERAL = ["寸法の単位は mm。指示のない寸法公差 ±0.3（MJF）。指示のない角は R1 以上。",
           "数値はモデル（lulune_case.py）から自動計算。パラメータを変えて再出力すると図も変わる。"]


# =====================================================================
# 台座
# =====================================================================
def sheet_base(pdf):
    base = L.make_base()
    sh = Sheet("台座（壁に VHB で貼る側）", "台座 lulune_base", "1", MAT, "1.6 : 1 / mm", "LU-01")
    s = 1.6
    Z0, Z1, HW = L.BASE_Z0, L.BASE_TOP, L.BASE_HW
    bt, hk_y = L.BASE_T, L.BASE_T + L.HOOK_SLOT + L.HOOK_LIP_T

    # 正面図（本体側から見る）
    fx, fy = 100, 68 - s * Z0
    fv = View(sh, base, "front", fx, fy, s)
    fv.set_bounds([(-HW, 0, Z0), (HW, 0, Z1)])
    fv.title("正面図（本体側から見る）", dy=12)
    fv.cl((0, 0, Z0), (0, 0, Z1))
    fv.dim((HW, 0, Z0), (-HW, 0, Z0), -11, "h")
    fv.dim((-HW, 0, Z0), (-HW, 0, Z1), -12, "v")
    fv.dim((L.HOOK_W / 2, 0, L.HOOK_LIP_TOP), (-L.HOOK_W / 2, 0, L.HOOK_LIP_TOP), 6, "h",
           suf="（フック幅）")
    fv.dim((L.BOSS_W / 2, 0, Z0), (-L.BOSS_W / 2, 0, Z0), -5, "h")
    gx = L.BAT_W / 2 + L.BAT_CLR
    za_, zb_ = L.BAT_ARM_Z
    fv.dim((-gx, 0, L.BAT_Z1), (gx, 0, L.BAT_Z1), 4, "h", suf="（電池ボックス 47 が入る）", fs=6.5)
    fv.leader((gx + 0.6, 0, zb_), -14, 8, f"電池ボックスを押さえるツメ ×4\n（腕 {f1(L.BAT_ARM_T)} 厚、爪の掛かり {f1(L.BAT_LIP)}）",
              ha="right")
    fv.leader((0, 0, L.BAT_Z0 - 1), -30, 10, "電池ボックスの受け（下端が乗る）", ha="right")
    fv.dim((-HW, 0, L.BAT_Z0), (-HW, 0, za_), 4, "v", fs=6.5)
    fv.dim((-HW, 0, za_), (-HW, 0, zb_), 4, "v", suf="（ツメ）", fs=6.5)
    fv.leader((-8, 0, L.HOOK_Z - 2), 36, -10, "上フック（本体の垂れ壁を受ける）")
    fv.leader((-L.BOSS_W / 2 + 1, 0, Z0 + L.BOSS_H - 1), 44, 6,
              f"下ボス {f1(L.BOSS_W)}×{f1(L.BOSS_D)}×高{f1(L.BOSS_H)}")
    fv.leader((-HW + 0.8, 0, Z1 - 0.8), 12, 4, "角 R3", ha="left")

    # 右側面図
    rx = fx + s * HW + 75
    rv = View(sh, base, "right", rx, fy, s)
    yt = L.BAT_Y0 + L.BAT_T + L.BAT_CLR
    rv.set_bounds([(0, yt + 1.6, Z0), (0, 0, Z1)])
    rv.title("右側面図", dy=12)
    rv.dim((0, 0, Z0), (0, bt, Z0), -6, "h")
    rv.dim((0, 0, Z0), (0, bt + L.BOSS_D, Z0), -13, "h")
    rv.dim((0, bt + L.BOSS_D, Z0), (0, bt + L.BOSS_D, Z0 + L.BOSS_H), -5, "v")
    rv.dim((0, 0, L.HOOK_LIP_TOP), (0, hk_y, L.HOOK_LIP_TOP), 6, "h")
    rv.dim((0, hk_y, L.HOOK_Z), (0, hk_y, L.HOOK_LIP_TOP), -5, "v")
    rv.dim((0, hk_y, L.HOOK_Z - L.HOOK_ARM_T), (0, hk_y, L.HOOK_Z), -5, "v")
    rv.leader((0, bt + L.HOOK_SLOT / 2, L.HOOK_Z + 1.5), 18, 16,
              f"フックのすき間 {f1(L.HOOK_SLOT)}\n（本体の垂れ壁が入る）", ha="left")
    rv.leader((0, 0, 95), -10, 0, "裏面＝VHB 面（平ら）", ha="right")
    rv.dim((0, 0, L.BAT_ARM_Z[1] + L.BAT_ARM_W / 2), (0, yt + 1.6, L.BAT_ARM_Z[1] + L.BAT_ARM_W / 2), 8, "h", fs=6.5,
           suf="（ツメの高さ）")

    # 上面図・下面図
    tx = rx + 115
    tv = View(sh, base, "top", tx, 262, s)
    tv.set_bounds([(-HW, 0, 0), (HW, hk_y, 0)])
    tv.title("上面図（図の上＝壁側）", dy=5)
    tv.dim((HW, 0, 0), (HW, hk_y, 0), -6, "v")
    tv.dim((L.HOOK_W / 2, hk_y, 0), (-L.HOOK_W / 2, hk_y, 0), -6, "h")

    bv = View(sh, base, "bottom", tx, 186, s)
    bv.set_bounds([(-HW, 0, 0), (HW, bt + L.BOSS_D, 0)])
    bv.title("下面図（図の上＝本体側）", dy=5)
    bv.circle_cl((0, L.BOSS_Y, 0), L.INSERT_D / 2)
    bv.dim((-L.BOSS_W / 2, 0, Z0), (-L.BOSS_W / 2, L.BOSS_Y, Z0), -8, "v")
    bv.leader((0.6, L.BOSS_Y + 0.6, Z0), 26, -14,
              f"M3 インサート下穴 φ{f1(L.INSERT_D)} 深さ{f1(L.INSERT_L)}\n入口 C0.5、奥は φ{f1(L.SCREW_CLR)} 貫通")

    # 背面図（VHB 面）
    kv = View(sh, base, "back", tx, 64 - 0.9 * Z0, 0.9)
    kv.set_bounds([(-HW, 0, Z0), (HW, 0, Z1)])
    kv.title("背面図（VHB 面）0.9 : 1", dy=4)
    kv.leader((0, 0, 60), 18, 30, "全面に VHB を貼る（穴なし）")

    sh.notes(GENERAL + [
        "M3×5.7 熱圧入インサート（真鍮）を下から入れる。はんだごて 220℃ 前後でゆっくり押し込む。",
        "パッキンはなし。雨は本体のひさしと、台座を覆う本体のふちで防ぎ、下から抜く。",
        "電池ボックスは底を台座に当て、開いた面を正面側に向けて押し込む（左右のツメ 4 個でカチッ）。電池交換は本体を外して、台座に付けたまま。",
        "裏面全体に 3M VHB 5952（1.1mm）。脱脂＋プライマー、圧着後 24 時間は本体を付けない。",
    ], x=10, y=40)
    sh.save("10_drawing_base.png", pdf)



# =====================================================================
# 本体
# =====================================================================
def _body_cache():
    if not hasattr(_body_cache, "b"):
        _body_cache.b = L.make_body()
    return _body_cache.b


def sheet_body_outside(pdf):
    body = _body_cache()
    s = 1.6
    sh = Sheet("本体 ①　外から見た形・中央の断面", "本体 lulune_body", "1", MAT, "1.6 : 1 / mm", "LU-02")
    H, W2 = L.BODY_H, L.BODY_W / 2
    oy = 64
    s_led = L.S_ANT_BOT + L.LED_S_BELOW_ANT
    s_nfc = (L.S_ANT_TOP + L.S_ANT_BOT) / 2

    # ---- 正面図
    fv = View(sh, body, "front", 95, oy, s, hidden=False)
    fv.set_bounds([(-W2, 0, 0), (W2, 0, H)])
    fv.title("正面図", dy=14)
    fv.cl((0, 0, 0), (0, 0, H))
    fv.dim((W2, 0, 0), (-W2, 0, 0), -9, "h")
    fv.dim((-W2, L.Y_V, 0), (-W2, L.Y_V, H), -10, "v")
    fv.dim((-W2, L.Y_V, 0), (-W2, L.Y_V, L.Z_SE), -2, "v", suf="（折れ目）")
    fv.dim((W2, 0, L.ZFT), (W2, 0, H), 5, "v")
    _, _, zl = L.fp(s_led, 0)
    fv.dim((W2, 0, 0), (W2, 0, zl), 13, "v", suf="（LED）")
    fv.dim((W2, 0, 0), (W2, 0, L.LOGO_Z), 5, "v")
    _, _, za = L.fp(s_nfc - L.NFC_STICKER / 2, 0)
    _, _, zb = L.fp(s_nfc + L.NFC_STICKER / 2, 0)
    fv.dim((L.NFC_STICKER / 2, 0, za), (-L.NFC_STICKER / 2, 0, za), 4, "h",
           text=f"{f1(L.NFC_STICKER)}（斜面上で {f1(L.NFC_STICKER)}×{f1(L.NFC_STICKER)} R5）")
    fv.dim((L.SLIT_L / 2, 0, zl), (-L.SLIT_L / 2, 0, zl), -4, "h", fs=6.5)
    fv.dim((L.LOGO_STICKER[0] / 2, 0, L.LOGO_Z - 6), (-L.LOGO_STICKER[0] / 2, 0, L.LOGO_Z - 6), -3, "h", fs=6.5)
    fv.leader((-W2 + 12, 0, (za + zb) / 2), 50, 30,
              f"NFC ステッカー凹み 深さ{f1(L.STICKER_DEPTH)}\n（ここの肉厚 {f1(L.WALL_FRONT - L.STICKER_DEPTH)}、裏にアンテナ）")
    fv.leader((-L.SLIT_L / 2 + 2, 0, zl), 52, 12, f"LED スリット {f1(L.SLIT_L)}×{f1(L.SLIT_W)}（貫通）", ha="left")
    fv.leader((-L.LOGO_STICKER[0] / 2 + 3, 0, L.LOGO_Z + 3), 50, 10,
              f"ロゴ ステッカー凹み {f1(L.LOGO_STICKER[0])}×{f1(L.LOGO_STICKER[1])} R3 深さ{f1(L.STICKER_DEPTH)}")
    fv.leader((-W2 + 6, 0, L.Z_SE + 2), 50, 0, f"折れ目（R{f1(L.CREASE_R)} でなめらかに曲がる）")
    fv.leader((-W2 + 8, 0, H - 1), 50, 6, f"ひさし（{f1(L.HOOD_OVER)} 張り出し）")

    # ---- 右側面図（外形）
    rx = 95 + s * W2 + 30 + s * L.Y_V
    rv = View(sh, body, "right", rx, oy, s, hidden=False)
    rv.set_bounds([(0, L.Y_V, 0), (0, 0, H)])
    rv.title("右側面図", dy=14)
    rv.dim((0, L.SB, 0), (0, L.Y_V, 0), -9, "h")
    rv.dim((0, L.SB, H), (0, L.Y_HOOD, H), 5, "h")
    c = rv.p(0, L.Y_V, L.Z_SE)
    angle_mark(sh.ax, c, 22, 90 - L.TILT_DEG, 90, f"{f1(L.TILT_DEG)}°")
    sh.ax.plot([c[0], c[0]], [c[1], c[1] + 26], color=C_DIM, lw=0.3, ls=(0, (2, 2)))
    rv.leader((0, L.SB, 22), -6, -8, "背面は開いている\n（台座がふたになる）", ha="right")
    sh.ax.text(rv.p(0, L.Y_V, 0)[0] - 4, oy - 17,
               f"金属面からの奥行き {f1(L.Y_V + L.VHB_T)}\n（VHB {f1(L.VHB_T)} を含む）",
               fontsize=6.5, color=C_DIM)

    # ---- 断面 A-A（X=0）
    ax_ = rx + 30 + s * L.Y_V
    av = View(sh, half(body, 0.0), "right", ax_, oy, s, hidden=False, section_x=0.0)
    av.set_bounds([(0, L.Y_V, 0), (0, 0, H)])
    av.title("断面 A-A（中央 X=0）", dy=14)
    av.dim((0, L.YFT, L.ZFT), (0, L.Y_HOOD, L.ZFT), 14, "h", fs=6.5)
    av.dim((0, L.Y_HOOD, L.ZFT), (0, L.Y_HOOD, L.BODY_H - L.HOOD_EDGE), -4, "v", fs=6.5)
    av.dim((0, L.Y_V, L.WALL), (0, L.Y_V, 0), -4, "v", fs=6.5)
    av.leader(L.fp(s_nfc, L.WALL_FRONT / 2), 22, 16, f"正面の肉厚 {f1(L.WALL_FRONT)}\n（凹み部 {f1(L.WALL_FRONT - L.STICKER_DEPTH)} で均一）",
              ha="left")
    av.leader(L.fp(L.PCB_TOP_S - 0.6, L.K_PCB_B), -14, 14, "スナップ爪（上）", ha="right")
    av.leader(L.fp(L.S_PCB_END + 0.6, L.K_PCB_B), 22, 6, "スナップ爪（下）", ha="left")
    av.leader((0, L.BASE_T + L.HOOK_RIB_BACK + 1, L.HOOK_Z + 1), -10, -20,
              "垂れ壁\n（台座フックに掛かる）", ha="right")
    av.leader((0, L.BOSS_Y + 4, L.PAD_H - 0.5), 22, -18,
              f"下ねじ座：φ{f1(L.SCREW_CLR)} 穴、\nざぐり φ{f1(L.HEAD_D)} 深さ{f1(L.HEAD_RECESS)}", ha="left")
    av.leader((0, L.Y_V - 1, 40), -14, 10, f"肉厚 {f1(L.WALL)}（側面・天面・底面・下の正面）", ha="right")

    sh.notes(GENERAL + [
        f"正面の上半分はアンテナの部分だけ {f1(L.TILT_DEG)}° 上向き。ひさし {f1(L.HOOD_H)} で雨を前へ流す（天面は前下がり）。",
        "ステッカーは金属箔なしのインク印刷品。凹みにぴったり貼ると面一（つらいち）になる。",
        "LED スリットの裏には PET 拡散フィルム 40×6 を貼る（凹みあり、本体②参照）。",
    ], x=10, y=40)
    sh.save("11_drawing_body_outside.png", pdf)


def sheet_body_inside(pdf):
    body = _body_cache()
    s = 1.6
    sh = Sheet("本体 ②　裏（壁側）から見た中・上面・下面", "本体 lulune_body", "1", MAT, "1.6 : 1 / mm",
               "LU-03")
    H, W2 = L.BODY_H, L.BODY_W / 2
    oy = 64
    # ---- 背面図（壁側から見る、中が見える）
    bx = 110
    bv = View(sh, body, "back", bx, oy, s, hidden=False, lw=0.55)
    bv.set_bounds([(-W2, 0, 0), (W2, 0, H)])
    bv.title("背面図（壁側から見る＝中身が見える）", dy=14)
    bv.cl((0, 0, 0), (0, 0, H))
    bv.dim((-W2, 0, 0), (W2, 0, 0), -9, "h")
    bv.dim((-L.INNER_HW, 0, 30), (L.INNER_HW, 0, 30), 0, "h", suf="（内のり）", fs=6.5)
    bv.dim((-L.INNER_HW + L.LEDGE_W, 0, 60), (L.INNER_HW - L.LEDGE_W, 0, 60), 0, "h",
           suf=f"（入口：基板 {f1(L.PCB_W)} が通る）", fs=6.5)
    bv.dim((-L.HOOK_W / 2 + 1, 0, L.HOOK_Z), (L.HOOK_W / 2 - 1, 0, L.HOOK_Z), -4, "h", suf="（垂れ壁）", fs=6.5)
    bv.leader((-10, 0, L.HOOK_Z + 2), -40, 16, "垂れ壁：台座のフックに上から掛ける", ha="right")
    bv.leader((-L.INNER_HW + 1, 0, 90), -18, 0,
              f"座面（台座に当たる）\n幅{f1(L.LEDGE_W)}", ha="right")
    bv.leader((0, 0, L.PAD_H), 30, -14,
              f"ねじ座（底から M3 いたずら防止ねじ）", ha="left")
    bv.leader((L.TAB_X, 0, L.fp(L.PCB_TOP_S - 1, 0)[2]), 22, 8, f"スナップ爪 上 ±{f1(L.TAB_X)}", ha="left")
    bv.leader((L.TAB_X_BOT, 0, L.fp(L.S_PCB_END + 1, 0)[2]), 30, 4, f"スナップ爪 下 ±{f1(L.TAB_X_BOT)}",
              ha="left")
    bv.leader((L.SPK_XC + 8, 0, L.WALL + 2), -30, -14, "スピーカーの位置決め L 字 ×4", ha="right")

    # ---- 上面図
    tx = 285
    tv = View(sh, body, "top", tx, 260, s, hidden=False)
    tv.set_bounds([(-W2, 0, 0), (W2, L.Y_HOOD, 0)])
    tv.title("上面図（図の上＝壁側）", dy=5)
    tv.dim((W2, L.SB, 0), (W2, L.Y_HOOD, 0), 6, "v")
    tv.leader((0, L.Y_HOOD - 2, 0), 30, -8, f"天面は前へ約{f1(math.degrees(math.atan(L._K_TOP)))}° 下がる", ha="left")

    # ---- 下面図
    dv = View(sh, body, "bottom", tx, 120, s, hidden=False)
    dv.set_bounds([(-W2, 0, 0), (W2, L.Y_V, 0)])
    dv.title("下面図（図の上＝正面側）", dy=6)
    dv.dim((-W2, L.SB, 0), (W2, L.SB, 0), -6, "h")
    dv.dim((-W2, L.SB, 0), (-W2, L.Y_V, 0), -8, "v")
    dv.circle_cl((0, L.BOSS_Y, 0), L.HEAD_D / 2)
    dv.dim((W2, L.SB, 0), (W2, L.BOSS_Y, 0), 8, "v", fs=6.5)
    dv.leader((0, L.BOSS_Y - 1.7, 0), 6, -24,
              f"いたずら防止ねじ穴 φ{f1(L.SCREW_CLR)}\nざぐり φ{f1(L.HEAD_D)} 深さ{f1(L.HEAD_RECESS)}", ha="left")
    spk_yc = max(L.BOSS_Y + L.PAD_R, L.BASE_T + L.BOSS_D) + 0.8 + L.SPK_Y / 2
    dv.leader((L.SPK_XC - 6, spk_yc + 2, 0), 34, 14,
              "音孔 φ1.5×8（4mm ピッチ）\n内側に防水通気膜を貼る", ha="left")
    dv.dim((L.SPK_XC, spk_yc, 0), (0, spk_yc, 0), 9, "h", fs=6.5)
    dv.leader((12, L.SB + 1.4, 0), -6, -16, "水抜き 長穴 5×1.6 ×4", ha="right")
    dv.leader((L.INNER_HW - 3, L.Y_V - L.WALL - 2.5, 0), -4, 16, "水抜き φ2.4 ×2", ha="right")

    sh.notes(GENERAL + [
        "基板は 1 枚。スナップ爪 4 個だけで斜面に固定（ねじ・金属なし）。",
        "中は基板だけ（電池ボックスは台座側に固定）。基板は裏の入口からまっすぐ入れて斜面に押し当てる。",
        "固定は底のいたずら防止ねじ 1 本だけ（台座の M3 インサートに入る）。",
    ], x=10, y=40)
    sh.save("12_drawing_body_inside.png", pdf)


def multi(sheet, parts, view, ox, oy, s, xc):
    """複数部品の断面（X=xc で切る）を色分けして描く。parts = [(shape, 色)]"""
    v = View(sheet, None, view, ox, oy, s)
    for shp, col in parts:
        hv = half(shp, xc)
        vis, _ = D.project(hv, view)
        v._lines(vis, C_LINE, 0.6)
        v.fill_section(hv, xc, col)
    return v


# =====================================================================
# 組み立て断面（アンテナ距離など）
# =====================================================================
def sheet_assembly(pdf):
    sh = Sheet("組み立て状態の断面（アンテナと金属の距離・中の配置）", "組み立て（参考）", "—",
               "本体・台座 PA12 / 他は購入品", "1.6 : 1 / mm", "LU-04")
    base, body = L.make_base(), _body_cache()
    metal = L.box(-40, 40, -L.VHB_T - 2, -L.VHB_T, -6, L.BODY_H + 6)
    vhb = L.box(-L.BASE_HW, L.BASE_HW, -L.VHB_T, 0, L.BASE_Z0, L.BASE_TOP)
    parts = [(metal, "#c9ced3"), (vhb, "#e8d9a8"), (base, "#b7c4cc"), (body, C_SEC),
             (L.make_bat_ref(), "#e9cf9f"), (L.make_pcb_ref(), "#9fd3b0"), (L.make_ferrite_ref(), "#555555"),
             (L.make_antback_ref(), "#9cc3dc")]
    s = 1.6
    ox, oy = 150, 64
    v = multi(sh, parts, "right", ox, oy, s, 0.0)
    v.set_bounds([(0, L.Y_V, 0), (0, -L.VHB_T - 2, L.BODY_H)])
    v.title("断面 A-A（中央 X=0）", dy=14)
    _, ya, za = L.fp(L.S_ANT_TOP, L.K_PCB_B)
    _, yb, zb = L.fp(L.S_ANT_BOT, L.K_PCB_B)
    v.dim((0, -L.VHB_T, za), (0, ya, za), 6, "h", suf="（アンテナ上端～金属）")
    v.dim((0, -L.VHB_T, zb), (0, yb, zb), 4, "h", suf="（アンテナ下端～金属）")
    _, ye, ze = L.fp(L.S_PCB_END, L.K_PCB_B)
    v.dim((0, -L.VHB_T, ze), (0, ye, ze), -4, "h", suf="（ESP32 アンテナ～金属）")
    v.dim((0, -L.VHB_T, 0), (0, L.Y_V, 0), -9, "h", suf="（金属面からの奥行き）")
    v.dim((0, L.Y_V, 0), (0, L.Y_V, L.BODY_H), 10, "v")
    v.dim((0, L.Y_V, L.BAT_Z1), (0, L.Y_V, zb), 4, "v", fs=6.5)
    v.leader((0, -L.VHB_T - 1, 30), 14, 0, "① 金属面", ha="left")
    v.leader((0, -0.5, 100), 14, 0, "② VHB 5952", ha="left")
    v.leader((0, 1.5, 70), 14, 0, "③ 台座", ha="left")
    v.leader(L.fp(30, 0.8), 22, 8, "④ 本体", ha="left")
    v.leader(L.fp(25, L.K_PCB_F + 0.8), 22, 22, "⑤ 基板（1 枚、斜面、スナップ爪で固定）", ha="left")
    v.leader(L.fp(35, L.K_PCB_B + 0.15), -30, 14, "⑥ フェライト 0.3", ha="right")
    v.leader(L.fp(L.S_PCB_END - 8, L.K_PCB_B + 2), 34, 26, "⑦ 基板の裏の部品（ESP32・PN7161・コネクタ）", ha="left")
    v.leader((0, L.BAT_Y0 + L.BAT_T / 2, 28), -40, -10, "⑧ 電池ボックス 単3×3（ツメで台座に固定）", ha="right")
    v.leader((0, L.BASE_T + 1, 117), -30, 14, "上フック（台座）＋垂れ壁（本体）", ha="right")
    v.leader((0, L.BOSS_Y, 3), -38, -12, "いたずら防止ねじ M3×10（下から）", ha="right")

    tx, ty = 290, 262
    sh.ax.text(tx, ty, "■ 部品と寸法", fontsize=8.5, va="top", weight="bold")
    rows = [
        ("①", "郵便受けの金属面", "—"),
        ("②", "3M VHB 5952", f"厚さ {f1(L.VHB_T)}"),
        ("③", "台座（LU-01）", f"{f1(2 * L.BASE_HW)}×{f1(L.BASE_TOP - L.BASE_Z0)}×{f1(L.BASE_T)}"),
        ("④", "本体（LU-02, 03）", f"{f1(L.BODY_W)}×{f1(L.BODY_H)}×{f1(L.Y_V + L.VHB_T)}"),
        ("⑤", "基板（LU-05）", f"{f1(L.PCB_W)}×{f1(L.PCB_L)}×{f1(L.PCB_T)}"),
        ("⑥", "フェライトシート", f"{f1(L.ANT_SIZE + 2)}×{f1(L.ANT_SIZE + 1)}×{f1(L.FERRITE_T)}"),
        ("⑦", "基板裏の部品", f"高さ {f1(L.ANT_BACK_MAX)} 以下"),
        ("⑧", "電池ボックス YFFSFDC 単3×3", f"{f1(L.BAT_W)}×{f1(L.BAT_L)}×{f1(L.BAT_T)}"),
    ]
    for i, r in enumerate(rows):
        y = ty - 8 - i * 5.4
        for t, w in zip(r, (0, 7, 72)):
            sh.ax.text(tx + w, y, t, fontsize=7.3, va="center")
    ty2 = ty - 60
    sh.ax.text(tx, ty2, "■ 色", fontsize=8.5, va="top", weight="bold")
    for i, (c, n) in enumerate([(C_SEC, "本体"), ("#b7c4cc", "台座"), ("#9fd3b0", "基板"),
                                ("#9cc3dc", "基板裏の部品"), ("#e9cf9f", "電池ボックス"), ("#e8d9a8", "VHB")]):
        x = tx + (i % 3) * 38
        y = ty2 - 9 - (i // 3) * 6
        sh.ax.add_patch(Rectangle((x, y - 1.8), 6, 3.6, fc=c, ec="#555", lw=0.3))
        sh.ax.text(x + 8, y, n, fontsize=7.2, va="center")
    sh.notes([
        f"NFC アンテナ～金属：上端 {f1(ya + L.VHB_T)} / 下端 {f1(yb + L.VHB_T)}（目標 10〜15 を上端で満たす。下端は斜めなので遠くなる）。",
        f"アンテナの真裏にフェライト（金属の影響を減らす）。アンテナ下端は電池ボックス上端より {f1(L.BAT_Z1 - zb)} 下"
        "（重なるのはボックス端のばね・樹脂）。",
        f"ESP32 のアンテナは基板の下端（金属から {f1(ye + L.VHB_T)}、NFC アンテナから"
        f" {f1(L.S_PCB_END - L.S_ANT_BOT - L.ESP_ANT_L)} 離れる）。",
        "本体・台座・基板・電池の相互干渉はモデル上すべて 0（out/check_report.txt）。",
    ], x=10, y=40, title="ポイント")
    sh.save("13_drawing_assembly_section.png", pdf)


# =====================================================================
# 基板（1 枚、寸法入り）
# =====================================================================
def sheet_pcb(pdf):
    sh = Sheet("基板（1 枚）の外形と部品配置", "基板 lulune_board", "1", "FR-4 1.6t（2 層）",
               "2.3 : 1 / mm", "LU-05")
    ax = sh.ax
    s = 2.3
    W, Lb = L.PCB_W, L.PCB_L

    def rr(x0, y0, w, h, r, **kw):
        ax.add_patch(FancyBboxPatch((x0 + r, y0 + r), w - 2 * r, h - 2 * r,
                                    boxstyle=f"round,pad={r}", **kw))

    def rect(x0, y0, w, h, ec, ls="-", fc="none", lw=0.6):
        ax.add_patch(Rectangle((x0, y0), w, h, ec=ec, fc=fc, lw=lw, ls=ls))

    Y = lambda sv: L.S_PCB_END - sv  # noqa: E731
    a0 = (W - L.ANT_SIZE) / 2
    yl = Y(L.S_ANT_BOT + L.LED_S_BELOW_ANT)
    e0 = W / 2 - L.ESP_W / 2

    for side, ox in (("front", 40), ("back", 250)):
        oy = 62
        P = lambda x, y, ox=ox: np.array([ox + s * x, oy + s * y])  # noqa: E731
        rr(ox, oy, s * W, s * Lb, s * L.PCB_R, fc="#eaf5ee", ec=C_LINE, lw=0.9)
        # 裏面図は左右反転（裏から見た向き）
        fx = (lambda x: x) if side == "front" else (lambda x: W - x)

        def R2(x0, y0, w, h, *a, **k):
            xa = fx(x0) if side == "front" else fx(x0 + w)
            rect(*P(xa, y0), s * w, s * h, *a, **k)
        if side == "front":
            R2(a0, Y(L.S_ANT_BOT), L.ANT_SIZE, L.ANT_SIZE, "#2e7d32", lw=0.9)
            for sx in (-1, 1):
                ax.add_patch(plt.Circle(P(W / 2 + sx * L.LED_X, yl), s * L.LED_HOLE_D / 2, fc="white", ec=C_LINE,
                                        lw=0.7))
            ax.text(*(P(W / 2, Lb) + [0, 12]), "表面（外側＝ステッカー側から見る）", ha="center", fontsize=9.5,
                    weight="bold")
        else:
            R2(a0 - 1, Y(L.S_ANT_BOT + 1), L.ANT_SIZE + 2, L.ANT_SIZE + 1, "#555", fc="#d9d9d9")
            R2(1, 1.5, W - 2, Y(L.S_ANT_BOT + 1) - 1.5, "#00838f", ls="--")
            R2(e0, 0, L.ESP_W, L.ESP_L, "#3949ab", fc="#dfe3f7")
            R2(e0 - 1, 0, L.ESP_W + 2, L.ESP_ANT_L, C_NOTE, ls="--")
            R2(3, 6, 6, 5, "#6d4c41", fc="#efe0d6")
            R2(W - 14, 9, 8, 8, "#6d4c41", fc="#efe0d6")
            R2(W - 6, 3, 3, 6, "#6d4c41", fc="#efe0d6")
            R2(3, 13, 5, 3.5, "#6d4c41", fc="#efe0d6")
            for sx in (-1, 1):
                R2(W / 2 + sx * L.LED_X - 1.6, yl - 0.8, 3.2, 1.6, "#c49000", fc="#ffe9a8")
            R2(4, Y(L.S_ANT_BOT + 3) - 5, 5, 5, "#00695c", fc="#c8ebe4")
            ax.text(*(P(W / 2, Lb) + [0, 12]), "裏面（壁側から見る＝左右反転）", ha="center", fontsize=9.5,
                    weight="bold")
        for sx in (-1, 1):
            R2(W / 2 + sx * L.TAB_X - L.TAB_W / 2 - 0.5, Lb - 1.5, L.TAB_W + 1, 1.5, "#a020a0", fc="#f3d6f3")
            R2(W / 2 + sx * L.TAB_X_BOT - L.TAB_W / 2 - 0.5, 0, L.TAB_W + 1, 1.5, "#a020a0", fc="#f3d6f3")
        dim2(ax, P(0, 0), P(W, 0), -10, "h", s)
        if side == "front":
            dim2(ax, P(0, 0), P(0, Lb), 10, "v", s)
            dim2(ax, P(a0, Y(L.S_ANT_TOP)), P(a0 + L.ANT_SIZE, Y(L.S_ANT_TOP)), 5, "h", s, suf="（NFC アンテナ）")
            dim2(ax, P(W, Lb), P(W, Y(L.S_ANT_TOP)), -4, "v", s, fs=6.5)
            dim2(ax, P(W, Y(L.S_ANT_BOT)), P(W, Y(L.S_ANT_TOP)), -12, "v", s)
            dim2(ax, P(W, 0), P(W, Y(L.S_ANT_BOT)), -4, "v", s)
            dim2(ax, P(0, Y(L.S_ANT_BOT)), P(a0, Y(L.S_ANT_BOT)), -4, "h", s, fs=6.5)
            dim2(ax, P(W / 2 - L.LED_X, yl), P(W / 2 + L.LED_X, yl), 6, "h", s, fs=6.5, suf="（LED 穴の中心）")
            dim2(ax, P(0, 0), P(0, yl), 18, "v", s, fs=6.5)
            leader2(ax, P(W / 2 + L.LED_X, yl), 18, -18, f"LED の穴 φ{f1(L.LED_HOLE_D)} ×2\n（裏の LED の光が通る。スリットの真裏）")
            leader2(ax, P(W / 2 + L.TAB_X, Lb - 0.75), 14, 8, "スナップ爪の掛かり 0.9\n（部品・配線なし）")
            leader2(ax, P(a0 + 4, Y(L.S_ANT_TOP) - 20), 26, 0, "NFC アンテナ（銅のパターン）\n表面は部品なし")
        else:
            P2 = P
            dim2(ax, P2(fx(e0), L.ESP_L), P2(fx(e0 + L.ESP_W), L.ESP_L), 5, "h", s, fs=6.5)
            dim2(ax, P2(fx(e0 + L.ESP_W), 0), P2(fx(e0 + L.ESP_W), L.ESP_L), 4, "v", s, fs=6.5)
            items = [
                ((fx(W / 2), Y(L.S_ANT_TOP) - 20), 150, "フェライト 47×46×0.3\n（アンテナの真裏に貼る）"),
                ((fx(2), Y(L.S_ANT_BOT + 1) - 1), 112, f"部品の帯（高さ {f1(L.ANT_BACK_MAX)} 以下）"),
                ((fx(6.5), Y(L.S_ANT_BOT + 3) - 2.5), 100, "PN7161（NFC）＋整合回路\nアンテナのすぐ下"),
                ((fx(W / 2), 14), 86, "ESP32-WROOM-32D-N16（Wi-Fi/BLE）\nアンテナ側を基板の下端に"),
                ((fx(W - 10), 13), 72, "音声アンプ MAX98357A（I2S）\n＋スピーカーの線のパッド"),
                ((fx(6), 8.5), 60, "電源（昇降圧 3.3V）"),
                ((fx(W - 4.5), 6), 34, "電池の線をはんだ付けするパッド"),
                ((fx(5.5), 14.75), 20, "書き込み用パッド（UART：TX・RX・EN・IO0）"),
                ((fx(W / 2 + L.LED_X), yl), 128, "LED ×2（リバースマウント）"),
                ((fx(W / 2 + 6), 2), 48, f"ESP32 アンテナの下は\n銅箔・部品なし（下端から {f1(L.ESP_ANT_L)}）"),
            ]
            for (x, y), ty, t in items:
                pt = P2(x, y)
                leader2(ax, pt, 238 - pt[0], ty - pt[1] + 30, t, ha="right")
    sh.notes([
        "片面実装：部品はすべて裏面（壁側）。表面は NFC アンテナの銅パターンとシルクだけ。スナップ爪 4 個で固定（ねじなし）。",
        f"裏面：アンテナの真裏はフェライトだけ（部品なし）。部品はその下の帯に（高さ {f1(L.ANT_BACK_MAX)} 以下）。"
        f"LED は裏面リバースマウントで φ{f1(L.LED_HOLE_D)} の穴から表へ光る。",
        "ESP32 のアンテナは基板の下端（NFC アンテナと金属の両方から一番遠い場所）。部品の位置は目安で、配線しやすいように動かしてよい。",
        "KiCad 用の外形は out/lulune_pcb_outline.dxf（表面から見た向き、原点＝左下）。",
    ], x=10, y=40, title="仕様")
    sh.save("14_drawing_pcbs.png", pdf)

def main():
    plt.rcParams["font.family"] = ["IPAGothic", "DejaVu Sans"]
    plt.rcParams["hatch.linewidth"] = 0.3
    plt.rcParams["hatch.color"] = "#8a96a0"
    os.makedirs(DOCS, exist_ok=True)
    which = sys.argv[1:]
    with PdfPages(os.path.join(OUT, "lulune_drawings.pdf")) as pdf:
        for name, fn in SHEETS:
            if not which or name in which:
                fn(pdf)
                print("ok", name)


SHEETS = [("base", sheet_base), ("body1", sheet_body_outside), ("body2", sheet_body_inside),
          ("asm", sheet_assembly), ("pcb", sheet_pcb)]

if __name__ == "__main__":
    main()
