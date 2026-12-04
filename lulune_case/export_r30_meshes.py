"""RYRR30D 版の各パーツを STL（組み立て座標）で out_r30/mesh/ に出力（図の作成用）"""
import os, sys
import cadquery as cq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lulune_case_r30 as L  # noqa: E402

od = os.path.join(L.HERE, "out_r30", "mesh")
os.makedirs(od, exist_ok=True)
P = L.build()
for k in ("body", "base", "module", "pcb", "pcb_parts", "battery", "speaker"):
    cq.exporters.export(P[k], os.path.join(od, k + ".stl"), tolerance=0.05, angularTolerance=0.2)
# スマホのプレビュー用（三角形の頂点を Float32 の base64 にした JSON。.stl は配信できないため）
import base64, struct  # noqa: E402
pv = os.path.join(L.HERE, "preview_r30", "mesh")
os.makedirs(pv, exist_ok=True)
for k in ("body", "base", "module", "pcb", "pcb_parts", "battery", "speaker"):
    tol = (0.02, 0.1) if k in ("body", "base") else (0.05, 0.2)
    vs, tris = P[k].val().tessellate(*tol) if hasattr(P[k], "val") else P[k].tessellate(*tol)
    flat = [c for t in tris for i in t for c in (vs[i].x, vs[i].y, vs[i].z)]
    data = struct.pack("<%df" % len(flat), *flat)
    open(os.path.join(pv, k + ".json"), "w").write(
        '{"tris": %d, "pos": "%s"}' % (len(tris), base64.b64encode(data).decode()))
print("ok")
# 詳しい形（色つき）で スピーカー・電池・基板・部品 を上書き＋ケーブル
import runpy  # noqa: E402
runpy.run_path(os.path.join(L.HERE, "preview_r30", "make_detail.py"), run_name="__main__")
