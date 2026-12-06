"""基板の 3D プレビュー用データ：表・裏の画像（テクスチャ）、外形、部品の箱（parts.json）
python3 make.py  → top.png / bottom.png / board.json（index.html が読む）"""
import json, math, os, sys
import pcbnew, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "pcb")
# 基板の色：緑（基板プレビュー）／青（ケースのプレビュー用、EasyEDA で選んだ青いレジスト）
MASK_BASE, MASK_CU = "#15542e", "#2a7a3c"
BLUE_BASE, BLUE_CU = "#0b2a63", "#1a4aa8"
sys.path.insert(0, PCB)
import design as D  # noqa: E402

b = pcbnew.LoadBoard(os.path.join(PCB, "release", "lulune_board.kicad_pcb"))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
T = pcbnew.ToMM
X0, Y0, W, H = 100.0, 100.0, 70.0, 45.0
PX = 30                                                   # 1mm あたりの画素

out = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(out)
edge = [[(T(o.CPoint(k).x), T(o.CPoint(k).y)) for k in range(o.PointCount())] for o in (out.COutline(i) for i in range(out.OutlineCount()))]
pads = [p for f in b.GetFootprints() for p in f.Pads()]
tracks = list(b.GetTracks())
holes = [(T(p.GetPosition().x), T(p.GetPosition().y), T(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2) for p in pads if p.GetDrillSize().x > 0]
vias = [(T(v.GetPosition().x), T(v.GetPosition().y), T(v.GetDrill()) / 2) for v in tracks if v.GetClass() == "PCB_VIA"]


def polys(items, layer, zones=False):
    s = pcbnew.SHAPE_POLY_SET()
    for it in items:
        if zones:
            if it.IsOnLayer(layer) and not it.GetIsRuleArea(): s.Append(it.GetFilledPolysList(layer))
        elif it.IsOnLayer(layer):
            it.TransformShapeToPolygon(s, layer, 0, pcbnew.FromMM(0.005))
    s.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST); s.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
    return [[(T(o.CPoint(k).x), T(o.CPoint(k).y)) for k in range(o.PointCount())] for o in (s.COutline(i) for i in range(s.OutlineCount()))]


def silk(ax, layer):
    items = list(b.GetDrawings()) + [g for f in b.GetFootprints() for g in f.GraphicalItems()]
    for it in items:
        if not it.IsOnLayer(layer): continue
        if isinstance(it, pcbnew.PCB_TEXT):
            if it.IsVisible():
                p = it.GetTextPos()
                ax.text(T(p.x), T(p.y), it.GetShownText(), color="#f4f4ee", ha="center", va="center",
                        fontsize=T(it.GetTextHeight()) * PX * 72 / 300 * 1.35, fontweight="bold", family="DejaVu Sans", zorder=3)
            continue
        if not isinstance(it, pcbnew.PCB_SHAPE): continue
        w = max(T(it.GetWidth()), 0.12) * PX * 72 / 300 * (300 / 72)  # 線の太さ（画素）
        lw = max(T(it.GetWidth()), 0.12) * PX * 72 / 300
        sh = it.GetShape()
        if sh == pcbnew.SHAPE_T_SEGMENT:
            ax.plot([T(it.GetStart().x), T(it.GetEnd().x)], [T(it.GetStart().y), T(it.GetEnd().y)], color="#f4f4ee", lw=lw, solid_capstyle="round", zorder=3)
        elif sh == pcbnew.SHAPE_T_POLY:
            ps = it.GetPolyShape()
            for i in range(ps.OutlineCount()):
                o = ps.COutline(i)
                ax.add_patch(Polygon([(T(o.CPoint(k).x), T(o.CPoint(k).y)) for k in range(o.PointCount())],
                                     fc="#f4f4ee" if it.IsFilled() else "none", ec="#f4f4ee", lw=0 if it.IsFilled() else lw, zorder=3))
        elif sh == pcbnew.SHAPE_T_CIRCLE:
            c = it.GetCenter(); ax.add_patch(Circle((T(c.x), T(c.y)), T(it.GetRadius()), fc="#f4f4ee" if it.IsFilled() else "none", ec="#f4f4ee", lw=lw, zorder=3))
        elif sh == pcbnew.SHAPE_T_RECT:
            xs = sorted([T(it.GetStart().x), T(it.GetEnd().x)]); ys = sorted([T(it.GetStart().y), T(it.GetEnd().y)])
            ax.add_patch(plt.Rectangle((xs[0], ys[0]), xs[1] - xs[0], ys[1] - ys[0], fc="none", ec="#f4f4ee", lw=lw, zorder=3))
        elif sh == pcbnew.SHAPE_T_ARC:
            c = it.GetCenter(); r = T(it.GetRadius())
            a0 = math.atan2(T(it.GetStart().y) - T(c.y), T(it.GetStart().x) - T(c.x)); a1 = math.atan2(T(it.GetEnd().y) - T(c.y), T(it.GetEnd().x) - T(c.x))
            if a1 < a0: a1 += 2 * math.pi
            ax.plot([T(c.x) + r * math.cos(a0 + (a1 - a0) * k / 24) for k in range(25)], [T(c.y) + r * math.sin(a0 + (a1 - a0) * k / 24) for k in range(25)], color="#f4f4ee", lw=lw, zorder=3)


