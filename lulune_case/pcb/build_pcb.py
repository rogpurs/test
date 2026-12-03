"""design.py から KiCad の基板（.kicad_pcb）を作る。配線は Freerouting、最後にベタ GND と DRC。

python3 build_pcb.py place    # 部品配置だけ（out/lulune_board_placed.kicad_pcb）
python3 build_pcb.py route    # 自動配線 → ベタ → out/lulune_board.kicad_pcb
"""
import math
import os
import subprocess
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
FPLIB = "/usr/share/kicad/footprints/"
FREEROUTING = os.environ.get("FREEROUTING_JAR", os.path.join(HERE, "tools", "freerouting-1.9.0.jar"))

OX, OY = 100.0, 100.0        # KiCad 上の基板左上


def kx(x):
    return OX + x


def ky(y):
    return OY + D.BOARD_H - y


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(kx(x)), pcbnew.FromMM(ky(y)))


def mm(v):
    return pcbnew.FromMM(v)


# ---------------------------------------------------------------------
def tps63802_footprint():
    """TI DLA0010A（VSON-HR 10ピン）の推奨ランド（データシート EXAMPLE BOARD LAYOUT）"""
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("lulune", "TI_VSON-HR-10_DLA0010A"))
    fp.SetAttributes(pcbnew.FP_SMD)
    spec = [("1", -0.9, -1.0, 0.6), ("2", -0.9, -0.5, 0.6), ("3", -0.9, 0.0, 0.6), ("4", -0.9, 0.5, 0.6),
            ("5", -0.9, 1.0, 0.6), ("10", 0.75, -1.0, 0.9), ("9", 0.75, -0.5, 0.9), ("8", 0.55, 0.0, 1.3),
            ("7", 0.75, 0.5, 0.9), ("6", 0.75, 1.0, 0.9)]
    for num, x, y, w in spec:
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT)
        p.SetRoundRectRadiusRatio(0.2)
        p.SetSize(pcbnew.VECTOR2I(mm(w), mm(0.25)))
        p.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        p.SetPos0(pcbnew.VECTOR2I(mm(x), mm(y)))
        p.SetLayerSet(p.SMDMask())
        fp.Add(p)
    for (x0, y0, x1, y1, layer, wdt) in ((-1.0, -1.5, 1.0, 1.5, pcbnew.F_Fab, 0.1),
                                         (-1.5, -1.65, 1.5, 1.65, pcbnew.F_CrtYd, 0.05)):
        r = pcbnew.FP_SHAPE(fp)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
        r.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        r.SetStart0(r.GetStart())
        r.SetEnd0(r.GetEnd())
        r.SetLayer(layer)
        r.SetWidth(mm(wdt))
        fp.Add(r)
    dot = pcbnew.FP_SHAPE(fp)
    dot.SetShape(pcbnew.SHAPE_T_CIRCLE)
    dot.SetCenter(pcbnew.VECTOR2I(mm(-1.35), mm(-1.45)))
    dot.SetEnd(pcbnew.VECTOR2I(mm(-1.25), mm(-1.45)))
    dot.SetStart0(dot.GetStart())
    dot.SetEnd0(dot.GetEnd())
    dot.SetLayer(pcbnew.F_SilkS)
    dot.SetWidth(mm(0.1))
    fp.Add(dot)
    return fp


