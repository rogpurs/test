"""ビアを置けなかった部品面の GND パッドを、部品面のベタに頼らず線でつなぐ（自動配線のあとでベタが切れても大丈夫なように）
python3 gnd_tie.py  → out/lulune_board_placed.kicad_pcb に書き足す"""
import os, sys
import numpy as np
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autoroute as A  # noqa: E402
import gndcheck  # noqa: E402

PCB = os.path.join(A.OUT, "lulune_board_placed.kicad_pcb")
b = pcbnew.LoadBoard(PCB)
G = gndcheck.check(b, detail=True)
r = A.Router(b); r.load(); r.failed = []
# 目標：電極面のベタ（少し内側）＋ビア＋線（＝部品面のベタを通らずにつながっているもの）
tgt = np.zeros((2, A.NY, A.NX), bool)
for L, one in G["main_pieces"]:
    if L != pcbnew.B_Cu:
        continue
    sh = pcbnew.SHAPE_POLY_SET(one); sh.Deflate(A.mm(0.35), 16)
    for i in range(sh.OutlineCount()):
        m = A.poly_mask([A.sps_polys(sh)[i]])
        for h in range(sh.HoleCount(i)):
            o = sh.CHole(i, h)
            m &= ~A.poly_mask([[(A.tomm(o.CPoint(k).x), A.tomm(o.CPoint(k).y)) for k in range(o.PointCount())]])
        tgt[1] |= m
tracks = [t for t in b.GetTracks() if t.GetNetname() == "GND"]
for t in tracks:
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition(); tgt[:, A.gy(A.tomm(p.y)), A.gx(A.tomm(p.x))] = True
    elif t.GetLayer() in A.LAYERS:
        sl = A.capsule_mask((A.tomm(t.GetStart().x), A.tomm(t.GetStart().y)), (A.tomm(t.GetEnd().x), A.tomm(t.GetEnd().y)), A.tomm(t.GetWidth()) / 2)
        if sl:
            j0, j1, i0, i1, m = sl; tgt[A.LAYERS.index(t.GetLayer()), j0:j1, i0:i1] |= m
todo = []
for f in b.GetFootprints():
    if f.GetReference() in ("U1", "U4"):
        continue
    for p in f.Pads():
        if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not p.IsOnLayer(pcbnew.F_Cu):
            continue
        if f.GetReference() == "U6" and p.GetNumber() == "5":
            continue
        pc = np.zeros((2, A.NY, A.NX), bool); pc[0] = r.pad_cells(p, 0)
        if not (pc & tgt).any():
            todo.append((f.GetReference() + "." + p.GetNumber(), pc))
for key, pc in todo:
    ok = False
    for w in (0.3, 0.25):
        free, vfree = r.free_map("GND", A.W_PWR if w > 0.28 else A.W_PWR_MIN)
        path = r.astar("GND", w, pc, tgt & free, free, vfree, (0, A.NY, 0, A.NX))
        if path:
            r.commit("GND", w, path)
            for li, j, i in path: tgt[li, j, i] = True
            tgt |= pc; ok = True; break
    print("GND", key, "ok" if ok else "fail")
r.write()
for t in b.GetTracks(): t.SetLocked(True)
b.Save(PCB)
b = pcbnew.LoadBoard(PCB); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(PCB)
