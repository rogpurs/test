"""autoroute.py の結果に残った接続だけを、細い線（0.15mm、間隔 0.1mm）で仕上げる"""
import os, sys
import pcbnew
import autoroute as A
A.CLR = 0.10
A.W_SIG = A.W_PWR = 0.15
src = os.path.join(A.OUT, "lulune_board.kicad_pcb")
b = pcbnew.LoadBoard(src)
r = A.Router(b)
r.load()
nets = sys.argv[1:]
r.failed = []
for n in nets:
    r.nets[n] = 0.15
    f = r.route_net(n)
    print(n, "fail" if f else "ok", flush=True)
r.write()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
print("KiCad unconnected:", b.GetConnectivity().GetUnconnectedCount(False))
b.Save(os.path.join(A.OUT, "lulune_board_fin.kicad_pcb"))
