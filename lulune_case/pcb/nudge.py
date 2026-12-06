"""格子の丸めで出た 0.01mm 程度の間隔不足を、その場所だけ直す
python3 nudge.py board.kicad_pcb"""
import sys
import pcbnew


def near(p, x, y):
    return abs(pcbnew.ToMM(p.x) - x) < 0.005 and abs(pcbnew.ToMM(p.y) - y) < 0.005


def move_point(b, x, y, dx, dy):
    """(x, y) にあるビアと線の端を (dx, dy) だけ動かす"""
    to = pcbnew.VECTOR2I(pcbnew.FromMM(x + dx), pcbnew.FromMM(y + dy))
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            if near(t.GetPosition(), x, y): t.SetPosition(to)
        else:
            if near(t.GetStart(), x, y): t.SetStart(to)
            if near(t.GetEnd(), x, y): t.SetEnd(to)


def width(b, x0, y0, x1, y1, w):
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA" and near(t.GetStart(), x0, y0) and near(t.GetEnd(), x1, y1):
            t.SetWidth(pcbnew.FromMM(w))


b = pcbnew.LoadBoard(sys.argv[1])
FIX = {
    "out/fin_2.kicad_pcb": [
        ("move", 138.3, 134.35, 0.02, 0.02),                 # +3V3 ビア ↔ C9（0.146 → 0.15 以上）
        ("width", 150.05, 105.55, 147.6, 105.55, 0.3),       # GND 線 ↔ D1 の穴
        ("width", 147.6, 105.55, 146.0, 107.15, 0.3),
    ],
}
# 電極の真裏で GND ベタに乗らないビア（と、そこへの短い線）は消す。そのパッドは別の線でつながっている
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
z = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.B_Cu)][0]
fill = z.GetFilledPolysList(pcbnew.B_Cu)
for v in [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"]:
    p = v.GetPosition()
    if fill.Contains(p):
        continue
    onb = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetLayer() == pcbnew.B_Cu and p in (t.GetStart(), t.GetEnd())]
    if onb:
        continue
    for t in [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and p in (t.GetStart(), t.GetEnd())]:
        b.Delete(t)
    b.Delete(v)
    print("ビアを消した", pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))
for f in FIX.get(sys.argv[1], []):
    (move_point if f[0] == "move" else width)(b, *f[1:])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(sys.argv[1])