def side(Cu, Mask, Silk, path):
    fig = plt.figure(figsize=(W * PX / 300, H * PX / 300), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off")
    for e in edge: ax.add_patch(Polygon(e, fc=MASK_BASE, ec="none"))          # 銅のない所（ソルダーマスク越しの基材）
    for p in polys(b.Zones(), Cu, True): ax.add_patch(Polygon(p, fc=MASK_CU, ec="none"))  # 銅（マスク越し）
    for t in tracks:
        if t.GetClass() == "PCB_TRACK" and t.GetLayer() == Cu:
            ax.plot([T(t.GetStart().x), T(t.GetEnd().x)], [T(t.GetStart().y), T(t.GetEnd().y)], color=MASK_CU,
                    lw=T(t.GetWidth()) * PX * 72 / 300, solid_capstyle="round", zorder=1.2)
        elif t.GetClass() == "PCB_VIA":
            ax.add_patch(Circle((T(t.GetPosition().x), T(t.GetPosition().y)), T(t.GetWidth()) / 2, fc=MASK_CU, ec="none", zorder=1.2))
    for p in polys([p for p in pads if p.IsOnLayer(Mask)], Cu): ax.add_patch(Polygon(p, fc="#d8b25a", ec="none", zorder=1.5))  # むき出しのパッド（金めっき風）
    silk(ax, Silk)
    for x, y, r in holes + vias: ax.add_patch(Circle((x, y), r, fc="#0c0c0c", ec="none", zorder=5))
    ax.set_xlim(X0, X0 + W); ax.set_ylim(Y0 + H, Y0)
    fig.savefig(path, transparent=True); plt.close(fig)


side(pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_SilkS, os.path.join(HERE, "top.png"))
side(pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_SilkS, os.path.join(HERE, "bottom.png"))
MASK_BASE, MASK_CU = BLUE_BASE, BLUE_CU
CASE = os.path.join(HERE, "..", "preview_r30", "board")
os.makedirs(CASE, exist_ok=True)
side(pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_SilkS, os.path.join(CASE, "top.png"))
side(pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_SilkS, os.path.join(CASE, "bottom.png"))

# 部品
NOTE = {p["ref"]: p["note"] for p in D.P}
KIND = [("ESP32", "module", 3.1), ("NS4168", "ic", 1.6), ("MT3608", "ic", 1.1), ("TTP223", "ic", 1.1), ("ME6211", "ic", 1.1),
        ("SOT-23", "ic", 1.1), ("D_SOD-123", "diode", 1.2), ("LinkMems", "mic", 1.0), ("JST_PH", "jst", 4.8),
        ("PicoBlade", "pico", 3.3), ("USB_C", "usb", 3.2), ("FNR5040S", "coil", 4.0), ("ReverseMount", "led", 0.7),
        ("C_0805", "cap", 1.25), ("C_0603", "cap", 0.8), ("C_0402", "cap", 0.5), ("R_0603", "res", 0.45), ("R_0402", "res", 0.35),
        ("TestPoint", "tp", 0.05)]
NAME = {"module": "マイコン（ESP32-C6）", "mic": "マイク", "jst": "コネクタ", "pico": "NFC モジュールのコネクタ", "usb": "USB-C",
        "coil": "コイル", "led": "LED", "cap": "コンデンサ", "res": "抵抗", "diode": "ダイオード", "tp": "テストパッド", "ic": "IC"}
ICN = {"NS4168": "スピーカー用アンプ", "MT3608": "昇圧 IC（NFC 用 5V）", "TTP223-BA6": "タッチ IC", "ME6211C33M5G-N": "3.3V 電源 IC",
       "AO3401A": "トランジスタ（P-MOSFET）", "2N7002": "トランジスタ（N-MOSFET）"}
parts = []
for f in b.GetFootprints():
    name = f.GetFPID().GetLibItemName().wx_str()
    if name.startswith("MountingHole"): continue
    kind, h = next(((k, hh) for key, k, hh in KIND if key in name), ("ic", 1.0))
    if kind in ("cap", "res", "diode", "led", "tp"):
        bb = None
        for p in f.Pads():
            pb = p.GetBoundingBox()
            bb = pb if bb is None else (bb.Merge(pb) or bb)
        x0, y0, x1, y1 = T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())
        if kind in ("cap", "res"):       # 本体はパッドの内側寄り
            if x1 - x0 > y1 - y0: y0, y1 = y0 + 0.05, y1 - 0.05
            else: x0, x1 = x0 + 0.05, x1 - 0.05
    else:
        cy = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        x0, y0, x1, y1 = T(cy.GetLeft()) + 0.25, T(cy.GetTop()) + 0.25, T(cy.GetRight()) - 0.25, T(cy.GetBottom()) - 0.25
    ref, val = f.GetReference(), f.GetValue()
    label = ICN.get(val, NAME[kind])
    if kind == "jst": label = "電池のコネクタ" if ref == "J1" else "スピーカーのコネクタ"
    if kind == "led": label = "LED（" + ("赤" if val == "RED" else "緑") + "）"
    parts.append(dict(ref=ref, val=val, kind=kind, h=h, x0=round(x0 - X0, 3), y0=round(y0 - Y0, 3), x1=round(x1 - X0, 3), y1=round(y1 - Y0, 3),
                      rot=f.GetOrientationDegrees(), label=label, note=NOTE.get(ref, "")))
outline = [[(round(x - X0, 3), round(y - Y0, 3)) for x, y in e] for e in edge]
json.dump(dict(w=W, h=H, thick=1.6, outline=outline, holes=[(round(x - X0, 3), round(y - Y0, 3), r) for x, y, r in holes if r > 0.5], parts=parts),
          open(os.path.join(HERE, "board.json"), "w"), ensure_ascii=False)
import shutil; shutil.copy(os.path.join(HERE, "board.json"), os.path.join(CASE, "board.json"))
print("parts", len(parts))
