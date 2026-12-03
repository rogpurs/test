"""ビューア用のバイナリSTLを viewer/ に出力（組み立て座標のまま）"""
import os, struct, sys
import numpy as np
import cadquery as cq
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import lulune_case as L  # noqa: E402


def write_stl(wp, path, tol=0.08):
    vs, fs = [], []
    for so in wp.vals():
        v, f = so.tessellate(tol, 0.2)
        o = len(vs)
        vs += [x.toTuple() for x in v]
        fs += [(a + o, b + o, c + o) for a, b, c in f]
    v = np.array(vs, dtype=np.float32); f = np.array(fs)
    p = v[f]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    with open(path, "wb") as fh:
        fh.write(b"lulune".ljust(80, b" ")); fh.write(struct.pack("<I", len(f)))
        rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        rec["n"] = n; rec["v"] = p
        fh.write(rec.tobytes())
    print(os.path.basename(path), len(f), "tris", os.path.getsize(path) // 1024, "KB")


s_nfc = (L.S_ANT_TOP + L.S_ANT_BOT) / 2
s_logo = (L.S_PCB_END + L.ZFT / L.cA) / 2
parts = {
    "base": L.make_base(),
    "body": L.make_body(),
    "pcb": L.make_pcb_ref(),
    "battery": L.make_bat_ref(),
    "switch": L.make_sw_ref(),
    "pin": L.pin_in_assembly(L.make_pin(0.0)),
    "sticker": L.face_wp(s_nfc, L.STICKER_DEPTH).placeSketch(
        cq.Sketch().rect(L.NFC_STICKER, L.NFC_STICKER).vertices().fillet(5)).extrude(0.35).union(
        L.face_wp(s_logo, L.STICKER_DEPTH).placeSketch(
            cq.Sketch().rect(*L.LOGO_STICKER).vertices().fillet(3)).extrude(0.35)),
    "led": L.face_wp(L.S_ANT_BOT + L.LED_S_BELOW_ANT, L.WALL_FRONT - 0.5)
    .rect(L.SLIT_L, L.SLIT_W).extrude(L.WALL_FRONT - 0.55),
    "ferrite": L.face_wp((L.S_ANT_TOP + L.S_ANT_BOT) / 2 + 0.5, L.K_PCB_B + L.FERRITE_T)
    .rect(L.ANT_SIZE + 2, L.ANT_SIZE + 1).extrude(L.FERRITE_T),
}
for k, w in parts.items():
    write_stl(w, os.path.join(HERE, k + ".stl"))
import json
json.dump({"pivotY": L.BASE_T, "pivotZ": L.BASE_TOP, "lift": L.HOOK_LIP_H + 1.5,
           "vhb": L.VHB_T, "H": L.BODY_H, "W": L.BODY_W, "tamperX": L.TAMPER_X},
          open(os.path.join(HERE, "meta.json"), "w"))

# 公開用：メッシュと meta を meshes.js にまとめる（ホスティングは STL を配信できないため）
import base64
names = list(parts.keys())
with open(os.path.join(HERE, "meshes.js"), "w") as fh:
    fh.write("window.LULUNE_META=" + open(os.path.join(HERE, "meta.json")).read() + ";\n")
    fh.write("window.LULUNE_MESHES={\n")
    for k in names:
        fh.write(f'"{k}":"' + base64.b64encode(open(os.path.join(HERE, k + ".stl"), "rb").read()).decode() + '",\n')
    fh.write("};\n")
print("meshes.js", os.path.getsize(os.path.join(HERE, "meshes.js")) // 1024, "KB")
