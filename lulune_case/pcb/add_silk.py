"""シルク：Lulune のロゴはユーザーが EasyEDA（v12）で入れたものを、そのガーバーから読んで戻す。
文字は TEXTS の内容を Inter フォントで形（ポリゴン）にして置き直す（EasyEDA でも見た目が変わらない）。"""
import math, os, re
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = {pcbnew.B_SilkS: ("user_silk/Gerber_BottomSilkscreenLayer.GBO", lambda x, y: True)}
LOGO_ONLY = True        # 下面のガーバーはロゴ（Image）だけ使う。文字は TEXTS から作り直す

FONT = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"     # ♥ 用
# (面, 文字, 太さ, 大文字の高さ mm, x, y（文字の下端）, 揃え)  ※裏の x/y は「裏から見た向き」（x' = 270 - 基板の x）
TEXTS = [
    ("F", "Hello from inside.", "SemiBold", 1.9, 117.7, 122.0, "left"),
    ("F", "\u201cYour heart\u2019s still beating loud and clear\u201d", "SemiBoldItalic", 1.0, 117.8, 124.6, "left"),
    ("B", "SENSOR AREA", "Bold", 1.0, 135.0, 109.6, "center"),          # 上の帯（近接センサーの電極）
    ("B", "SENSOR AREA", "Bold", 1.0, 114.0, 141.6, "center"),          # 丸いボタンの電極の下
    ("B", "MAIN CONTROLLER BOARD", "Bold", 1.0, 139.6, 116.6, "left"),       # ロゴと同じ左端・同じくらいの幅
    ("B", "Lulune Halo \u00b7 NFC Reader", "SemiBold", 1.3, 139.6, 119.4, "left"),
    ("B", "Viluna LLC. \u00b7 Okayama", "Bold", 1.6, 139.6, 122.9, "left"),
    ("B", "Designed in Niigata, Japan \u2665", "SemiBold", 1.0, 139.6, 125.4, "left"),
]
mm = pcbnew.FromMM


def _circle(cx, cy, r, n=16):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _capsule(a, b, r, n=8):
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    pts = []
    for c, a0 in ((b, ang - math.pi / 2), (a, ang + math.pi / 2)):
        pts += [(c[0] + r * math.cos(a0 + math.pi * k / n), c[1] + r * math.sin(a0 + math.pi * k / n)) for k in range(n + 1)]
    return pts


def _add(sps, pts):
    o = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        o.Append(mm(float(x)), mm(float(y)))
    o.SetClosed(True)
    sps.AddOutline(o)


def read(path, keep):
    txt = open(os.path.join(HERE, path)).read()
    ap = {int(m.group(1)): float(m.group(3).split("X")[0]) for m in re.finditer(r'%ADD(\d+)(C),([^*]*)\*%', txt)}
    acc = pcbnew.SHAPE_POLY_SET()
    cur = pcbnew.SHAPE_POLY_SET(); dark = True
    S = 1e-5; ap_cur = None; x = y = 0.0; region = False; pts = []; section = ""

    def flush():
        nonlocal cur
        if cur.OutlineCount():
            cur.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
            if dark: acc.BooleanAdd(cur, pcbnew.SHAPE_POLY_SET.PM_FAST)
            else: acc.BooleanSubtract(cur, pcbnew.SHAPE_POLY_SET.PM_FAST)
        cur = pcbnew.SHAPE_POLY_SET()

    for cmd in txt.split("*"):
        cmd = cmd.strip().replace("\n", "")
        if cmd.startswith("G04"):
            if "Start" in cmd: section = cmd
            continue
        if cmd in ("%LPC", "%LPD"):
            flush(); dark = cmd == "%LPD"; continue
        if path.endswith("GTO") and "Text" not in section:
            continue
        if LOGO_ONLY and path.endswith("GBO") and "Image" not in section:
            continue
        if cmd.startswith("G36"): region = True; pts = []; continue
        if cmd.startswith("G37"):
            if len(pts) > 2 and keep(*pts[0]): _add(cur, pts)
            region = False; continue
        m = re.search(r'D(\d+)$', cmd)
        if m and not re.search(r'[XY]', cmd) and int(m.group(1)) >= 10:
            ap_cur = int(m.group(1)); continue
        m2 = re.match(r'(?:G0[123])?(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])$', cmd)
        if not m2: continue
        nx = int(m2.group(1)) * S if m2.group(1) else x
        ny = -int(m2.group(2)) * S if m2.group(2) else y
        d = m2.group(3)
        if region:
            if d == "2":
                if len(pts) > 2 and keep(*pts[0]): _add(cur, pts)
                pts = [(nx, ny)]
            else: pts.append((nx, ny))
        elif d == "1" and ap_cur in ap and keep(nx, ny):
            r = ap[ap_cur] / 2
            if math.hypot(nx - x, ny - y) < 1e-6: _add(cur, _circle(nx, ny, r))
            else: _add(cur, _capsule((x, y), (nx, ny), r))
        elif d == "3" and ap_cur in ap and keep(nx, ny):
            _add(cur, _circle(nx, ny, ap[ap_cur] / 2))
        x, y = nx, ny
    flush()
    acc.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
    return acc


