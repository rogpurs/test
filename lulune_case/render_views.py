"""組み立て図・断面図の PNG を docs/ に出力（matplotlib の簡易シェーディング）"""
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lulune_case as L  # noqa: E402

DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs")
os.makedirs(DOCS, exist_ok=True)

C_BODY = "#1F2421"
C_BASE = "#3a4440"
C_BRONZE = "#A68A64"
C_PCB = "#2e7d4f"
C_SW = "#3355cc"
C_PIN = "#dddddd"


def tris(wp, tol=0.15):
    vs, fs = [], []
    for so in wp.vals():
        v, f = so.tessellate(tol, 0.3)
        o = len(vs)
        vs += [x.toTuple() for x in v]
        fs += [(a + o, b + o, c + o) for a, b, c in f]
    return np.array(vs), np.array(fs)


_PENDING = {}


def draw(ax, wp, color, alpha=1.0, light=(0.4, 0.8, 0.6), tol=0.15):
    """面を溜めておき、flush() で1つのコレクションにまとめて描く（前後関係を正しくするため）"""
    v, f = tris(wp, tol)
    if len(f) == 0:
        return
    p = v[f]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    lv = np.array(light) / np.linalg.norm(light)
    sh = 0.45 + 0.55 * np.abs(n @ lv)
    base = np.array(matplotlib.colors.to_rgb(color))
    cols = np.clip(base[None, :] * sh[:, None] + 0.08 * sh[:, None], 0, 1)
    _PENDING.setdefault(id(ax), (ax, []))[1].append((p, np.c_[cols, np.full(len(cols), alpha)]))


def flush():
    for ax, items in _PENDING.values():
        P = np.concatenate([i[0] for i in items])
        C = np.concatenate([i[1] for i in items])
        ax.add_collection3d(Poly3DCollection(P, facecolors=C, linewidths=0))
    _PENDING.clear()


def setup(ax, lim, elev, azim, title):
    (x0, x1), (y0, y1), (z0, z1) = lim
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_zlim(z0, z1)
    ax.set_box_aspect((x1 - x0, y1 - y0, z1 - z0))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, fontsize=11)


