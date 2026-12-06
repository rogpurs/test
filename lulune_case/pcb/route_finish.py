"""route_full.py の結果に、残った線だけを足す（ほかの線は固定のまま）
python3 route_finish.py in.kicad_pcb out.kicad_pcb"""
import os, sys
import numpy as np
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autoroute as A  # noqa: E402
import gndcheck  # noqa: E402


# 残りは細い線（0.15mm。JLC の下限 0.1、EasyEDA の既定 6mil=0.15 に収まる）で通す
A.W_SIG = 0.15
src, dst = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(src)
G = gndcheck.check(b, detail=True)
r = A.Router(b); r.load(); r.failed = []
bad = []
for n in r.pads:
    if n and n != "GND":
        f = r.route_net(n)
        if f: bad.append(n)
# GND：電極面の大きなベタから離れているパッド → ベタ・つながっている GND の銅へ線を引く
tgt = np.zeros((2, A.NY, A.NX), bool)
for L, one in G["main_pieces"]:
    sh = pcbnew.SHAPE_POLY_SET(one)
    sh.Deflate(A.mm(0.35), 16)
    li = A.LAYERS.index(L)
    for i in range(sh.OutlineCount()):
        m = A.poly_mask([A.sps_polys(sh)[i]])
        for h in range(sh.HoleCount(i)):
            o = sh.CHole(i, h)
            m &= ~A.poly_mask([[(A.tomm(o.CPoint(k).x), A.tomm(o.CPoint(k).y)) for k in range(o.PointCount())]])
        tgt[li] |= m
for it in G["main_items"]:
    if isinstance(it, pcbnew.PAD):
        for li in (0, 1):
            if it.IsOnLayer(A.LAYERS[li]): tgt[li] |= r.pad_cells(it, li)
    elif it.GetClass() == "PCB_VIA":
        p = it.GetPosition(); tgt[:, A.gy(A.tomm(p.y)), A.gx(A.tomm(p.x))] = True
    elif it.GetLayer() in A.LAYERS:
        sl = A.capsule_mask((A.tomm(it.GetStart().x), A.tomm(it.GetStart().y)), (A.tomm(it.GetEnd().x), A.tomm(it.GetEnd().y)), A.tomm(it.GetWidth()) / 2)
        if sl:
            j0, j1, i0, i1, m = sl; tgt[A.LAYERS.index(it.GetLayer()), j0:j1, i0:i1] |= m
for p in G["lost"]:
    pc = np.zeros((2, A.NY, A.NX), bool)
    for li in (0, 1):
        if p.IsOnLayer(A.LAYERS[li]): pc[li] = r.pad_cells(p, li)
    if (tgt & pc).any():
        continue
    ok = False
    for w in (A.W_PWR, A.W_SIG):
        free, vfree = r.free_map("GND", w)
        path = r.astar("GND", w, pc, tgt & free, free, vfree, (0, A.NY, 0, A.NX))
        if path:
            r.commit("GND", w, path)
            for li, j, i in path: tgt[li, j, i] = True
            tgt |= pc; ok = True; break
    print("GND", r.plabel[p.m_Uuid.AsString()], "ok" if ok else "fail")
print("signal fail", bad, r.failed, "new", len(r.new_tracks), len(r.new_vias))
r.write()
for t in b.GetTracks(): t.SetLocked(True)
b.Save(dst)
b = pcbnew.LoadBoard(dst)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity()
print("KiCad unconnected:", b.GetConnectivity().GetUnconnectedCount(False))
b.Save(dst)
