"""RYRR30D 版の各パーツを STL（組み立て座標）で out_r30/mesh/ に出力（図の作成用）"""
import os, sys
import cadquery as cq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lulune_case_r30 as L  # noqa: E402

od = os.path.join(L.HERE, "out_r30", "mesh")
os.makedirs(od, exist_ok=True)
P = L.build()
for k in ("body", "base", "module", "pcb", "battery", "speaker"):
    cq.exporters.export(P[k], os.path.join(od, k + ".stl"), tolerance=0.05, angularTolerance=0.2)
print("ok")
