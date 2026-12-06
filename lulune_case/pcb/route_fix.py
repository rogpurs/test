"""route_full.py の結果を仕上げる：
  1. 電極面の大きな GND ベタから離れた GND パッド（信号線に囲まれた部品面のベタの島など）を線でつなぐ。
     通れなければ、じゃまをしている信号線をいったん外して GND を先に通し、信号線を引き直す
  2. 残った信号線を引く（足りなければ同じく外して引き直す）
python3 route_fix.py routed.kicad_pcb out.kicad_pcb"""
import os, sys, time, random
import numpy as np
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autoroute as A  # noqa: E402
import gndcheck  # noqa: E402

A.W_SIG = 0.15          # 細い線（JLC の下限 0.1、EasyEDA の既定 6mil=0.15 以内）
PLACED = os.path.join(A.OUT, "lulune_board_placed.kicad_pcb")
src, dst = sys.argv[1], sys.argv[2]
random.seed(1)

pb = pcbnew.LoadBoard(PLACED)
r = A.Router(pb); r.load(); r.failed = []
key = lambda t: (t.GetNetname(), t.GetClass(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)
fixed = {key(t) for t in pb.GetTracks()}
for t in pcbnew.LoadBoard(src).GetTracks():
    if key(t) in fixed:
        continue
    n = t.GetNetname()
    if t.GetClass() == "PCB_VIA":
        p = (A.tomm(t.GetPosition().x), A.tomm(t.GetPosition().y))
        r.new_vias.append((n, p)); r.add_via_obs(n, p, A.VIA_D)
    else:
        li = A.LAYERS.index(t.GetLayer())
        a = (A.tomm(t.GetStart().x), A.tomm(t.GetStart().y)); bb = (A.tomm(t.GetEnd().x), A.tomm(t.GetEnd().y))
        w = A.tomm(t.GetWidth())
        r.new_tracks.append((n, li, a, bb, w)); r.add_seg(n, li, a, bb, w)


def make_board(path):
    b = pcbnew.LoadBoard(PLACED)
    r.b = b
    r.write()
    b.Save(path)
    b = pcbnew.LoadBoard(path)
    return b


def target(G):
    tgt = np.zeros((2, A.NY, A.NX), bool)
    for L, one in G["main_pieces"]:
        sh = pcbnew.SHAPE_POLY_SET(one); sh.Deflate(A.mm(0.35), 16)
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
            sl = A.capsule_mask((A.tomm(it.GetStart().x), A.tomm(it.GetStart().y)),
                                (A.tomm(it.GetEnd().x), A.tomm(it.GetEnd().y)), A.tomm(it.GetWidth()) / 2)
            if sl:
                j0, j1, i0, i1, m = sl; tgt[A.LAYERS.index(it.GetLayer()), j0:j1, i0:i1] |= m
    return tgt


def pad_mask(p):
    pc = np.zeros((2, A.NY, A.NX), bool)
    for li in (0, 1):
        if p.IsOnLayer(A.LAYERS[li]): pc[li] = r.pad_cells(p, li)
    return pc


def gnd_path(pc, tgt, ideal=False):
    for w in (A.W_PWR, A.W_SIG):
        if ideal:
            saved = r.cover, r.vcover
            r.cover = {k: c.copy() for k, c in r.base_cover.items()}; r.vcover = r.base_vcover.copy()
        free, vfree = r.free_map("GND", w)
        if ideal:
            r.cover, r.vcover = saved
        path = r.astar("GND", w, pc, tgt & free, free, vfree, (0, A.NY, 0, A.NX))
        if path:
            return w, path
    return None, None


def path_blockers(w, path):
    """経路（格子）にぶつかる、ほかのネットの新しい線・ビア"""
    pts = {}
    for li, j, i in path:
        pts.setdefault(li, []).append((A.X0 + i * A.G, A.Y0 + j * A.G))
    out = set()
    for (n, li, a, b, tw) in r.new_tracks:
        if n == "GND" or n in out: continue
        for lj, ps in pts.items():
            if lj == li and any(A.seg_dist(a, b, p, p) < tw / 2 + w / 2 + A.CLR + 0.05 for p in ps[::2]):
                out.add(n); break
    for (n, p) in r.new_vias:
        if n == "GND" or n in out: continue
        if any(A.seg_dist(p, p, q, q) < A.VIA_D / 2 + w / 2 + A.CLR + 0.05 for ps in pts.values() for q in ps[::2]):
            out.add(n)
    return out


sig = [n for n in r.pads if n and n != "GND"]
t0 = time.time()
tmp = dst + ".tmp.kicad_pcb"
for it in range(60):
    b = make_board(tmp)
    G = gndcheck.check(b, detail=True)
    sig_bad = [n for n in sig if r.route_net(n)]
    r.failed = []
    lost = G["lost"]
    print("iter", it, "GND lost", [f"{p.GetParentFootprint().GetReference() if hasattr(p.GetParentFootprint(), 'GetReference') else ''}{r.plabel.get(p.m_Uuid.AsString(), '?')}" for p in lost],
          "signal bad", sig_bad, flush=True)
    if (not lost and not sig_bad) or time.time() - t0 > 1800:
        break
    if lost:
        tgt = target(G)
        p = lost[0]
        pc = pad_mask(p)
        w, path = gnd_path(pc, tgt)
        if path:
            r.commit("GND", w, path); continue
        w, path = gnd_path(pc, tgt, ideal=True)
        if not path:
            print("  GND 通り道なし", r.plabel.get(p.m_Uuid.AsString()), flush=True); lost = lost[1:]
            if not lost and not sig_bad: break
            continue
        blk = path_blockers(w, path)
        print("  外す", sorted(blk), flush=True)
        for n in blk: r.rip(n)
        w, path = gnd_path(pc, tgt)
        if path:
            r.commit("GND", w, path)
        for n in sorted(blk, key=lambda n: A.net_len(r, n)):
            r.route_net(n)
        r.failed = []
    elif sig_bad:
        n = sig_bad[0]
        blk, _ = A.blockers(r, n); blk = list(blk); random.shuffle(blk)
        for m in [n] + blk: r.rip(m)
        for m in [n] + blk: r.route_net(m)
        r.failed = []
b = make_board(dst)
for t in b.GetTracks(): t.SetLocked(True)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(dst)
os.remove(tmp)
print("done", gndcheck.check(pcbnew.LoadBoard(dst)))
