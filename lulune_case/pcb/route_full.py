"""全部の信号を自前の格子 A*（autoroute.py）で配線。GND は両面のベタ＋ビアでつなぐので配線しない。
python3 route_full.py <seed> [out]  → 未配線が最少の状態を保存"""
import os, sys, random, time
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autoroute as A  # noqa: E402
import numpy as np  # noqa: E402
import gnd_targets  # noqa: E402

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(A.OUT, f"routed_{seed}.kicad_pcb")
src = os.path.join(A.OUT, "lulune_board_placed.kicad_pcb")
b = pcbnew.LoadBoard(src)
r = A.Router(b); r.load(); r.failed = []

# 部品面の GND パッドで、電極面のベタに届くビアがないもの → 線でベタまでつなぐ（擬似ネット "GND"）
need, good, fill = gnd_targets.targets(b)
GMASK = np.zeros((2, A.NY, A.NX), bool)
sh = pcbnew.SHAPE_POLY_SET(fill); sh.Deflate(A.mm(0.4), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, A.mm(0.01)) \
    if hasattr(pcbnew, "CORNER_STRATEGY_ROUND_ALL_CORNERS") else sh.Deflate(A.mm(0.4), 16)
for i in range(sh.OutlineCount()):
    m = A.poly_mask([A.sps_polys(sh)[i]])
    for h in range(sh.HoleCount(i)):
        o = sh.CHole(i, h)
        m &= ~A.poly_mask([[(A.tomm(o.CPoint(k).x), A.tomm(o.CPoint(k).y)) for k in range(o.PointCount())]])
    GMASK[1] |= m
for v in good:
    p = v.GetPosition(); GMASK[:, A.gy(A.tomm(p.y)), A.gx(A.tomm(p.x))] = True
print("GND をつなぐパッド", [k for k, _ in need], flush=True)
_orig = r.route_net


def route_gnd():
    if not need:
        return 0
    tree = GMASK.copy()
    paths = np.zeros_like(tree)
    for (n, li, a, bb, tw) in r.new_tracks:
        if n == "GND":
            sl = A.capsule_mask(a, bb, tw / 2)
            if sl:
                j0, j1, i0, i1, m = sl; paths[li, j0:j1, i0:i1] |= m
    fails = 0
    for key, p in need:
        pc = np.zeros((2, A.NY, A.NX), bool)
        pc[0] = r.pad_cells(p, 0)
        if (paths & pc).any():
            continue
        path = None
        for w in (A.W_PWR, A.W_SIG):
            free, vfree = r.free_map("GND", w)
            # 目標のマス自体は A* で「通れる」扱いになるので、ほかのネットの銅と重なるマスは外す
            path = r.astar("GND", w, pc, (tree & free) | paths, free, vfree, (0, A.NY, 0, A.NX))
            if path:
                r.commit("GND", w, path)
                for li, j, i in path:
                    paths[li, j, i] = True
                paths |= pc
                break
        if not path:
            fails += 1; r.failed.append(("GND", key))
    return fails


r.route_net = lambda n: route_gnd() if n == "GND" else _orig(n)
nets = [n for n in r.pads if n and n != "GND" and len(r.pads[n]) + len(r.track_list(n)) + len(r.via_list(n)) >= 2]
random.seed(seed)
nets.sort(key=lambda n: A.net_len(r, n) * random.uniform(0.8, 1.25))
status = {n: r.route_net(n) for n in nets}
status["GND"] = r.route_net("GND")
best = (sum(1 for v in status.values() if v), list(r.new_tracks), list(r.new_vias))
t0 = time.time()
for it in range(400):
    bad = [n for n, c in status.items() if c]
    print("iter", it, "bad", bad, flush=True)
    if not bad or time.time() - t0 > 2400:
        break
    net = bad[it % len(bad)]
    blk, _ = A.blockers(r, net); blk = list(blk); random.shuffle(blk)
    for n in [net] + blk: r.rip(n)
    r.failed = []
    for n in [net] + blk: status[n] = r.route_net(n)
    nb = sum(1 for v in status.values() if v)
    if nb < best[0]:
        best = (nb, list(r.new_tracks), list(r.new_vias))
r.new_tracks, r.new_vias = best[1], best[2]
print("best unrouted nets", best[0], flush=True)
r.write()
for t in b.GetTracks():
    t.SetLocked(True)
b.Save(out)
b = pcbnew.LoadBoard(out)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity()
print("KiCad unconnected:", b.GetConnectivity().GetUnconnectedCount(False), flush=True)
b.Save(out)