def main():
    plt.rcParams["font.family"] = ["IPAGothic", "DejaVu Sans"]
    base = L.make_base()
    body = L.make_body()
    pcb = L.make_pcb_ref()
    bat = L.make_bat_ref()
    sw = L.make_sw_ref()
    pin = L.pin_in_assembly(L.make_pin(0.0))
    metal = L.box(-45, 45, -L.VHB_T - 1.0, -L.VHB_T, -15, L.BODY_H + 15)

    # 1) 外観（組み立て状態）
    fig = plt.figure(figsize=(12, 7), dpi=130)
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    draw(ax, base, C_BASE)
    draw(ax, body, C_BODY)
    s_nfc = (L.S_ANT_TOP + L.S_ANT_BOT) / 2
    s_logo = (L.S_PCB_END + L.ZFT / L.cA) / 2
    import cadquery as cq
    st1 = (L.face_wp(s_nfc, L.STICKER_DEPTH)
           .placeSketch(cq.Sketch().rect(L.NFC_STICKER, L.NFC_STICKER).vertices().fillet(5)).extrude(0.8))
    st2 = (L.face_wp(s_logo, L.STICKER_DEPTH)
           .placeSketch(cq.Sketch().rect(*L.LOGO_STICKER).vertices().fillet(3)).extrude(0.8))
    glow = L.face_wp(L.S_ANT_BOT + L.LED_S_BELOW_ANT, 0.3).rect(L.SLIT_L, L.SLIT_W).extrude(0.4)
    draw(ax, st1, C_BRONZE)
    draw(ax, st2, C_BRONZE)
    draw(ax, glow, "#ffd9a0")
    setup(ax, ((-45, 45), (-5, 70), (-5, 140)), 18, 55,
          "外観（正面右から）ブロンズ=ステッカー位置 / 細線=LEDスリット")
    ax = fig.add_subplot(1, 2, 2, projection="3d")
    draw(ax, base, C_BASE)
    draw(ax, body, C_BODY)
    setup(ax, ((-40, 40), (-5, 70), (-5, 140)), -30, 120, "下から（ねじ・音孔・水抜き）")
    flush()
    fig.tight_layout()
    fig.savefig(os.path.join(DOCS, "01_exterior.png"))
    plt.close(fig)

    # 2) 分解図
    fig = plt.figure(figsize=(12, 8), dpi=130)
    ax = fig.add_subplot(1, 1, 1, projection="3d")
    draw(ax, metal, "#b8bcc0", 0.25)
    draw(ax, base, C_BASE)
    off = (0, 75, 0)
    draw(ax, bat.translate((0, 35, 0)), C_BRONZE)
    draw(ax, sw.translate((0, 25, 0)), C_SW)
    draw(ax, pin.translate((0, 18, 0)), C_PIN)
    draw(ax, pcb.translate(off), C_PCB)
    draw(ax, body.translate((0, 120, 0)), C_BODY, 0.9)
    setup(ax, ((-50, 50), (-5, 180), (-5, 140)), 18, 22,
          "分解図：金属面 ← 台座 ← 電池ボックス / スイッチ / 押し棒 ← PCB ← 本体")
    flush()
    fig.tight_layout()
    fig.savefig(os.path.join(DOCS, "02_exploded.png"))
    plt.close(fig)

    # 3) 中央断面 / 押し棒位置の断面（側面図 X 方向から）
    fig = plt.figure(figsize=(13, 8), dpi=130)
    for i, (xc, ttl) in enumerate(((0.0, "中央断面（X=0）"),
                                   (L.TAMPER_X, f"盗難検知 押し棒の断面（X={L.TAMPER_X:.0f}）"))):
        cut = L.box(xc, 100, -50, 200, -20, 200)
        ax = fig.add_subplot(1, 2, i + 1, projection="3d")
        draw(ax, metal.cut(cut), "#b8bcc0", 0.6, light=(1, 0.2, 0.3))
        draw(ax, base.cut(cut), "#59635e", light=(1, 0.2, 0.3))
        draw(ax, body.cut(cut), "#7d8a83", light=(1, 0.2, 0.3))
        draw(ax, pcb.cut(cut), C_PCB, light=(1, 0.2, 0.3))
        draw(ax, bat.cut(cut), C_BRONZE, light=(1, 0.2, 0.3))
        if i == 1:
            draw(ax, sw.cut(L.box(xc + 3, 100, -50, 200, -20, 200)), C_SW, light=(1, 0.2, 0.3))
            draw(ax, pin.cut(cut), "#cc3333", light=(1, 0.2, 0.3))
        setup(ax, ((-40, 40), (-5, 65), (-5, 140)), 0, 0, ttl)
    flush()
    fig.tight_layout()
    fig.savefig(os.path.join(DOCS, "03_sections.png"))
    plt.close(fig)

    # 4) 台座 / 本体の裏
    fig = plt.figure(figsize=(12, 7), dpi=130)
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    draw(ax, base, C_BASE)
    setup(ax, ((-35, 35), (-5, 20), (0, 135)), 20, 55, "台座（表側：フック・ボス・押し棒穴・スポンジ凹み）")
    ax = fig.add_subplot(1, 2, 2, projection="3d")
    draw(ax, body, "#55605a")
    draw(ax, sw, C_SW)
    setup(ax, ((-35, 35), (-5, 65), (0, 140)), 15, -150, "本体の裏（電池ポケット・パッキン溝・スイッチ受け）")
    flush()
    fig.tight_layout()
    fig.savefig(os.path.join(DOCS, "04_base_and_body_back.png"))
    plt.close(fig)

    # 5) 取り付けの動き（側面）
    fig = plt.figure(figsize=(15, 7), dpi=110)
    py, pz = L.BASE_T, L.BASE_TOP
    steps = [(8, L.HOOK_LIP_H + 1.5, "① 下を約2cm手前に浮かせ、\n上を台座のフックの上に"),
             (8, 0, "② そのまま下ろして\n上端を引っ掛ける"),
             (0, 0, "③ 下を壁側に押し込み、\n下からねじ1本で固定")]
    cut = L.box(0, 100, -50, 200, -20, 200)
    bsec = body.cut(cut)
    for i, (th, dz, ttl) in enumerate(steps):
        ax = fig.add_subplot(1, 3, i + 1, projection="3d")
        draw(ax, metal.cut(cut), "#b8bcc0", 0.6, light=(1, 0.2, 0.3))
        draw(ax, base.cut(cut), "#59635e", light=(1, 0.2, 0.3))
        draw(ax, bsec.rotate((0, py, pz), (1, py, pz), th).translate((0, 0, dz)), "#7d8a83",
             light=(1, 0.2, 0.3))
        setup(ax, ((-40, 40), (-5, 75), (-5, 145)), 0, 0, ttl)
    flush()
    fig.tight_layout()
    fig.savefig(os.path.join(DOCS, "05_mounting_steps.png"))
    plt.close(fig)


if __name__ == "__main__":
    main()
