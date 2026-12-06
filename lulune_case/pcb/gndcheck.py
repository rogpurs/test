"""GND のつながりを、ベタを島ごとに分けて調べる（どの島・パッドが電極面の大きなベタから離れているか）
python3 gndcheck.py board.kicad_pcb"""
import sys
import pcbnew


def check(b, fill=True, detail=False):
    if fill:
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    c = b.GetConnectivity()
    par = {}

    def f(k):
        while par.setdefault(k, k) != k:
            par[k] = par[par[k]]; k = par[k]
        return k

    def u(a, bb):
        par[f(a)] = f(bb)
    items = [p for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname() == "GND"]
    items += [t for t in b.GetTracks() if t.GetNetname() == "GND"]
    pieces = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != "GND":
            continue
        for L in z.GetLayerSet().Seq():
            fp_ = z.GetFilledPolysList(L)
            for i in range(fp_.OutlineCount()):
                one = pcbnew.SHAPE_POLY_SET()
                one.AddOutline(fp_.COutline(i))
                pieces.append((f"zone{L}_{i}", L, one, fp_.COutline(i).Area()))
    for it in items:
        k = it.m_Uuid.AsString(); f(k)
        for x in list(c.GetConnectedPads(it)) + list(c.GetConnectedTracks(it)):
            if x.GetNetname() == "GND":
                u(k, x.m_Uuid.AsString())
        for name, L, one, _ in pieces:
            if not it.IsOnLayer(L):
                continue
            if isinstance(it, pcbnew.PCB_TRACK) and it.GetClass() != "PCB_VIA":
                pts = [it.GetStart(), it.GetEnd()]
            else:
                pts = [it.GetPosition()]
            if isinstance(it, pcbnew.PAD):
                rad = int(max(it.GetSize().x, it.GetSize().y) / 2) + pcbnew.FromMM(0.01)
            else:
                rad = int(it.GetWidth() / 2) + pcbnew.FromMM(0.01)
            if any(one.Collide(p, rad) for p in pts):
                u(k, name)
    for name, *_ in pieces:
        f(name)
    main = f(max((p for p in pieces if p[1] == pcbnew.B_Cu), key=lambda p: p[3])[0])
    lost_pads = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND" and f(p.m_Uuid.AsString()) != main:
                lost_pads.append(fp.GetReference() + "." + p.GetNumber())
    lost_pieces = [(n, round(a / 1e12, 2)) for n, L, one, a in pieces if f(n) != main]
    if detail:
        return {"lost": [p for fp in b.GetFootprints() for p in fp.Pads()
                         if p.GetNetname() == "GND" and f(p.m_Uuid.AsString()) != main],
                "main_items": [it for it in items if f(it.m_Uuid.AsString()) == main],
                "main_pieces": [(L, one) for n, L, one, a in pieces if f(n) == main]}
    return lost_pads, lost_pieces


if __name__ == "__main__":
    print(check(pcbnew.LoadBoard(sys.argv[1])))