def _text_sps(text, weight, cap, x, y, align, mirror):
    """文字 → SHAPE_POLY_SET。cap = 大文字の高さ [mm]、(x, y) = 文字の下端（揃えの基準）"""
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    import numpy as np
    em = cap / 0.727                                  # Inter の大文字の高さ ≒ 0.727 em
    runs, cur = [], ""
    for ch in text:                                   # ♥ だけ別のフォント
        if ch == "\u2665":
            if cur: runs.append((cur, FontProperties(fname=FONT.format(weight)))); cur = ""
            runs.append((ch, FontProperties(fname=SYM)))
        else: cur += ch
    if cur: runs.append((cur, FontProperties(fname=FONT.format(weight))))
    contours, pen = [], 0.0
    for s_, fp in runs:
        tp = TextPath((0, 0), s_, size=em, prop=fp)
        for c in tp.to_polygons(closed_only=True):
            if len(c) > 2: contours.append(np.array(c) + [pen, 0])
        adv = TextPath((0, 0), s_ + "|", size=em, prop=fp).get_extents().x1 - TextPath((0, 0), "|", size=em, prop=fp).get_extents().x1
        pen += adv
    width = pen
    x0 = x - {"left": 0, "center": width / 2, "right": width}[align]
    def inside(pt, poly):
        from matplotlib.path import Path
        return Path(poly).contains_point(pt)
    out = pcbnew.SHAPE_POLY_SET(); holes = pcbnew.SHAPE_POLY_SET()
    for i, c in enumerate(contours):
        depth = sum(1 for j, d in enumerate(contours) if j != i and inside(c[0], d))
        pts = [((270 - (x0 + px)) if mirror else (x0 + px), y - py) for px, py in c]
        _add(holes if depth % 2 else out, pts)
    out.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
    if holes.OutlineCount():
        holes.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST); out.BooleanSubtract(holes, pcbnew.SHAPE_POLY_SET.PM_FAST)
    return out


def add_user_silk(board):
    for g in list(board.Groups()):
        if g.GetName() == "USER_SILK":
            for it in list(g.GetItems()): board.Remove(it)
            board.Remove(g)
    grp = pcbnew.PCB_GROUP(board); grp.SetName("USER_SILK"); board.Add(grp)
    n = 0
    layers = []
    for layer, (path, keep) in SRC.items():
        layers.append((layer, read(path, keep)))
    for side, text, weight, cap, x, y, align in TEXTS:
        layers.append((pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS, _text_sps(text, weight, cap, x, y, align, side == "B")))
    for layer, acc in layers:
        acc.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
        for i in range(acc.OutlineCount()):
            s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_POLY)
            p = pcbnew.SHAPE_POLY_SET(); p.AddOutline(acc.COutline(i))
            s.SetPolyShape(p); s.SetFilled(True); s.SetWidth(0); s.SetLayer(layer)
            board.Add(s); grp.AddItem(s); n += 1
    return n
