"""部品面の GND パッドのうち、そばの GND ビアが電極面の GND ベタに乗っていないもの（電極の真裏など）を探す。
route_full.py がこれらを線でベタ（またはベタに乗ったビア）までつなぐ"""
import pcbnew


def plane_fill(b):
    z = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.B_Cu)][0]
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    return z.GetFilledPolysList(pcbnew.B_Cu)


def targets(b):
    fill = plane_fill(b)
    vias = [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"]
    good = [v for v in vias if fill.Contains(v.GetPosition())]
    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "GND"]
    need = []
    for f in b.GetFootprints():
        if f.GetReference() in ("U1", "U4", "J4"):
            continue
        for p in f.Pads():
            if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not p.IsOnLayer(pcbnew.F_Cu):
                continue
            if f.GetReference() == "U6" and p.GetNumber() == "5":
                continue
            c = p.GetPosition()
            ends = [t.GetEnd() if t.GetStart() == c else t.GetStart() for t in tracks if c in (t.GetStart(), t.GetEnd())]
            if not any(e == v.GetPosition() for e in ends for v in good):
                need.append((f.GetReference() + "." + p.GetNumber(), p))
    return need, good, fill
