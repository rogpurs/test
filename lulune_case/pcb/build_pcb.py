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
    if lib == "lulune":                            # 自作フットプリント（lulune.pretty）
        fp = pcbnew.FootprintLoad(os.path.join(HERE, "lulune.pretty"), name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        return fp
    fp = pcbnew.FootprintLoad(FPLIB + lib + ".pretty", name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    if name.startswith("ESP32-"):
        y0, y1 = (-12.5, 13.45) if "S3" in name else (-15.99, 10.0)
        # ライブラリの外形はアンテナの張り出し用の T 字の禁止域を含む → モジュール本体だけにする
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() == pcbnew.F_CrtYd:
                fp.Remove(g)
        r = pcbnew.FP_SHAPE(fp)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart0(pcbnew.VECTOR2I(mm(-9.25), mm(y0)))
        r.SetEnd0(pcbnew.VECTOR2I(mm(9.25), mm(y1)))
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


def keepout_front(board, pts, name):
    """表（F.Cu）だけの配線禁止（線）。電極のベタ自体は残す"""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    z.SetLayer(pcbnew.F_Cu)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(False)                 # 電極自身のビアがあるので線だけ禁止
    z.SetDoNotAllowCopperPour(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(V(x, y))
    board.Add(z)


def electrode_keepouts(board):
    import math
    x0, x1, y0, y1 = D.PROX_RECT
    keepout_front(board, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "NO_ROUTE_PROX")
    cx, cy = D.BTN_CENTER
    r = D.BTN_R + 0.5
    keepout_front(board, [(cx + r * math.cos(2 * math.pi * i / 32), cy + r * math.sin(2 * math.pi * i / 32))
                          for i in range(32)], "NO_ROUTE_BTN")


def usb_preroute(board, dp, dn):
    """横型 USB-C：同じ列に B7(D-) A6(D+) A7(D-) B6(D+) と交互に並ぶ。ビアなしで部品面だけでまとめる
    D+ ＝ A6 と B6 をパッドの内側（コネクタの下）で回してつなぐ、D- ＝ A7 と B7 をパッドの外側でつなぐ"""
    B = pcbnew.B_Cu
    x = 7.695                                     # パッドの列の中心（design.USBC_POS から）
    for a, b in (((x, 18.75), (6.55, 18.75)), ((6.55, 18.75), (6.55, 19.75)), ((6.55, 19.75), (x, 19.75)),
                 ((x, 19.75), (9.8, 19.75))):
        add_seg(board, a, b, 0.2, B, dp)
    for a, b in (((x, 19.25), (9.0, 19.25)), ((9.0, 19.25), (9.0, 18.25)), ((x, 18.25), (9.8, 18.25))):
        add_seg(board, a, b, 0.2, B, dn)
    # 重なったパッド（A4/B9、A9/B4 = VBUS、A1/B12、A12/B1 = GND）は EasyEDA では別物扱い → 短い線で両方に触れておく
    n = board.FindNet
    for y, net, w in ((16.55, "VBUS_B", 0.4), (21.45, "VBUS", 0.4), (15.75, "GND", 0.3), (22.25, "GND", 0.3)):
        add_seg(board, (x, y), (8.8, y), w, B, n(net))
    # J4 まわりの GND はベタ任せにせず線で：R2/R17 の GND → シェルの足、J4 の GND → シェル、電池の GND → シェル
    g = n("GND")
    for p, q, w in (((11.0, 14.99), (7.5, 14.99), 0.3), ((8.8, 15.75), (8.8, 14.99), 0.3),
                    ((8.8, 23.01), (7.5, 23.01), 0.3), ((8.8, 22.25), (8.8, 23.01), 0.3),
                    ((9.0, 8.35), (9.0, 12.3), 0.4), ((9.0, 12.3), (7.8, 13.5), 0.4), ((7.8, 13.5), (6.78, 14.68), 0.4)):
        add_seg(board, p, q, w, B, g)
    # CC1 / CC2：VBUS の短い線をよけて J4 へ
    for net, pts in (("CC1", [(11.0, 16.01), (10.0, 17.0), (9.25, 17.75), (x, 17.75)]),
                     ("CC2", [(11.0, 21.99), (10.0, 21.0), (9.25, 20.75), (x, 20.75)])):
        for p, q in zip(pts, pts[1:]):
            add_seg(board, p, q, 0.2, B, n(net))
    # 位置決めピンの穴のまわりは両面とも線・ビア禁止（EasyEDA の穴の間隔 0.2mm を守らせる）
    for px, py in ((6.25, 16.11), (6.25, 21.89)):
        rule_area(board, px - 0.75, px + 0.75, py - 0.75, py + 0.75, "NO_ROUTE_USB_PEG", tracks=True, vias=True, pour=False)


def preroute(board):
    """自動配線が通せない細かい所だけ先に配線して固定（USB-C の D+/D- の交差）"""
    B, F = pcbnew.B_Cu, pcbnew.F_Cu
    n = board.FindNet
    usb_preroute(board, n("USB_DP"), n("USB_DN"))


def copper_zone(board, layer, net, pts):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetLocalClearance(mm(0.4))
    z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetAssignedPriority(1)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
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
    for x, y in ((0.3, 0.3), (D.BOARD_W - 0.3, 0.3), (D.BOARD_W - 0.3, D.BOARD_H - 0.3),
                 (0.3, D.BOARD_H - 0.3)):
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
        if p["fp"].startswith("MountingHole"):      # ネジ穴（回路図にも載せて EasyEDA の照合を合わせる）
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        else:
            fp.Flip(fp.GetPosition(), True)         # 裏面へ（左右反転）
        for pad in list(fp.Pads()):                 # 端子台の位置決めピン穴（KF128 には無い）
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH and p["ref"] == "J1" and False:
                fp.Remove(pad)
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num in p["pins"] and p["pins"][num]:
                pad.SetNet(get_net(board, p["pins"][num]))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
    x0, x1, y0, y1 = D.ESP_KEEPOUT
    rule_area(board, x0, x1, y0, y1, "ESP32_ANTENNA", tracks=True, vias=True, pour=True)
    electrode_keepouts(board)
    preroute(board)
    gnd = get_net(board, "GND")
    electrode_shapes(board)
    gnd_zone(board, pcbnew.B_Cu, gnd)
    electrode_side_gnd(board, gnd)
    kz = ELEC_KEEP[0]
    for i in range(kz.OutlineCount()):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True); z.SetZoneName(f"NO_ROUTE_GND_FINGER_{i}")
        z.SetLayer(pcbnew.F_Cu)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(False); z.SetDoNotAllowCopperPour(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        o = z.Outline(); o.NewOutline()
        ol = kz.COutline(i)
        for k in range(ol.PointCount()):
            o.Append(ol.CPoint(k))
        board.Add(z)
    # 表面＝静電センサーの電極（GND ベタは電極から 2mm 離す）。裏に GND の部品がある所は U 字に切り欠く
    def pad_design(ref, num):
        p = next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num).GetPosition()
        return (pcbnew.ToMM(p.x) - OX, OY + D.BOARD_H - pcbnew.ToMM(p.y))
    # 電極のビアは、つながるタッチ IC のピン（U8/U9 の 3 番）のいちばん近くに
    for name, sh, via0 in (("PROX_E", ELEC["PROX_E"], (6.5, 36.5)), ("BTN_E", ELEC["BTN_E"], pad_design("U9", "3"))):
        zone_from_sps(board, pcbnew.F_Cu, get_net(board, name), sh)
        add_via(board, via_inside(sh, via0, board), get_net(board, name))
    # コネクタの表示（裏のシルク）
    for txt, x, y in D.SILK_TEXT:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(txt)
        t.SetPosition(V(x, y))
        t.SetLayer(pcbnew.B_SilkS)
        t.SetMirrored(True)
        t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        t.SetTextThickness(mm(0.15))
        board.Add(t)
    # 裏返した QFN の放熱パッドから表の GND ベタへビア（U3: 3×3、U4: 1）
    for ref, num, n, pitch in (("U4", "9", 2, 1.0),):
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
    gnd_fanout(board)
    flip_whole(board)
    return board


ELEC_GAP = 2.0                   # 電極面の GND ベタと電極のすき間（感度を落とさないため）


NOTCH_W = 2.0                    # 切り欠きに入る GND の幅（ビア 0.6 ＋ すき間）
NOTCH_GAP = 1.0                  # 切り欠きの GND と電極のすき間
ELEC_KEEP = []                   # 切り欠きの GND の指の上の配線禁止（電極面）
ELEC = {}                        # 電極の形（KiCad 座標の SHAPE_POLY_SET）と GND ベタの穴


def sps(pts):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for x, y in pts:
        s.Append(V(x, y))
    return s


def rect_along(p, q, w):
    """p→q を中心線にした幅 w の長方形（設計座標）"""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    return sps([(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny), (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)])


def electrode_shapes(board):
    """電極の裏（部品面）に GND のパッドがあれば、そこへ電極の外から GND が入れるように U 字の切り欠きを作る。
    ELEC["PROX_E"], ELEC["BTN_E"]：電極の形、ELEC["HOLE"]：電極面 GND ベタの穴、ELEC["PLANE_SAFE"]：ビアを置いてよい所"""
    x0, x1, y0, y1 = D.PROX_RECT
    cx, cy = D.BTN_CENTER
    prox = sps([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    btn = sps([(cx + D.BTN_R * math.cos(t * math.pi / 24), cy + D.BTN_R * math.sin(t * math.pi / 24)) for t in range(48)])
    gnd_pads = []
    for f in board.GetFootprints():
        if f.GetReference() in ("U1", "U4"):
            continue
        for p in f.Pads():
            if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(pcbnew.B_Cu):
                c = p.GetPosition()
                gnd_pads.append((pcbnew.ToMM(c.x) - OX, OY + D.BOARD_H - pcbnew.ToMM(c.y)))
    g = ELEC_GAP + 0.3
    notch_p, notch_b = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    # 近づき検知の帯：下から切り欠く。上の 3mm は残して電極を 1 枚につなげておく（その上のパッドは短い線でビアへ）
    tip_max = y1 - 3.0 - NOTCH_GAP
    in_b = []
    for dx, dy in gnd_pads:
        # 電極の真裏（すき間の帯より内側）のパッドだけ。すき間の帯のパッドはビアを外へ出せる
        if x0 - g <= dx <= x1 + g and y0 + 0.5 <= dy <= y1 + g:
            notch_p.BooleanAdd(rect_along((dx, min(dy + NOTCH_W / 2, tip_max)), (dx, y0 - ELEC_GAP - 0.6), NOTCH_W),
                               pcbnew.SHAPE_POLY_SET.PM_FAST)
        elif math.hypot(dx - cx, dy - cy) < D.BTN_R - 0.5:
            in_b.append((dx, dy))
    # タッチボタン：パッドの集まりの方向から 1 本だけ切り欠く（C の字。電極は 1 枚のまま）
    if in_b:
        mx = sum(p[0] for p in in_b) / len(in_b); my = sum(p[1] for p in in_b) / len(in_b)
        ux, uy = mx - cx, my - cy
        L = math.hypot(ux, uy)
        ux, uy = (ux / L, uy / L) if L > 0.5 else (1.0, 0.0)
        vx, vy = -uy, ux
        # 幅は 1 本分だけ（ほかの GND パッドは部品面の短い線でこの切り欠きのビアへ）
        s0, s1 = -NOTCH_W / 2 - 0.9, NOTCH_W / 2 + 0.9
        a0 = max(L - 3.0, -D.BTN_R + 3.0)
        a1 = D.BTN_R + ELEC_GAP + 0.6
        pts = [(cx + ux * a + vx * t, cy + uy * a + vy * t) for a, t in ((a0, s0), (a1, s0), (a1, s1), (a0, s1))]
        notch_b.BooleanAdd(sps(pts), pcbnew.SHAPE_POLY_SET.PM_FAST)
    # 切り欠きに入る GND（指）を電極面の線で切らないよう、指と、その根元から 2mm 外まで線を禁止
    keep = pcbnew.SHAPE_POLY_SET()
    for dx, dy in gnd_pads:
        if x0 - g <= dx <= x1 + g and y0 + 0.5 <= dy <= y1 + g:
            keep.BooleanAdd(rect_along((dx, min(dy + NOTCH_W / 2, tip_max)), (dx, y0 - ELEC_GAP - 1.0), NOTCH_W + 0.4),
                            pcbnew.SHAPE_POLY_SET.PM_FAST)
    if in_b:
        pts = [(cx + ux * a + vx * t, cy + uy * a + vy * t) for a, t in ((a0, s0 - 0.2), (a1 + 0.4, s0 - 0.2), (a1 + 0.4, s1 + 0.2), (a0, s1 + 0.2))]
        keep.BooleanAdd(sps(pts), pcbnew.SHAPE_POLY_SET.PM_FAST)
    ELEC_KEEP.clear(); ELEC_KEEP.append(keep)
    out = {}
    for name, base, notch in (("PROX_E", prox, notch_p), ("BTN_E", btn, notch_b)):
        e = pcbnew.SHAPE_POLY_SET(base)
        if notch.OutlineCount():
            cut = pcbnew.SHAPE_POLY_SET(notch); cut.Inflate(mm(NOTCH_GAP), 16)
            e.BooleanSubtract(cut, pcbnew.SHAPE_POLY_SET.PM_STRICTLY_SIMPLE)
        out[name] = e
        hole = pcbnew.SHAPE_POLY_SET(base); hole.Inflate(mm(ELEC_GAP), 16)
        if notch.OutlineCount():
            hole.BooleanSubtract(notch, pcbnew.SHAPE_POLY_SET.PM_STRICTLY_SIMPLE)
        out.setdefault("HOLE", pcbnew.SHAPE_POLY_SET()).BooleanAdd(hole, pcbnew.SHAPE_POLY_SET.PM_STRICTLY_SIMPLE)
        print(name, "切り欠き", notch.OutlineCount(), "電極の面積 %.0f → %.0f mm²" % (base.Area() / 1e12, e.Area() / 1e12))
    plane = sps([(0.3, 0.3), (D.BOARD_W - 0.3, 0.3), (D.BOARD_W - 0.3, D.BOARD_H - 0.3), (0.3, D.BOARD_H - 0.3)])
    plane.BooleanSubtract(out["HOLE"], pcbnew.SHAPE_POLY_SET.PM_STRICTLY_SIMPLE)
    fr = pcbnew.SHAPE_POLY_SET(plane); fr.Fracture(pcbnew.SHAPE_POLY_SET.PM_STRICTLY_SIMPLE)
    out["PLANE_ZONE"] = fr          # 穴つきの外形のままだと KiCad 7 の反転で落ちるので、穴をつないだ 1 本の外形に
    out["PLANE"] = plane
    safe = pcbnew.SHAPE_POLY_SET(plane); safe.Deflate(mm(0.55), 16)
    out["PLANE_SAFE"] = safe
    ELEC.clear(); ELEC.update(out)


def zone_from_sps(board, layer, net, sh, gnd_style=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetMinThickness(mm(0.2))
    if gnd_style:
        z.SetLocalClearance(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.25))
        z.SetThermalReliefSpokeWidth(mm(0.3))
    else:
        z.SetLocalClearance(mm(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetAssignedPriority(1)
    o = z.Outline()
    for i in range(sh.OutlineCount()):
        o.NewOutline()
        ol = sh.COutline(i)
        for k in range(ol.PointCount()):
            o.Append(ol.CPoint(k))
        for h in range(sh.HoleCount(i)):
            o.NewHole()
            hl = sh.CHole(i, h)
            for k in range(hl.PointCount()):
                o.Append(hl.CPoint(k))
    board.Add(z)


def via_inside(sh, p0, board=None):
    """電極の中で p0 にいちばん近い、ビアを置ける点（設計座標）。パッドの上には置かない（線でつなぐ）"""
    safe = pcbnew.SHAPE_POLY_SET(sh); safe.Deflate(mm(0.8), 16)
    pads = [p for f in board.GetFootprints() for p in f.Pads()] if board else []
    best = None
    for i in range(-40, 41):
        for j in range(-40, 41):
            x, y = p0[0] + i * 0.25, p0[1] + j * 0.25
            if safe.Contains(V(x, y)) and not any(p.GetEffectivePolygon().Collide(V(x, y), mm(0.3 + 0.25)) for p in pads):
                d = math.hypot(i, j)
                if best is None or d < best[0]:
                    best = (d, (x, y))
    return best[1]


def electrode_side_gnd(board, gnd):
    """電極面にも GND ベタ（電極のまわり 2mm は抜く。U 字の切り欠きには入り込む）。部品面のベタが線で分断されても
    GND のピンごとのビアでこちらにつながる"""
    zone_from_sps(board, pcbnew.F_Cu, gnd, ELEC["PLANE_ZONE"], gnd_style=True)


def _seg_d(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


# ビアの向きを限る GND パッド（R17 の GND ビアが Q1 との間の USB D+/D- の通り道をふさがないよう上へ）
FANOUT_DIRS = {("R17", "2"): range(20, 29)}


def gnd_fanout(board):
    """部品面の GND のパッドごとに、すぐ横へ GND ビア（＋短い線）。ベタの分断に強くする"""
    gnd = board.FindNet("GND")
    VD, CL = 0.6, 0.2
    pads = [p for f in board.GetFootprints() for p in f.Pads()]
    tracks = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA"]
    vias = [(pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y), pcbnew.ToMM(v.GetWidth()), v.GetNetname())
            for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
    rule = [z for z in board.Zones() if z.GetIsRuleArea()]
    # 電極（電極面）の近くはビア禁止：GND が電極に近づくと感度が落ちる
    x0, x1, y0, y1 = D.PROX_RECT
    cx, cy = D.BTN_CENTER
    def near_electrode(x, y):
        # 電極面の GND ベタ（切り欠きの中も含む）にしっかり乗る所だけ
        return not ELEC["PLANE_SAFE"].Contains(pcbnew.VECTOR2I(mm(x), mm(y)))
    added = 0
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() != "GND" or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not p.IsOnLayer(pcbnew.B_Cu):
                continue
            if f.GetReference() in ("U1", "U4"):          # 放熱パッドのビアがある
                continue
            if f.GetReference() == "U6" and p.GetNumber() == "5":   # マイクの輪（音の穴のそばに線を出さない）
                continue
            c = p.GetPosition(); px, py = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
            half = max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) / 2
            done = False
            for dist in (half + 0.45, half + 0.65, half + 0.9, half + 1.2, half + 1.6, half + 2.2, half + 3.0, half + 4.0):
                for k in FANOUT_DIRS.get((f.GetReference(), p.GetNumber()), range(32)):
                    a = k * math.pi / 16
                    x, y = px + dist * math.cos(a), py + dist * math.sin(a)
                    if not (OX + 0.8 < x < OX + D.BOARD_W - 0.8 and OY + 0.8 < y < OY + D.BOARD_H - 0.8): continue
                    if near_electrode(x, y): continue
                    P = pcbnew.VECTOR2I(mm(x), mm(y))
                    if any(z.Outline().Contains(P) and z.GetDoNotAllowVias() for z in rule): continue
                    bad = False
                    for q in pads:
                        if q is p: continue
                        same = q.GetNetname() == "GND" and q.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
                        need = VD / 2 + (0.05 if same else CL)
                        if q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                            need = VD / 2 + 0.35 + pcbnew.ToMM(max(q.GetDrillSize().x, q.GetDrillSize().y)) / 2
                            if math.hypot(pcbnew.ToMM(q.GetPosition().x) - x, pcbnew.ToMM(q.GetPosition().y) - y) < need:
                                bad = True; break
                            continue
                        if q.GetEffectivePolygon().Collide(P, mm(need)):
                            bad = True; break
                    if bad: continue
                    # 自分のパッドとのすき間（ビアをパッドに重ねない）
                    if p.GetEffectivePolygon().Collide(P, mm(VD / 2 + 0.05)): continue
                    seg = ((px, py), (x, y))
                    for t in tracks:
                        a0 = (pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetStart().y))
                        a1 = (pcbnew.ToMM(t.GetEnd().x), pcbnew.ToMM(t.GetEnd().y))
                        w = pcbnew.ToMM(t.GetWidth())
                        if t.GetNetname() != "GND" and (_seg_d((x, y), a0, a1) < VD / 2 + w / 2 + CL or
                                                         min(_seg_d(a0, *seg), _seg_d(a1, *seg)) < 0.15 + w / 2 + CL):
                            bad = True; break
                    if bad: continue
                    if any(math.hypot(vx - x, vy - y) < (VD + vw) / 2 + CL for vx, vy, vw, _ in vias): continue
                    # 線（パッド中心 → ビア）が他のパッドに触れないか
                    L_ = math.hypot(x - px, y - py)
                    samp = [pcbnew.VECTOR2I(mm(px + (x - px) * k / max(1, int(L_ / 0.1))), mm(py + (y - py) * k / max(1, int(L_ / 0.1))))
                            for k in range(max(1, int(L_ / 0.1)) + 1)]
                    own = p.GetEffectivePolygon()
                    samp_all = samp
                    samp = [sp for sp in samp if not own.Collide(sp, 0)]   # 自分のパッドの中は見ない（部品の寸法どおり）
                    hit = False
                    for q in pads:
                        if q is p or (q.GetNetname() == "GND" and q.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH):
                            continue
                        if q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                            qc = q.GetPosition(); rr = mm(pcbnew.ToMM(max(q.GetDrillSize().x, q.GetDrillSize().y)) / 2 + 0.15 + 0.25)
                            # 穴とのすき間は線の全体で見る（EasyEDA はパッドの中の線も測る）
                            if any((sp - qc).EuclideanNorm() < rr for sp in samp_all):
                                hit = True; break
                            continue
                        if not q.IsOnLayer(pcbnew.B_Cu):
                            continue
                        poly = q.GetEffectivePolygon()
                        if any(poly.Collide(sp, mm(0.15 + CL + 0.02)) for sp in samp):
                            hit = True; break
                    if hit or any(z.GetDoNotAllowTracks() and z.IsOnLayer(pcbnew.B_Cu) and z.Outline().Contains(sp)
                                  for z in rule for sp in samp):
                        continue
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(c); t.SetEnd(P); t.SetWidth(mm(0.3)); t.SetLayer(pcbnew.B_Cu); t.SetNet(gnd); t.SetLocked(True)
                    board.Add(t)
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(P); v.SetWidth(mm(VD)); v.SetDrill(mm(0.3)); v.SetNet(gnd); v.SetLocked(True)
                    board.Add(v)
                    vias.append((x, y, VD, "GND")); added += 1; done = True
                    break
                if done: break
            if not done:
                print("GND ビアを置けない:", f.GetReference(), p.GetNumber())
    print("GND ビア", added)
    # マイクの輪（5 番）を 1 番（GND）へ短い線で（輪にはビアを出さない）
    f = board.FindFootprintByReference("U6")
    p1 = next(p for p in f.Pads() if p.GetNumber() == "1")
    ring = min((p for p in f.Pads() if p.GetNumber() == "5"),
               key=lambda p: (p.GetPosition() - p1.GetPosition()).EuclideanNorm())
    t = pcbnew.PCB_TRACK(board)
    hole = next(p for p in f.Pads() if p.GetNumber() == "").GetPosition()
    rp = ring.GetPosition()
    end = pcbnew.VECTOR2I(int(hole.x + (rp.x - hole.x) * 0.65 / 0.54), int(hole.y + (rp.y - hole.y) * 0.65 / 0.54))
    t.SetStart(p1.GetPosition()); t.SetEnd(end); t.SetWidth(mm(0.25)); t.SetLayer(pcbnew.B_Cu)
    t.SetNet(gnd); t.SetLocked(True)
    board.Add(t)


def flip_whole(board):
    """ここまでは「表から見た図・部品は裏」で作ってある → 基板ごと左右に裏返して、部品面を KiCad の F.Cu（Top）にする。
    物の形は同じ（JLC の Economic PCBA は Top 面実装のみ）。KiCad の画面は電池側から見た図になる"""
    c = V(D.BOARD_W / 2, D.BOARD_H / 2)
    items = list(board.GetFootprints()) + list(board.GetTracks()) + list(board.Zones()) + list(board.GetDrawings())
    for it in items:
        it.Flip(c, True)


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
    b = pcbnew.LoadBoard(path)              # 作ったばかりのボードを直接塗るとクラッシュするので読み直してから
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    print("saved", path)
