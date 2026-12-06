"""EasyEDA の自動配線が毎回つなぎ損ねるネットだけ、先に配線して固定する（自前の格子 A*、autoroute.py）
python3 route_extra.py  → out/lulune_board_placed.kicad_pcb に書き足す"""
import os, sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autoroute as A  # noqa: E402

NETS = ["PROX_E", "IO9", "NFC_PWR", "VBUS"]
path = os.path.join(A.OUT, "lulune_board_placed.kicad_pcb")
b = pcbnew.LoadBoard(path)
r = A.Router(b)
r.load()
r.failed = []
for n in (sys.argv[1:] or NETS):
    f = r.route_net(n)
    print(n, "fail " + str([x for x in r.failed if x[0] == n]) if f else "ok", flush=True)
for t in r.new_tracks:
    pass
r.write()
for t in b.GetTracks():
    t.SetLocked(True)
b.Save(path)
b = pcbnew.LoadBoard(path)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(path)
print("tracks", len(r.new_tracks), "vias", len(r.new_vias))
