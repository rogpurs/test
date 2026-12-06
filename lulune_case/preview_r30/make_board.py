"""ケースのプレビューに入れる基板（v13）：KiCad の基板から作った board/board.json の部品を、ケースの座標で色つきの箱にする。

基板の表と裏の絵（board/top.png・bottom.png、青いレジスト）は board_preview/make.py が作り、index.html が板の両面に貼る。
出力：mesh/pcb.json（板）、mesh/pcb_parts.json（部品）
座標：基板の (x, y)（KiCad の向き、左上が 0）→ ケースの X = x - 35、Z = PCB_Z0 + 45 - y。
部品の面（KiCad の表）は壁の側（-Y）を向き、電極の面（KiCad の裏）がケースの正面の裏に付く。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_detail as MD  # noqa: E402
from make_detail import Mesh, rgb  # noqa: E402

L = MD.L
YF = L.Y_PCB_FACE              # 電極の面（正面の側）
YB = YF - L.PCB_T              # 部品の面
B = json.load(open(os.path.join(HERE, "board", "board.json")))
W, H = B["w"], B["h"]


def X(x):
    return x - W / 2


def Z(y):
    return L.PCB_Z0 + H - y


def pbox(m, x0, y0, x1, y1, h0, h1, col):
    m.box(X(x0), X(x1), YB - h0, YB - h1, Z(y0), Z(y1), col)


BLACK, TIN, TAN, SILVER = rgb(0x1b1c1e), rgb(0xb9bcbf), rgb(0xb79b6c), rgb(0xc9ccd0)
BEIGE, WHITE, COIL, MODPCB = rgb(0xece3cb), rgb(0xf2f0ea), rgb(0x2e3030), rgb(0x23282f)
GOLD, EDGE = rgb(0xc9a44e), rgb(0x0b2a63)


def board():
    m = Mesh()
    pbox(m, 0, 0, W, H, -L.PCB_T, 0, EDGE)     # 板（両面の絵は index.html が貼る）
    m.save("pcb")


def parts():
    m = Mesh()
    for p in B["parts"]:
        x0, y0, x1, y1, h, k = p["x0"], p["y0"], p["x1"], p["y1"], p["h"], p["kind"]
        long = (x1 - x0) >= (y1 - y0)

        def ends(body, end, frac):
            if long:
                e = (x1 - x0) * frac
                pbox(m, x0, y0, x0 + e, y1, 0, h, end); pbox(m, x1 - e, y0, x1, y1, 0, h, end); pbox(m, x0 + e, y0, x1 - e, y1, 0, h, body)
            else:
                e = (y1 - y0) * frac
                pbox(m, x0, y0, x1, y0 + e, 0, h, end); pbox(m, x0, y1 - e, x1, y1, 0, h, end); pbox(m, x0, y0 + e, x1, y1 - e, 0, h, body)
        if k == "res": ends(BLACK, TIN, .2)
        elif k == "cap": ends(TAN, TIN, .22)
        elif k == "diode": ends(BLACK, TIN, .18)
        elif k == "module":                    # ESP32-C6：板＋金属のふた＋アンテナ
            pbox(m, x0, y0, x1, y1, 0, .8, MODPCB)
            pbox(m, x0 + 6.6, y0 + .6, x1 - .4, y1 - .6, .8, 3.1, SILVER)
            for i in range(5):
                pbox(m, x0 + 1 + i * 1.1, y0 + 2, x0 + 1.5 + i * 1.1, y1 - 2, .8, .83, GOLD)
        elif k == "ic": pbox(m, x0 + .15, y0 + .15, x1 - .15, y1 - .15, .1, h, BLACK)
        elif k == "mic": pbox(m, x0 + .2, y0 + .2, x1 - .2, y1 - .2, 0, h, SILVER)
        elif k == "jst": pbox(m, x0 + .4, y0 + .8, x1 - .4, y1 - 1.2, 0, h, BEIGE)
        elif k == "pico": pbox(m, x0 + .3, y0 + .5, x1 - .3, y1 - .6, 0, h, WHITE)
        elif k == "usb": pbox(m, x0 + .2, y0 + .2, x1 + .3, y1 - .2, 0, h, SILVER)
        elif k == "coil": pbox(m, x0 + .15, y0 + .15, x1 - .15, y1 - .15, 0, h, COIL)
        elif k == "led": pbox(m, x0 + .2, y0, x1 - .2, y1, 0, h, rgb(0xff4a3d if p["val"] == "RED" else 0x8dff5a))
    m.save("pcb_parts")


if __name__ == "__main__":
    os.makedirs(MD.OUT, exist_ok=True)
    board()
    parts()
