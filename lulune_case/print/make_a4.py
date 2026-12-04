"""端末の実寸図（A4・100% で印刷）：正面図・側面図・ステッカー（実寸）"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import lulune_case_r30 as C  # noqa: E402

font_manager.fontManager.addfont("/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf")
plt.rcParams["font.family"] = "IPAGothic"

W, H = 210.0, 297.0
fig = plt.figure(figsize=(W / 25.4, H / 25.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.set_aspect("equal")
ax.axis("off")
LW = 0.8
ST = dict(fill=False, lw=LW, ec="#c0392b", ls="--")   # ステッカーの位置（赤い点線）


def T(x, y, s, size=7, **k):
    ax.text(x, y, s, fontsize=size, **k)


T(12, 284, "Lulune 端末 実寸図", 14, weight="bold")
T(12, 278, "A4・「実際のサイズ（100%）」で印刷。下の 100mm の線を定規で確認してください。", 7.5)

# ---------- 正面図（見る人から見た向き。ケースの +X が左） ----------
CX, Z0 = 62.0, 108.0


def F(X, Z):
    return CX - X, Z0 + Z


bw, bh = C.BODY_W, C.BODY_H
ax.add_patch(FancyBboxPatch(F(bw / 2, 0), bw, bh, boxstyle="round,pad=0,rounding_size=1.2", fill=False, lw=1.2))
for z, ls in ((C.ZFT, "-"), (C.Z_SE, ":")):
    ax.plot([CX - bw / 2, CX + bw / 2], [Z0 + z] * 2, lw=0.5, ls=ls, color="#555")
T(CX - bw / 2 - 2, Z0 + (C.ZFT + bh) / 2, "ひさし", 6, ha="right", va="center")
T(CX - bw / 2 - 2, Z0 + (C.Z_SE + C.ZFT) / 2, "斜面 18°", 6, ha="right", va="center")
T(CX - bw / 2 - 2, Z0 + C.Z_SE / 2, "垂直面", 6, ha="right", va="center")

# NFC（斜面：正面から見ると縦が cos18° で少し縮む）
ax0, ax1, ay0, ay1 = C.MOD_ANT
ss, xa = C.mod_sx((ax0 + ax1) / 2, (ay0 + ay1) / 2)
n = C.NFC_STICKER / 2
pts = [F(C.fp(ss + ds, 0, xa + dx)[0], C.fp(ss + ds, 0, xa + dx)[2])
       for ds, dx in ((-n, -n), (-n, n), (n, n), (n, -n))]
ax.add_patch(Polygon(pts, closed=True, **ST))
nx, nz = F(xa, C.fp(ss, 0, xa)[2])
T(nx, nz, "① NFC\n40×40", 7, ha="center", va="center", color="#c0392b")
# ボタン・マイク・LED・ロゴ
bx, bz = C.pcb_xz(*C.PCB_INFO["btn"])
ax.add_patch(Circle(F(bx, bz), C.BTN_STICKER_D / 2, **ST))
T(*F(bx, bz), "② ボタン\nφ18", 6.5, ha="center", va="center", color="#c0392b")
mx, mz = C.pcb_xz(C.PCB_INFO["mic"][0], C.PCB_INFO["mic"][1] + C.PCB_INFO["mic_port_dy"])
ax.add_patch(Circle(F(mx, mz), C.MIC_HOLE_D / 2, fill=True, color="k"))
T(F(mx, mz)[0] + 2, F(mx, mz)[1] - 1, "マイク穴（ふさがない）", 5.5, va="center")
lx, lz = F(0, C.LED_Z)
ax.add_patch(Rectangle((lx - C.SLIT_L / 2, lz - C.SLIT_W / 2), C.SLIT_L, C.SLIT_W, fill=True, color="#333"))
T(lx, lz + 2, "LED スリット", 5.5, ha="center")
ox, oz = F(0, C.SPK_ZC)
lw_, lh_ = C.LOGO_STICKER
ax.add_patch(FancyBboxPatch((ox - lw_ / 2, oz - lh_ / 2), lw_, lh_, boxstyle="round,pad=0,rounding_size=3", **ST))
T(ox, oz, "③ ロゴ 50×14", 7, ha="center", va="center", color="#c0392b")
T(CX, Z0 - 6, f"正面  幅 {bw:.0f} × 高さ {bh:.0f} mm", 8, ha="center")

# ---------- 側面図（左が壁） ----------
SX = 112.0
prof = [(C.SB, 0), (C.Y_V, 0), (C.Y_V, C.Z_SE), (C.YFT, C.ZFT), (C.Y_HOOD, C.ZFT),
        (C.Y_HOOD, bh - C.HOOD_EDGE), (C.SB, bh)]
ax.add_patch(Polygon([(SX + y + C.VHB_T, Z0 + z) for y, z in prof], closed=True, fill=False, lw=1.2))
ax.add_patch(Rectangle((SX, Z0 + C.BASE_Z0), C.VHB_T + C.BASE_T, C.BASE_TOP - C.BASE_Z0, fill=True, color="#bbb"))
ax.plot([SX, SX], [Z0 - 3, Z0 + bh + 3], lw=2, color="#888")
T(SX - 1.5, Z0 + bh + 4, "壁", 7, ha="center")
T(SX + 18, Z0 - 6, f"横  奥行 {C.Y_V + C.VHB_T:.0f} mm", 8, ha="center")

# ---------- ステッカー（実寸・切り取り線） ----------
KX = 168.0
T(KX + 12, 262, "ステッカー（実寸）", 8.5, ha="center", weight="bold")
T(KX + 12, 257.5, "凹みより 0.5mm 小さい寸法", 6, ha="center")
s1 = C.NFC_STICKER - 1
ax.add_patch(FancyBboxPatch((KX + 12 - s1 / 2, 210), s1, s1, boxstyle="round,pad=0,rounding_size=5", fill=False, lw=LW))
T(KX + 12, 210 + s1 / 2, f"① NFC\n{s1:.0f}×{s1:.0f}\n金属なし", 7, ha="center", va="center")
ax.add_patch(Circle((KX + 12, 190), (C.BTN_STICKER_D - 1) / 2, fill=False, lw=LW))
T(KX + 12, 190, f"② φ{C.BTN_STICKER_D - 1:.0f}\n金属なし", 6.5, ha="center", va="center")
l1, l2 = lw_ - 1, lh_ - 1
ax.add_patch(FancyBboxPatch((KX + 12 - l1 / 2, 160), l1, l2, boxstyle="round,pad=0,rounding_size=3", fill=False, lw=LW))
T(KX + 12, 160 + l2 / 2, f"③ {l1:.0f}×{l2:.0f}", 7, ha="center", va="center")
T(KX + 12, 150, "LED 窓フィルム\n（内側・透明）36×6", 6, ha="center", va="top")
ax.add_patch(Rectangle((KX + 12 - 18, 136), 36, 6, fill=False, lw=LW, ls=":"))

# ---------- 100mm の確認線・注意 ----------
ax.plot([12, 112], [70, 70], lw=1, color="k")
for x in range(12, 113, 10):
    ax.plot([x, x], [70, 72 if (x - 12) % 50 else 74], lw=0.8, color="k")
T(62, 64, "← 100 mm（印刷後に定規で確認） →", 7, ha="center")
notes = ["赤い点線＝ステッカーを貼る凹み（深さ 0.5mm）",
         "①②は金属（箔・アルミ・メタリック）を使わない → NFC とタッチが効かなくなる",
         "厚さ 0.5mm 以下、屋外用（耐水・UV カット）",
         "正面図の①は斜面にあるので、正面から見ると縦が少し短く（38mm）見えます"]
for i, s in enumerate(notes):
    T(12, 52 - i * 6, "・" + s, 7)

for ext in ("pdf", "png"):
    fig.savefig(os.path.join(HERE, "lulune_a4_actual_size." + ext), dpi=200 if ext == "png" else None)
print("ok")