def load_fp(spec):
    lib, name = spec.split(":")
    if lib == "lulune":
        return tps63802_footprint()
    fp = pcbnew.FootprintLoad(FPLIB + lib + ".pretty", name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    if name.startswith("ESP32-WROOM"):
        # ライブラリの外形はアンテナの張り出し用の T 字の禁止域を含む → モジュール本体だけにする
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() == pcbnew.F_CrtYd:
                fp.Remove(g)
        r = pcbnew.FP_SHAPE(fp)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart0(pcbnew.VECTOR2I(mm(-9.25), mm(-15.99)))
        r.SetEnd0(pcbnew.VECTOR2I(mm(9.25), mm(10.0)))
        r.SetLayer(pcbnew.F_CrtYd)
        r.SetWidth(mm(0.05))
        fp.Add(r)
        # 足元の禁止域（張り出し前提で基板全幅）は外し、基板側で ESP32_ANTENNA の禁止域を置く
        for z in list(fp.Zones()):
            fp.Remove(z)
        # GND パッドの放熱ビア 0.2mm → JLC 標準の 0.3mm に
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                p.SetDrillSize(pcbnew.VECTOR2I(mm(0.3), mm(0.3)))
                p.SetSize(pcbnew.VECTOR2I(mm(0.55), mm(0.55)))
    return fp


def get_net(board, name, cache={}):
    if name not in cache:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        cache[name] = n
    return cache[name]


def add_seg(board, a, b, w, layer, net, locked=True):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(V(*a))
    t.SetEnd(V(*b))
    t.SetWidth(mm(w))
    t.SetLayer(layer)
    t.SetNet(net)
    t.SetLocked(locked)
    board.Add(t)


def add_via(board, p, net, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(*p))
    v.SetWidth(mm(d))
    v.SetDrill(mm(drill))
    v.SetNet(net)
    v.SetLocked(True)
    board.Add(v)


def outline(board):
    W, H, r = D.BOARD_W, D.BOARD_H, D.BOARD_R
    segs = [((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*a))
        s.SetEnd(V(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)
    for cx, cy, sx, sy in ((r, r, 0, r), (W - r, r, W - r, 0), (W - r, H - r, W, H - r), (r, H - r, r, H)):
        a = pcbnew.PCB_SHAPE(board)
        a.SetShape(pcbnew.SHAPE_T_ARC)
        ang0 = math.atan2(sy - cy, sx - cx)
        mid = (cx + r * math.cos(ang0 + math.pi / 4), cy + r * math.sin(ang0 + math.pi / 4))
        end = (cx + r * math.cos(ang0 + math.pi / 2), cy + r * math.sin(ang0 + math.pi / 2))
        a.SetArcGeometry(V(sx, sy), V(*mid), V(*end))
        a.SetLayer(pcbnew.Edge_Cuts)
        a.SetWidth(mm(0.1))
        board.Add(a)


def antenna(board):
    """表面のコイル（3 巻き、時計回りに内側へ）。外側の端 FEED_A は表面のまま、内側の端はビア → 裏面で外へ"""
    w, p = D.ANT_W, D.ANT_PITCH
    na, nb = get_net(board, D.ANT_NETS[0]), get_net(board, D.ANT_NETS[1])
    pts = []
    sx = D.ANT_FEED_A_X
    for k in range(D.ANT_TURNS):
        x0, x1 = D.ANT_X0 + k * p, D.ANT_X1 - k * p
        y0, y1 = D.ANT_Y0 + k * p, D.ANT_Y1 - k * p
        ex = D.ANT_FEED_A_X + 1.5 + 0.5 * k          # 下辺で戻ってくる位置
        c = 1.2                                       # 角の面取り
        if k == 0:
            pts.append((sx, y0))
        pts += [(x0 + c, y0), (x0, y0 + c), (x0, y1 - c), (x0 + c, y1), (x1 - c, y1), (x1, y1 - c),
                (x1, y0 + c), (x1 - c, y0), (ex, y0)]
        if k < D.ANT_TURNS - 1:
            pts.append((ex - p, y0 + p))               # 次の巻きへ斜めに移る
    for a, b in zip(pts, pts[1:]):
        add_seg(board, a, b, w, pcbnew.F_Cu, na)
    inner = pts[-1]
    # 外側の端 → 給電点
    add_seg(board, (D.ANT_FEED_A_X, D.ANT_Y0), (D.ANT_FEED_A_X, D.ANT_FEED_Y), w, pcbnew.F_Cu, na)
    # 内側の端 → ビア → 裏面で給電点へ（表の巻線の下をくぐる）
    add_via(board, inner, nb)
    add_seg(board, inner, (D.ANT_FEED_B_X, inner[1]), w, pcbnew.B_Cu, nb)
    add_seg(board, (D.ANT_FEED_B_X, inner[1]), (D.ANT_FEED_B_X, D.ANT_FEED_Y), w, pcbnew.B_Cu, nb)
    # 給電点（表の A もビアで裏へ）
    add_via(board, (D.ANT_FEED_A_X, D.ANT_FEED_Y), na)
    return inner


def rule_area(board, x0, x1, y0, y1, name, tracks=False, vias=False, pour=True, footprints=False):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(tracks)
    z.SetDoNotAllowVias(vias)
    z.SetDoNotAllowCopperPour(pour)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(footprints)
    o = z.Outline()
    o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(V(x, y))
    board.Add(z)


def gnd_zone(board, layer, net):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetLocalClearance(mm(0.25))
    z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.25))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((0.3, 0.3), (D.BOARD_W - 0.3, 0.3), (D.BOARD_W - 0.3, D.ANT_Y0 - 1.0),
                 (0.3, D.ANT_Y0 - 1.0)):
        o.Append(V(x, y))
    board.Add(z)


def rules(board):
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = mm(0.15)
    ds.m_ViasMinSize = mm(0.5)
    ds.m_MinThroughDrill = mm(0.3)
    ds.m_CopperEdgeClearance = mm(0.3)
    ns = ds.m_NetSettings
    dflt = ns.m_DefaultNetClass
    dflt.SetClearance(mm(0.15))
    dflt.SetTrackWidth(mm(0.2))
    dflt.SetViaDiameter(mm(0.6))
    dflt.SetViaDrill(mm(0.3))
    pw = pcbnew.NETCLASS("Power")
    pw.SetClearance(mm(0.15))
    pw.SetTrackWidth(mm(0.4))
    pw.SetViaDiameter(mm(0.6))
    pw.SetViaDrill(mm(0.3))
    ns.m_NetClasses["Power"] = pw
    return pw


def place():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    rules(board)
    outline(board)
    for p in D.P:
        fp = load_fp(p["fp"])
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        if p["lcsc"]:
            fld = pcbnew.PCB_FIELD(fp, fp.GetFieldCount(), "LCSC") if hasattr(pcbnew, "PCB_FIELD") else None
            if fld is None:
                fp.SetProperty("LCSC", p["lcsc"])
            else:
                fld.SetText(p["lcsc"])
                fp.AddField(fld)
        if p["dnp"]:
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM)
        board.Add(fp)
        fp.SetPosition(V(*p["pos"]))
        fp.SetOrientationDegrees(p["rot"])
        fp.Flip(fp.GetPosition(), True)             # 裏面へ（左右反転）
        for pad in list(fp.Pads()):                 # 端子台の位置決めピン穴（KF128 には無い）
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH and p["ref"] == "J1":
                fp.Remove(pad)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num in p["pins"] and p["pins"][num]:
                pad.SetNet(get_net(board, p["pins"][num]))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
    antenna(board)
    x0, x1, y0, y1 = D.ESP_KEEPOUT
    rule_area(board, x0, x1, y0, y1, "ESP32_ANTENNA", tracks=True, vias=True, pour=True)
    rule_area(board, 0.2, D.BOARD_W - 0.2, D.ANT_Y0 - 0.8, D.BOARD_H - 0.2, "NFC_ANTENNA", pour=True)
    gnd = get_net(board, "GND")
    gnd_zone(board, pcbnew.F_Cu, gnd)
    gnd_zone(board, pcbnew.B_Cu, gnd)
    # アンテナ整合の縦の列（EMC / MATCH / RXA）は先に配線しておく（同じ x に並んだパッドを縦線でつなぐ）
    for net in ("EMC1", "MATCH1", "EMC2", "MATCH2", "RXA1", "RXA2"):
        pads = [p for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
        pads.sort(key=lambda p: p.GetPosition().y)
        for p, q in zip(pads, pads[1:]):
            if abs(p.GetPosition().x - q.GetPosition().x) < mm(0.02):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(p.GetPosition())
                t.SetEnd(q.GetPosition())
                t.SetWidth(mm(0.3))
                t.SetLayer(pcbnew.B_Cu)
                t.SetNet(p.GetNet())
                t.SetLocked(True)
                board.Add(t)
    # RX の 2 本（RXN は右の整合回路、RXP は左から来て U3 の前で交差する）を先に配線
    def P(x, y):
        return V(x, y)

    def seg(net, layer, pts, w=0.2):
        n = get_net(board, net)
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(*a))
            t.SetEnd(P(*c))
            t.SetWidth(mm(w))
            t.SetLayer(layer)
            t.SetNet(n)
            t.SetLocked(True)
            board.Add(t)

    def via(net, p):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(P(*p))
        v.SetWidth(mm(0.6))
        v.SetDrill(mm(0.3))
        v.SetNet(get_net(board, net))
        v.SetLocked(True)
        board.Add(v)

    rxp = {p.GetNetname(): p for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() in ("RXN", "RXP")}
    pin = {}
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() in ("RXN", "RXP"):
                x = pcbnew.ToMM(p.GetPosition().x) - 100
                y = D.BOARD_H - (pcbnew.ToMM(p.GetPosition().y) - 100)
                pin[(f.GetReference(), p.GetNetname())] = (round(x, 3), round(y, 3))
    n15 = pin[("U3", "RXN")]
    n16 = pin[("U3", "RXP")]
    cn = pin[("C34", "RXN")]
    cp = pin[("C35", "RXP")]
    # RXN：ピン 15 → すぐ上でビア → 表（F.Cu）で右上へ → ビア → C34
    v1 = (n15[0] - 0.15, n15[1] + 1.36)
    v2 = (cn[0] - 0.12, cn[1] + 0.8)
    seg("RXN", pcbnew.B_Cu, [n15, (n15[0], n15[1] + 0.9), v1])
    via("RXN", v1)
    seg("RXN", pcbnew.F_Cu, [v1, (v1[0], v1[1] + 2.1), (v2[0], v1[1] + 2.1 + (v2[0] - v1[0])), v2])
    via("RXN", v2)
    seg("RXN", pcbnew.B_Cu, [v2, (cn[0], cn[1] + 0.3), cn])
    # RXP：ピン 16 → 上へ → 左へ（上のコンデンサ列の上を通る）→ C35 まで上へ
    ya = 17.5
    seg("RXP", pcbnew.B_Cu, [n16, (n16[0], ya - 0.3), (n16[0] - 0.3, ya), (cp[0] + 0.3, ya),
                             (cp[0], ya + 0.3), (cp[0], cp[1])])
    # Q1 の GND は ESP の 1 番ピン（GND）へ直結（ベタだけだと孤立しやすい）
    seg("GND", pcbnew.B_Cu, [(13.95, 7.1), (14.34, 7.49), (15.75, 7.49)], 0.3)
    # 端子の極性表示（裏のシルク）
    for txt, x, y in (("+", 5.0, 7.9 - 0.2), ("-", 2.46, 7.7), ("SPK+", 8.95, 5.9), ("-", 11.0, 5.9)):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(txt)
        t.SetPosition(V(x, y))
        t.SetLayer(pcbnew.B_SilkS)
        t.SetMirrored(True)
        t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        t.SetTextThickness(mm(0.15))
        board.Add(t)
    # 裏返した QFN の放熱パッドから表の GND ベタへビア（U3: 3×3、U4: 1）
    for ref, num, n, pitch in (("U3", "41", 3, 1.2), ("U4", "17", 1, 0)):
        fp = board.FindFootprintByReference(ref)
        for pad in fp.Pads():
            if pad.GetNumber() == num and pad.GetSize().x > pcbnew.FromMM(1.0):
                c = pad.GetPosition()
                for i in range(n):
                    for j in range(n):
                        v = pcbnew.PCB_VIA(board)
                        v.SetPosition(pcbnew.VECTOR2I(c.x + mm((i - (n - 1) / 2) * pitch),
                                                      c.y + mm((j - (n - 1) / 2) * pitch)))
                        v.SetWidth(mm(0.6))
                        v.SetDrill(mm(0.3))
                        v.SetNet(gnd)
                        v.SetLocked(True)
                        board.Add(v)
                break
    # 太いネット
    pw = board.GetDesignSettings().m_NetSettings.m_NetClasses["Power"]
    for n in D.POWER_NETS:
        get_net(board, n).SetNetClass(pw)
    return board


