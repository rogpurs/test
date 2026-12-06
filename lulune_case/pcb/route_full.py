"""全部の信号を自前の格子 A*（autoroute.py）で配線。GND は両面のベタ＋ビアでつなぐので配線しない。
python3 route_full.py <seed> [out]  → 未配線が最少の状態を保存"""
import os, sys, random, time
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autoroute as A  # noqa: E402

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(A.OUT, f"routed_{seed}.kicad_pcb")
src = os.path.join(A.OUT, "lulune_board_placed.kicad_pcb")
b = pcbnew.LoadBoard(src)
r = A.Router(b); r.load(); r.failed = []
nets = [n for n in r.pads if n and n != "GND" and len(r.pads[n]) + len(r.track_list(n)) + len(r.via_list(n)) >= 2]
random.seed(seed)
nets.sort(key=lambda n: A.net_len(r, n) * random.uniform(0.8, 1.25))
status = {n: r.route_net(n) for n in nets}
best = (sum(1 for v in status.values() if v), list(r.new_tracks), list(r.new_vias))
t0 = time.time()
for it in range(80):
    bad = [n for n, c in status.items() if c]
    print("iter", it, "bad", bad, flush=True)
    if not bad or time.time() - t0 > 1500:
        break
    net = bad[it % len(bad)]
    blk, _ = A.blockers(r, net); blk.discard("GND"); blk = list(blk); random.shuffle(blk)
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
