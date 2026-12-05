"""基板の部品面（電池側）の部品の外形（箱）を parts_3d.json に書き出す → ケース（lulune_case_r30.py）の干渉チェックで使う

座標は design.py と同じ「表から見た図」（X 右、Y 上、基板の左下が原点）。h = 基板の裏面からの高さ [mm]。
"""
import json
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# 高さ（データシート値、わからないものは多めに）
HEIGHT = {"ESP32-S3-WROOM-1": 3.2, "ESP32-C6-WROOM-1": 3.2, "LinkMems": 1.0, "JST_PH_S2B-PH-SM4-TB": 6.0, "Molex_PicoBlade_53261": 3.5,
          "USB_C_Receptacle_G-Switch_GT-USB-7051": 9.0, "HRO_TYPE-C-31-M-12": 3.3, "L_Changjiang_FNR5040S": 4.0, "HSOP-8": 1.8,
          "SOT-23": 1.3, "D_SOD-123": 1.4, "C_0805": 1.4, "C_0603": 1.0, "R_0603": 0.6, "R_0402": 0.6, "C_0402": 0.6,
          "ICS-43434": 1.1, "SHT4x": 0.6, "ReverseMount": 0.8, "TestPoint": 0.1}

b = pcbnew.LoadBoard(os.path.join(HERE, "out", "lulune_board_placed.kicad_pcb"))
parts = []
for f in b.GetFootprints():
    name = f.GetFPID().GetLibItemName().wx_str()
    if name.startswith("MountingHole"):
        continue
    h = next((v for k, v in HEIGHT.items() if k in name), None)
    if h is None:
        raise SystemExit("高さ不明: " + name)
    cy = f.GetCourtyard(pcbnew.F_CrtYd)      # v9：基板ごと裏返して部品は F 面 → X を表から見た向きに戻す
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False, False)
    x0, x1 = D.BOARD_W - (pcbnew.ToMM(bb.GetRight()) - 100), D.BOARD_W - (pcbnew.ToMM(bb.GetLeft()) - 100)
    y0 = D.BOARD_H - (pcbnew.ToMM(bb.GetBottom()) - 100)
    y1 = D.BOARD_H - (pcbnew.ToMM(bb.GetTop()) - 100)
    parts.append(dict(ref=f.GetReference(), x0=round(x0, 2), x1=round(x1, 2), y0=round(y0, 2), y1=round(y1, 2), h=h))
parts.sort(key=lambda p: p["ref"])
# 差し込んだプラグ＋線の曲がりの逃げ（基板の辺から外へ）：J1 電池・J2 スピーカー＝下、J3 RYRR30D＝上
PLUG = {"J1": -7.0, "J2": -7.0, "J3": 2.0}
for p in list(parts):
    if p["ref"] in PLUG:
        d = PLUG[p["ref"]]
        # 下向きは基板の辺から外へ。J3 は基板の上で口が上向き：口から基板の辺の少し先まで（基板の上にプラグが寝る）
        y0, y1 = (d, 0.0) if d < 0 else (p["y1"], D.BOARD_H + d)
        parts.append(dict(ref=p["ref"] + "_plug", x0=p["x0"] + 1, x1=p["x1"] - 1, y0=y0, y1=y1, h=p["h"]))
json.dump(dict(board=[D.BOARD_W, D.BOARD_H], holes=D.HOLES, mic=list(D.MIC_POS), mic_port_dy=D.MIC_PORT_DY,
               btn=list(D.BTN_CENTER), btn_r=D.BTN_R, prox=list(D.PROX_RECT), led=[list(D.LED_X), D.LED_Y],
               parts=parts), open(os.path.join(HERE, "parts_3d.json"), "w"), indent=1, ensure_ascii=False)
print(len(parts), "parts")
