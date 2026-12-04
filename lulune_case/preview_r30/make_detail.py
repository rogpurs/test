"""プレビュー用の「詳しい」形（色つき）：スピーカー・電池ボックス・自作基板（部品ごと）・ケーブル

ケースの干渉チェックは lulune_case_r30.py の箱で行う。ここは見た目だけ（寸法は同じ位置に合わせる）。
出力：preview_r30/mesh/{speaker,battery,pcb,pcb_parts,cable_in,cable_bat}.json
  {"tris": n, "pos": base64(Float32 xyz ×3/三角形), "col": base64(Uint8 rgb ×3/三角形)}
"""
import base64
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pcb"))
import lulune_case_r30 as L  # noqa: E402
import design as D  # noqa: E402

OUT = os.path.join(HERE, "mesh")


class Mesh:
    def __init__(self):
        self.p, self.c = [], []

    def tri(self, a, b, c, col):
        self.p += [*a, *b, *c]
        self.c += [*col] * 3

    def quad(self, a, b, c, d, col):
        self.tri(a, b, c, col)
        self.tri(a, c, d, col)

    def box(self, x0, x1, y0, y1, z0, z1, col):
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        z0, z1 = min(z0, z1), max(z0, z1)
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)):
            self.quad(*[v[i] for i in f], col)

    def ring_y(self, cx, cz, y0, y1, rx0, rz0, rx1=None, rz1=None, col=(0, 0, 0), n=40, caps=True):
        """Y 方向の楕円柱／楕円すい台（y0 で rx0×rz0、y1 で rx1×rz1）"""
        rx1 = rx0 if rx1 is None else rx1
        rz1 = rz0 if rz1 is None else rz1
        a = [(cx + rx0 * math.cos(2 * math.pi * i / n), y0, cz + rz0 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        b = [(cx + rx1 * math.cos(2 * math.pi * i / n), y1, cz + rz1 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            self.quad(a[i], a[j], b[j], b[i], col)
        if caps:
            for i in range(n):
                j = (i + 1) % n
                self.tri((cx, y0, cz), a[j], a[i], col)
                self.tri((cx, y1, cz), b[i], b[j], col)

    def cyl(self, p0, p1, r, col, n=12):
        """任意の向きの円柱（線・ケーブル用）"""
        d = [p1[i] - p0[i] for i in range(3)]
        ln = math.sqrt(sum(x * x for x in d)) or 1e-6
        d = [x / ln for x in d]
        t = (1, 0, 0) if abs(d[0]) < 0.9 else (0, 1, 0)
        u = [d[1] * t[2] - d[2] * t[1], d[2] * t[0] - d[0] * t[2], d[0] * t[1] - d[1] * t[0]]
        ul = math.sqrt(sum(x * x for x in u))
        u = [x / ul for x in u]
        w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        ring = lambda p: [tuple(p[k] + r * (math.cos(2 * math.pi * i / n) * u[k] + math.sin(2 * math.pi * i / n) * w[k])
                                for k in range(3)) for i in range(n)]
        a, b = ring(p0), ring(p1)
        for i in range(n):
            j = (i + 1) % n
            self.quad(a[i], a[j], b[j], b[i], col)

    def wire(self, pts, r, col, seg=10):
        """点列をなめらか（Catmull-Rom）につないだ線"""
        P = [pts[0]] + list(pts) + [pts[-1]]
        out = []
        for i in range(1, len(P) - 2):
            for k in range(seg):
                t = k / seg
                out.append(tuple(0.5 * ((2 * P[i][c]) + (-P[i - 1][c] + P[i + 1][c]) * t
                                        + (2 * P[i - 1][c] - 5 * P[i][c] + 4 * P[i + 1][c] - P[i + 2][c]) * t * t
                                        + (-P[i - 1][c] + 3 * P[i][c] - 3 * P[i + 1][c] + P[i + 2][c]) * t ** 3)
                                 for c in range(3)))
        out.append(pts[-1])
        for a, b in zip(out, out[1:]):
            self.cyl(a, b, r, col, 8)

    def save(self, name):
        pos = struct.pack("<%df" % len(self.p), *self.p)
        col = bytes(self.c)
        open(os.path.join(OUT, name + ".json"), "w").write(json.dumps(
            {"tris": len(self.p) // 9, "pos": base64.b64encode(pos).decode(), "col": base64.b64encode(col).decode()}))
        print(name, len(self.p) // 9, "tris")


def rgb(h):
    return ((h >> 16) & 255, (h >> 8) & 255, h & 255)


BLACK, DGREY, GREY, SILVER, WHITE, BEIGE = map(rgb, (0x1e1f21, 0x3a3d40, 0x7d8286, 0xc9ced3, 0xeeeeea, 0xe6dcc4))
TAN, BRASS, RED, BLK_W, GOLD = map(rgb, (0xb8925a, 0xc8a24a, 0xd2302c, 0x202020, 0xd9b45a))
PCB_G, PCB_G2, MOD_BLUE = rgb(0x1e6b3c), rgb(0x3e9a5e), rgb(0x232a3a)

# ---------------------------------------------------------------- スピーカー
def speaker():
    m = Mesh()
    yf, cx, cz = L.Y_SPK_FACE, 0.0, L.SPK_ZC
    W, H = L.SPK_W, L.SPK_H
    # 前のフレーム（黒い樹脂、楕円の穴のまわり）＋左右の耳
    m.box(-W / 2, -W / 2 + 6, yf - 2, yf, cz - H / 2, cz + H / 2, BLACK)
    m.box(W / 2 - 6, W / 2, yf - 2, yf, cz - H / 2, cz + H / 2, BLACK)
    m.box(-W / 2 + 6, W / 2 - 6, yf - 2, yf, cz + H / 2 - 2.5, cz + H / 2, BLACK)
    m.box(-W / 2 + 6, W / 2 - 6, yf - 2, yf, cz - H / 2, cz - H / 2 + 2.5, BLACK)
    for sx in (-1, 1):
        m.ring_y(sx * (W / 2 - 3), cz, yf + 0.01, yf + 0.02, 1.6, 1.6, col=DGREY)   # 取り付け穴（印）
    # エッジ（ゴム）と振動板（紙）、センターキャップ
    m.ring_y(cx, cz, yf - 0.6, yf - 2.0, 29, 12.5, 27, 11, col=DGREY)
    m.ring_y(cx, cz, yf - 2.0, yf - 7.0, 27, 11, 10, 5.5, col=rgb(0x5a5e63), caps=False)
    m.ring_y(cx, cz, yf - 4.5, yf - 5.5, 9, 5, 8, 4.5, col=BLACK)
    # 裏のフレーム（金属）と磁石
    m.ring_y(cx, cz, yf - 2.0, yf - 9.0, 31, 13.5, 12, 10, col=GREY, caps=False)
    m.ring_y(cx, cz, yf - 9.0, yf - 10.0, 12, 10, col=GREY)
    m.ring_y(cx, cz, yf - 10.0, yf - L.SPK_D, 9.5, 9.5, col=BLACK)
    m.ring_y(cx, cz, yf - L.SPK_D, yf - L.SPK_D - 0.01, 8, 8, col=DGREY)
    # 端子
    for i, c in enumerate((RED, BLK_W)):
        x = -W / 2 + 9 + i * 4
        m.box(x - 1, x + 1, yf - 4, yf - 2, cz + H / 2 - 4, cz + H / 2 - 1, BRASS)
    m.save("speaker")


# ---------------------------------------------------------------- 電池ボックス（単3×3）
def battery():
    m = Mesh()
    x0, x1 = -L.BAT_W / 2, L.BAT_W / 2
    y0, y1 = L.BAT_Y0, L.BAT_Y0 + L.BAT_T
    z0, z1 = L.BAT_Z0, L.BAT_Z0 + L.BAT_H
    t = 1.2
    m.box(x0, x1, y0, y0 + t, z0, z1, BLACK)                    # 底板（壁側）
    m.box(x0, x0 + t, y0, y1 - 4, z0, z1, BLACK)                # 左右の端（電極の壁）
    m.box(x1 - t, x1, y0, y1 - 4, z0, z1, BLACK)
    m.box(x0, x1, y0, y1 - 6, z0, z0 + t, BLACK)                # 上下のふち
    m.box(x0, x1, y0, y1 - 6, z1 - t, z1, BLACK)
    r, ln = 7.25, 50.5
    cy = y0 + t + r - 0.3
    for i in range(3):
        cz = z0 + 2.0 + r + i * (2 * r + 0.25)
        flip = 1 if i % 2 == 0 else -1
        # 電池（エナジャイザー リチウム：銀と黒）
        xa, xb = -ln / 2, ln / 2
        mesh_cyl_x(m, xa, xa + 34, cy, cz, r, SILVER)
        mesh_cyl_x(m, xa + 34, xb, cy, cz, r, rgb(0x2a2c30))
        tip = xb if flip > 0 else xa
        mesh_cyl_x(m, tip, tip + flip * 1.0, cy, cz, 2.7, SILVER)   # ＋極
        # ばね（－側）と板（＋側）
        neg = xa - 1.0 if flip > 0 else xb + 1.0
        for k in range(5):
            xx = neg - flip * (k * 0.6)
            mesh_ring_x(m, xx, cy, cz, 3.2 - k * 0.3, SILVER)
        plate = xb + 0.6 if flip > 0 else xa - 0.6
        m.box(plate - 0.3, plate + 0.3, cy - 4, cy + 4, cz - 4, cz + 4, SILVER)
    # 線（赤・黒）
    m.wire([(x1 - 2, y0 + 3, z0 + 2), (x1 + 1, y0 + 6, z0 - 2)], 0.6, RED)
    m.wire([(x1 - 2, y0 + 5, z0 + 2), (x1 + 1, y0 + 8, z0 - 2)], 0.6, BLK_W)
    m.save("battery")


def mesh_cyl_x(m, xa, xb, cy, cz, r, col, n=28):
    a = [(xa, cy + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    b = [(xb, cy + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        m.quad(a[i], a[j], b[j], b[i], col)
        m.tri((xa, cy, cz), a[j], a[i], col)
        m.tri((xb, cy, cz), b[i], b[j], col)


def mesh_ring_x(m, x, cy, cz, r, col, n=20):
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = (x, cy + r * math.cos(a0), cz + r * math.sin(a0))
        p1 = (x, cy + r * math.cos(a1), cz + r * math.sin(a1))
        m.cyl(p0, p1, 0.25, col, 6)


# ---------------------------------------------------------------- 基板と部品
YB = L.Y_PCB_FACE - L.PCB_T          # 基板の裏面（部品側）
YF = L.Y_PCB_FACE                    # 表面（電極、ケースの正面側）


def bx(x):
    return -(x - D.BOARD_W / 2)


def bz(y):
    return L.PCB_Z0 + y


def part_box(m, x0, x1, y0, y1, h0, h1, col):
    """基板の座標（表から見た図）で箱：h は裏面からの高さ"""
    m.box(bx(x0), bx(x1), YB - h0, YB - h1, bz(y0), bz(y1), col)


def pcb():
    m = Mesh()
    W, H = D.BOARD_W, D.BOARD_H
    part_box(m, 0, W, 0, H, -L.PCB_T, 0, PCB_G)
    # 穴（ねじ穴＝銀の輪、表裏に）
    for x, y in D.HOLES:
        for yy in (YB - 0.02, YF + 0.02):
            m.ring_y(bx(x), bz(y), yy, yy, 2.3, 2.3, col=SILVER)
            m.ring_y(bx(x), bz(y), yy + (0.01 if yy > YB else -0.01), yy, 1.1, 1.1, col=BLACK)
    # 表の電極（レジストの下の銅＝明るい緑）：上の帯＝近づき検知、左下の丸＝ボタン
    x0, x1, y0, y1 = D.PROX_RECT
    m.box(bx(x0), bx(x1), YF, YF + 0.04, bz(y0), bz(y1), PCB_G2)
    cx, cy = D.BTN_CENTER
    m.ring_y(bx(cx), bz(cy), YF, YF + 0.04, D.BTN_R, D.BTN_R, col=PCB_G2)
    # LED（表から見える光る部分）
    for x, c in zip(D.LED_X, (rgb(0xff3b30), rgb(0x34c759))):
        m.ring_y(bx(x), bz(D.LED_Y), YF, YF + 0.6, 0.9, 0.9, 0.5, 0.5, col=c)
    # マイクの音の穴
    mx, my = D.MIC_POS
    m.ring_y(bx(mx), bz(my - 0.71), YF + 0.05, YF + 0.06, 0.4, 0.4, col=BLACK)
    m.save("pcb")


def pcb_parts():
    m = Mesh()
    info = json.load(open(os.path.join(ROOT, "pcb", "parts_3d.json")))
    fp = {p["ref"]: p["fp"] for p in D.P}
    for p in info["parts"]:
        ref = p["ref"]
        if ref.endswith("_plug"):
            continue
        x0, x1, y0, y1, h = p["x0"], p["x1"], p["y0"], p["y1"], p["h"]
        f = fp.get(ref, "")
        cxp, cyp = (x0 + x1) / 2, (y0 + y1) / 2
        wx, wy = x1 - x0, y1 - y0
        if "ESP32" in f:
            part_box(m, x0, x1, y0 + 0.4, y1 - 0.4, 0, 0.8, MOD_BLUE)              # モジュールの基板
            part_box(m, x0 + 0.6, x1 - 6.8, y0 + 1.2, y1 - 1.2, 0.8, h, SILVER)  # 金属シールド
            part_box(m, x1 - 6.0, x1 - 0.8, y0 + 1.5, y1 - 1.5, 0.8, 0.85, GOLD)  # アンテナ
        elif "USB_C" in f:
            part_box(m, cxp - 4.5, cxp + 4.5, cyp - 1.6, cyp + 1.6, 0, h, SILVER)
            part_box(m, cxp - 4.0, cxp + 4.0, cyp - 1.0, cyp + 1.0, h - 0.5, h + 0.01, BLACK)
            part_box(m, cxp - 3.2, cxp + 3.2, cyp - 0.3, cyp + 0.3, h - 0.5, h + 0.02, WHITE)
        elif "JST_PH" in f or "PicoBlade" in f:
            mouth_down = ref in ("J1", "J2")
            part_box(m, x0 + 1.4, x1 - 1.4, y0 + 0.6, y1 - 0.6, 0, h, BEIGE if "PH" in f else WHITE)
            my = y0 + 0.6 if mouth_down else y1 - 0.6
            part_box(m, x0 + 2.2, x1 - 2.2, my - 0.02, my + 0.02, 0.6, h - 0.8, DGREY)   # 差し込み口
            for xx in (x0 + 0.2, x1 - 1.4):
                part_box(m, xx, xx + 1.2, y0 + 0.8, y0 + 3.0 if mouth_down else y1 - 0.8, 0, 1.5, SILVER)
        elif "FNR5040" in f:
            part_box(m, x0 + 0.3, x1 - 0.3, y0 + 0.3, y1 - 0.3, 0, h, DGREY)
            m.ring_y(bx(cxp), bz(cyp), YB - h, YB - h - 0.02, 1.6, 1.6, col=GREY)
        elif "HSOP" in f or "SOT-23" in f:
            part_box(m, x0 + 0.4, x1 - 0.4, y0 + 0.4, y1 - 0.4, 0, 0.25, SILVER)        # 足
            part_box(m, x0 + 0.95, x1 - 0.95, y0 + 0.95, y1 - 0.95, 0, h, BLACK)        # 本体
        elif "SOD-123" in f:
            part_box(m, x0 + 0.3, x1 - 0.3, y0 + 0.45, y1 - 0.45, 0, 0.3, SILVER)
            part_box(m, x0 + 0.9, x1 - 0.9, y0 + 0.3, y1 - 0.3, 0, h, BLACK)
            part_box(m, x0 + 0.9, x0 + 1.3, y0 + 0.3, y1 - 0.3, h, h + 0.01, GREY)      # カソードの帯
        elif "ReverseMount" in f:
            part_box(m, cxp - 1.6, cxp + 1.6, cyp - 0.8, cyp + 0.8, 0, h, WHITE)
        elif "ICS-43434" in f:
            part_box(m, x0 + 0.3, x1 - 0.3, y0 + 0.4, y1 - 0.4, 0, h, SILVER)
        elif "SHT4x" in f:
            part_box(m, x0 + 0.4, x1 - 0.4, y0 + 0.2, y1 - 0.2, 0, h, DGREY)
        elif "TestPoint" in f:
            part_box(m, x0 + 0.5, x1 - 0.5, y0 + 0.5, y1 - 0.5, 0, 0.05, GOLD)
        elif f.startswith(("Resistor", "Capacitor")):
            long_x = wx >= wy
            body = BLACK if f.startswith("Resistor") else TAN
            s = 0.25
            xa, xb, ya, yb_ = x0 + s, x1 - s, y0 + s, y1 - s
            part_box(m, xa, xb, ya, yb_, 0, h, body)
            e = 0.28 * ((xb - xa) if long_x else (yb_ - ya))
            if long_x:
                part_box(m, xa - 0.01, xa + e, ya - 0.01, yb_ + 0.01, 0, h + 0.01, SILVER)
                part_box(m, xb - e, xb + 0.01, ya - 0.01, yb_ + 0.01, 0, h + 0.01, SILVER)
            else:
                part_box(m, xa - 0.01, xb + 0.01, ya - 0.01, ya + e, 0, h + 0.01, SILVER)
                part_box(m, xa - 0.01, xb + 0.01, yb_ - e, yb_ + 0.01, 0, h + 0.01, SILVER)
        else:
            part_box(m, x0 + 0.3, x1 - 0.3, y0 + 0.3, y1 - 0.3, 0, h, GREY)
    m.save("pcb_parts")


# ---------------------------------------------------------------- ケーブル
def cables():
    info = json.load(open(os.path.join(ROOT, "pcb", "parts_3d.json")))
    P = {p["ref"]: p for p in info["parts"]}
    m = Mesh()
    # 6P：RYRR30D の下の辺（コネクタの口）→ ゆるい弧 → 基板の J3
    s0, k0 = L.S_MOD_TOP + L.MOD_H, L.K_MF + L.MOD_T
    j3 = P["J3"]
    jx, jy = (j3["x0"] + j3["x1"]) / 2, j3["y1"]
    cols = [RED, BLK_W, rgb(0x2f6fd6), rgb(0xe0c02a), rgb(0x2fae4f), WHITE]
    for i, c in enumerate(cols):
        off = (i - 2.5) * 0.55
        a0 = L.fp(s0 - 6.0, k0 + 2.0, 35 - 20.5 + off)
        a = L.fp(s0 + 1.0, k0 + 2.0, 35 - 20.5 + off)
        mid = (bx(jx) + 7 + off, YB - 7, bz(D.BOARD_H) + 4)
        b = (bx(jx) + off, YB - 1.8, bz(jy + 6))
        b0 = (bx(jx) + off, YB - 1.8, bz(jy + 1.5))
        m.wire([a, mid, b], 0.28, c)
        m.cyl(a0, a, 0.28, c)
        m.cyl(b, b0, 0.28, c)
    # プラグ（白）：モジュール側と J3 側
    mx = 35 - 20.5
    pa, pb = L.fp(s0 - 6.0, k0 + 0.6, mx), L.fp(s0 + 0.2, k0 + 3.6, mx)
    m.box(mx - 4.2, mx + 4.2, min(pa[1], pb[1]), max(pa[1], pb[1]), min(pa[2], pb[2]), max(pa[2], pb[2]), WHITE)
    m.box(bx(jx) - 4.5, bx(jx) + 4.5, YB - 3.0, YB, bz(jy), bz(jy + 2.5), WHITE)
    # スピーカーの線：スピーカーの端子 → J2（基板の下の辺）
    j2 = P["J2"]
    x2 = (j2["x0"] + j2["x1"]) / 2
    sx0 = -L.SPK_W / 2 + 9
    for i, c in enumerate((RED, BLK_W)):
        st = (sx0 + i * 4, L.Y_SPK_FACE - 3, L.SPK_ZC + L.SPK_H / 2 - 1)
        en = (bx(x2) + (i - 0.5) * 1.6, YB - 3, bz(-3))
        m.wire([st, (st[0], st[1] - 2, st[2] + 5), (en[0], en[1] - 3, en[2] - 2), en], 0.4, c)
    m.box(bx(x2) - 3.5, bx(x2) + 3.5, YB - 4.5, YB - 0.5, bz(-3.5), bz(0), WHITE)
    m.save("cable_in")
    # 電池の線：電池ボックス → WAGO（中継）→ J1
    m = Mesh()
    j1 = P["J1"]
    x1 = (j1["x0"] + j1["x1"]) / 2
    bxx = L.BAT_W / 2 + 1
    wago = (bxx + 3.5, 13.0, L.BAT_Z0 - 4.5)
    m.box(wago[0] - 2.5, wago[0] + 2.5, wago[1] - 4, wago[1] + 4, wago[2] - 2.5, wago[2] + 2.5, rgb(0xf08a24))
    m.box(wago[0] - 2.6, wago[0] + 2.6, wago[1] - 4.1, wago[1] - 1, wago[2] - 2.6, wago[2] + 2.6, rgb(0xdfe6ea))
    for i, c in enumerate((RED, BLK_W)):
        dz = (i - 0.5) * 1.6
        m.wire([(bxx, L.BAT_Y0 + 4 + 2 * i, L.BAT_Z0 - 2), (wago[0] - 1 + 2 * i, wago[1] - 6, wago[2] + dz)], 0.6, c)
        m.wire([(wago[0] - 1 + 2 * i, wago[1] + 4, wago[2] + dz), (bx(x1) + 4, YB - 6, bz(-6)),
                (bx(x1) + (i - 0.5) * 1.6, YB - 3, bz(-3))], 0.5, c)
    m.box(bx(x1) - 3.5, bx(x1) + 3.5, YB - 4.5, YB - 0.5, bz(-3.5), bz(0), WHITE)
    m.save("cable_bat")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    speaker()
    battery()
    pcb()
    pcb_parts()
    cables()
