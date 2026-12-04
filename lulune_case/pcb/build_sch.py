"""design.py から KiCad の回路図（.kicad_sch）を作る。

各部品の端子にネット名のラベルを直接付ける方式（線は引かない）。同じ名前のラベルどうしがつながる。
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
G = 2.54


def uid():
    return str(uuid.uuid4())


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


FONT = "(effects (font (size 1.27 1.27)))"
FONT_H = "(effects (font (size 1.27 1.27)) hide)"

GROUPS = [
    ("電源（電池 / USB-C → VBAT → LDO 3.3V）", ["J1", "Q1", "R1", "D3", "C1", "U2", "C2", "C3",
                                              "J2", "R2", "R17"]),
    ("ESP32-S3", ["U1", "C5", "C6", "R3", "C7", "R4", "J3", "J4", "R5", "R6", "C8"]),
    ("音声アンプ（NS4168）", ["U4", "C9", "C10"]),
    ("LED（リバースマウント）", ["D1", "D2", "R7", "R8"]),
    ("NFC PN7161", ["U3", "Y1", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "C19", "C20",
                    "C21", "C22", "C23", "R9", "R10", "R11", "R12"]),
    ("アンテナ整合（TX1 側 / TX2 側）", ["L2", "C24", "C26", "C28", "C30", "C32", "R13", "R15", "C34",
                                       "L3", "C25", "C27", "C29", "C31", "C33", "R14", "R16", "C35",
                                       "AE1"]),
]


def sym_def(name, pins, kind):
    """pins: [(num, name)]。kind: R/C/L/LED/TP/IC。戻り値 (lib_symbol 文字列, {num: (x, y)} 端子の位置)"""
    pos = {}
    body = []
    pin_s = []
    if kind in ("R", "C", "L", "LED"):
        w = 2.54
        body.append(f"(rectangle (start -{w} 1.016) (end {w} -1.016) (stroke (width 0.254) (type default)) "
                    f"(fill (type none)))")
        for num, x, ang in (("1", -5.08, 0), ("2", 5.08, 180)):
            pin_s.append(f'(pin passive line (at {x} 0 {ang}) (length 2.54) (name "~" {FONT}) '
                         f'(number "{num}" {FONT}))')
            pos[num] = (x, 0)
        if kind == "LED":
            body.append("(polyline (pts (xy -1 1) (xy -1 -1) (xy 1 0) (xy -1 1)) (stroke (width 0.2) (type default)) "
                        "(fill (type none)))")
    elif kind == "TP":
        body.append("(circle (center 0 0) (radius 1.016) (stroke (width 0.254) (type default)) (fill (type none)))")
        pin_s.append(f'(pin passive line (at -5.08 0 0) (length 4.064) (name "~" {FONT}) (number "1" {FONT}))')
        pos["1"] = (-5.08, 0)
    else:
        n = len(pins)
        left = pins[: (n + 1) // 2]
        right = pins[(n + 1) // 2:]
        rows = max(len(left), len(right))
        wmax = max(len(p[1]) for p in pins)
        w = max(7.62, round((wmax * 1.27 + 2.54) / G) * G)
        h = rows * G + G
        body.append(f"(rectangle (start -{w} {h / 2}) (end {w} -{h / 2}) (stroke (width 0.254) (type default)) "
                    f"(fill (type background)))")
        for side, lst in ((-1, left), (1, right)):
            for i, (num, pname) in enumerate(lst):
                y = round((h / 2 - G - i * G) / 1.27) * 1.27
                x = side * (w + 2.54)
                ang = 0 if side < 0 else 180
                pin_s.append(f'(pin passive line (at {x} {y:.2f} {ang}) (length 2.54) (name {q(pname)} {FONT}) '
                             f'(number {q(num)} {FONT}))')
                pos[num] = (x, y)
    s = (f'(symbol {q("lulune:" + name)} (in_bom yes) (on_board yes)\n'
         f'  (property "Reference" "U" (at 0 0 0) {FONT})\n'
         f'  (property "Value" {q(name)} (at 0 0 0) {FONT})\n'
         f'  (property "Footprint" "" (at 0 0 0) {FONT_H})\n'
         f'  (property "Datasheet" "" (at 0 0 0) {FONT_H})\n'
         f'  (symbol {q(name + "_0_1")} {" ".join(body)})\n'
         f'  (symbol {q(name + "_1_1")} {" ".join(pin_s)})\n)')
    return s, pos


def build():
    root = uid()
    parts = {p["ref"]: p for p in D.P}
    # アンテナ（コイル）も回路図に記号として載せる（基板では銅パターン）
    parts["AE1"] = dict(ref="AE1", value="NFC antenna 45x45 3T (PCB)", fp="", lcsc="",
                        pins={"1": D.ANT_NETS[0], "2": D.ANT_NETS[1]}, sym="L", dnp=False, note="")
    libs, placed, labels, ncs, texts = {}, [], [], [], []
    X0, Y0 = 30 * G, 20 * G
    col_x = X0
    for gname, refs in GROUPS:
        y = Y0
        texts.append((col_x - 10, y - 8, gname))
        colw = 0
        for ref in refs:
            p = parts[ref]
            sym = p["sym"]
            if isinstance(sym, list):
                key = p["value"].split("/")[0].replace("+", "").replace(" ", "_")
                kind = "IC"
                pins = sym
            else:
                key, kind, pins = {"R": ("R", "R", None), "C": ("C", "C", None), "L": ("L", "L", None),
                                   "LED": ("LED", "LED", None), "TP": ("TestPad", "TP", None)}[sym]
            if key not in libs:
                libs[key] = sym_def(key, pins or [], kind)
            ldef, pos = libs[key]
            ys = [v[1] for v in pos.values()]
            hh = (max(ys) - min(ys)) if ys else 0
            y += hh / 2 + G * 2
            y = round(y / G) * G
            placed.append((p, key, col_x, y))
            for num, (px, py) in pos.items():
                net = p["pins"].get(num, "")
                ax, ay = col_x + px, y - py
                if net:
                    ang = 180 if px < 0 else 0
                    labels.append((net, ax, ay, ang))
                else:
                    ncs.append((ax, ay))
            xs = [v[0] for v in pos.values()]
            colw = max(colw, max(xs) - min(xs) if xs else 0)
            y += hh / 2 + G * 3
        col_x += round((colw + 40 * G / 2.54 * 1.0 + 30) / G) * G

    o = ['(kicad_sch (version 20230121) (generator eeschema)', f'  (uuid {root})', '  (paper "A1")',
         '  (title_block (title "Lulune NFC reader") (comment 1 "generated from design.py"))',
         '  (lib_symbols']
    for key, (ldef, _) in libs.items():
        o.append("    " + ldef.replace("\n", "\n    "))
    o.append("  )")
    for (tx, ty, t) in texts:
        o.append(f'  (text {q(t)} (at {tx:.2f} {ty:.2f} 0) (effects (font (size 2.54 2.54)) (justify left bottom)) '
                 f'(uuid {uid()}))')
    for p, key, x, y in placed:
        fp = p["fp"]
        o.append(f'  (symbol (lib_id {q("lulune:" + key)}) (at {x:.2f} {y:.2f} 0) (unit 1) '
                 f'(in_bom {"no" if p["dnp"] or not fp else "yes"}) (on_board {"yes" if fp else "no"}) '
                 f'(dnp {"yes" if p["dnp"] else "no"}) (uuid {uid()})')
        o.append(f'    (property "Reference" {q(p["ref"])} (at {x:.2f} {y - 2.54:.2f} 0) '
                 f'(effects (font (size 1.27 1.27)) (justify left)))')
        o.append(f'    (property "Value" {q(p["value"])} (at {x:.2f} {y + 2.54:.2f} 0) '
                 f'(effects (font (size 1.27 1.27)) (justify left)))')
        o.append(f'    (property "Footprint" {q(fp)} (at {x:.2f} {y:.2f} 0) {FONT_H})')
        o.append(f'    (property "Datasheet" "" (at {x:.2f} {y:.2f} 0) {FONT_H})')
        o.append(f'    (property "LCSC" {q(p["lcsc"])} (at {x:.2f} {y:.2f} 0) {FONT_H})')
        if p.get("note"):
            o.append(f'    (property "Note" {q(p["note"])} (at {x:.2f} {y:.2f} 0) {FONT_H})')
        ldef, pos = libs[key]
        for num in pos:
            o.append(f'    (pin {q(num)} (uuid {uid()}))')
        o.append(f'    (instances (project "lulune_board" (path "/{root}" (reference {q(p["ref"])}) (unit 1))))')
        o.append('  )')
    for net, x, y, ang in labels:
        just = "right" if ang == 180 else "left"
        o.append(f'  (label {q(net)} (at {x:.2f} {y:.2f} {ang}) (effects (font (size 1.27 1.27)) '
                 f'(justify {just} bottom)) (uuid {uid()}))')
    for x, y in ncs:
        o.append(f'  (no_connect (at {x:.2f} {y:.2f}) (uuid {uid()}))')
    o.append('  (sheet_instances (path "/" (page "1")))')
    o.append(')')
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "lulune_board.kicad_sch")
    open(path, "w").write("\n".join(o) + "\n")
    print("saved", path, len(placed), "symbols", len(labels), "labels")


if __name__ == "__main__":
    build()