def set_netclass_text(path):
    """netclass の割り当ては .kicad_pro に書く（KiCad 7 の方式）"""
    import json
    pro = path.replace(".kicad_pcb", ".kicad_pro")
    data = json.load(open(pro)) if os.path.exists(pro) else {}
    ns = data.setdefault("net_settings", {})
    ns["classes"] = [
        {"name": "Default", "clearance": 0.15, "track_width": 0.2, "via_diameter": 0.6, "via_drill": 0.3,
         "diff_pair_gap": 0.25, "diff_pair_width": 0.2, "diff_pair_via_gap": 0.25, "microvia_diameter": 0.3,
         "microvia_drill": 0.1, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
         "schematic_color": "rgba(0, 0, 0, 0.000)"},
        {"name": "Power", "clearance": 0.15, "track_width": 0.4, "via_diameter": 0.6, "via_drill": 0.3,
         "diff_pair_gap": 0.25, "diff_pair_width": 0.2, "diff_pair_via_gap": 0.25, "microvia_diameter": 0.3,
         "microvia_drill": 0.1, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
         "schematic_color": "rgba(0, 0, 0, 0.000)"},
    ]
    ns["netclass_patterns"] = [{"netclass": "Power", "pattern": n} for n in sorted(D.POWER_NETS)]
    ns.setdefault("meta", {"version": 3})
    data.setdefault("meta", {"filename": os.path.basename(pro), "version": 1})
    json.dump(data, open(pro, "w"), indent=2)


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "place"
    b = place()
    path = os.path.join(OUT, "lulune_board_placed.kicad_pcb")
    b.Save(path)
    print("saved", path)
