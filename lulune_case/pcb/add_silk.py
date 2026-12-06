"""シルク：Lulune のロゴはユーザーが EasyEDA（v12）で入れたものを、そのガーバーから読んで戻す。
文字は TEXTS の内容を Inter フォントで形（ポリゴン）にして置き直す（EasyEDA でも見た目が変わらない）。"""
import math, os, re
import pcbnew
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = {pcbnew.B_SilkS: ("user_silk/Gerber_BottomSilkscreenLayer.GBO", lambda x, y: True)}
LOGO_ONLY = True        # 下面のガーバーはロゴ（Image）だけ使う。文字は TEXTS から作り直す

FONT = os.path.join(HERE, "fonts", "Jost_{}.ttf")   # Jost（Futura 系のすっきりした書体、OFL）。細すぎない太さだけ使う
SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"     # ♥ 用
# (面, 文字, 書体, 大文字の高さ mm, 字間 em, x, y（文字の下端）, 揃え)
# 裏の x/y は「裏から見た向き」（x' = 270 - 基板の x）。JLC のシルクは 文字の高さ 1mm・線 0.15mm 以上 → Medium で 1.0mm が最小
TEXTS = [
    # 表：下の辺の近く、J2 と U4・マイクの間の空き（部品の外形から 1mm 以上・パッドとビアの穴にかからない所）
    ("F", "Hello from inside.", "500Medium", 1.3, 0.0, 123.0, 139.6, "left"),
    ("F", "\u201cYour heart\u2019s still beating", "500Medium_Italic", 1.0, 0.01, 123.0, 141.5, "left"),
    ("F", "loud and clear.\u201d", "500Medium_Italic", 1.0, 0.01, 123.0, 143.1, "left"),
    ("F", "\u2014 Hi-STANDARD", "500Medium", 1.0, 0.02, 134.42, 143.1, "left"),          # 引用元（歌詞）
    ("B", "SENSOR AREA", "600SemiBold", 1.0, 0.22, 135.0, 109.4, "center"),        # 上の帯（近接センサーの電極）
    ("B", "SENSOR AREA", "600SemiBold", 1.0, 0.22, 114.0, 141.4, "center"),        # 丸いボタンの電極の下
    ("B", "MAIN CONTROLLER BOARD", "600SemiBold", 1.0, 0.12, 133.6, 119.6, "left"),  # x・y は裏のビアの穴が文字にかからない所
    ("B", "Lulune Halo  \u2014  NFC Reader", "500Medium", 1.2, 0.0, 133.6, 122.0, "left"),
    ("B", "VILUNA LLC.  OKAYAMA", "600SemiBold", 1.0, 0.12, 133.6, 125.1, "left"),
    ("B", "Designed in Niigata, Japan \u2665", "500Medium", 1.0, 0.0, 133.6, 127.2, "left"),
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


def _area(c):
    import numpy as np
    return 0.5 * float(np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1]))


def _text_sps(text, weight, cap, track, x, y, align, mirror):
    """文字 → SHAPE_POLY_SET。cap = 大文字の高さ [mm]、(x, y) = 文字の下端（揃えの基準）"""
    import numpy as np
    em = cap / TextPath((0, 0), "H", size=1, prop=FontProperties(fname=FONT.format(weight))).get_extents().y1
    runs, cur = [], ""
    for ch in text:                                   # ♥ だけ別のフォント
        if ch == "\u2665":
            if cur: runs.append((cur, FontProperties(fname=FONT.format(weight)))); cur = ""
            runs.append((ch, FontProperties(fname=SYM)))
        else: cur += ch
    if cur: runs.append((cur, FontProperties(fname=FONT.format(weight))))
    contours, pen = [], 0.0
    if track:                                         # 字間を空ける：1 文字ずつ置く
        runs = [(ch, fp) for s_, fp in runs for ch in s_]
    for s_, fp in runs:
        if not s_.strip():                            # 空白だけ（TextPath は空の形を作れない）→ 送りだけ
            w2 = lambda t: TextPath((0, 0), t, size=em, prop=fp).get_extents().x1
            pen += w2("|" + s_ + "|") - w2("||") + track * em
            continue
        tp = TextPath((0, 0), s_, size=em, prop=fp)
        cs = [np.array(c) + [pen, 0] for c in tp.to_polygons(closed_only=True) if len(c) > 2]
        if cs:                                        # 外側の回る向きはフォントごとに違う → 文字ごとに決める
            sg = np.sign(_area(max(cs, key=lambda c: abs(_area(c)))))
            contours += [(c, sg) for c in cs]
        adv = TextPath((0, 0), s_ + "|", size=em, prop=fp).get_extents().x1 - TextPath((0, 0), "|", size=em, prop=fp).get_extents().x1
        pen += adv + track * em
    width = pen - (track * em if track else 0)
    x0 = x - {"left": 0, "center": width / 2, "right": width}[align]
    # 穴（o の中など）は輪郭の回る向きで見分ける（TrueType：外側と穴で逆回り。重なった外側の輪郭もある）
    out = pcbnew.SHAPE_POLY_SET(); holes = pcbnew.SHAPE_POLY_SET()
    for c, sg in contours:
        pts = [((270 - (x0 + px)) if mirror else (x0 + px), y - py) for px, py in c]
        is_hole = np.sign(_area(c)) != sg
        _add(holes if is_hole else out, pts)
    out.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
    if holes.OutlineCount():
        holes.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST); out.BooleanSubtract(holes, pcbnew.SHAPE_POLY_SET.PM_FAST)
    return out


def _no_holes(acc):
    """穴のある形（o や e の中）を、穴を通る縦の線で左右に切って、穴のない形だけにする。
    EasyEDA は KiCad の「切れ目でつないだ穴」を読めず、穴が埋まってしまうため。"""
    out, todo = [], []
    acc = pcbnew.SHAPE_POLY_SET(acc); acc.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
    for i in range(acc.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(acc.COutline(i))
        for h in range(acc.HoleCount(i)): one.AddHole(acc.CHole(i, h))
        todo.append(one)
    big, ov = mm(1000), mm(0.002)
    guard = 0
    while todo:
        guard += 1; assert guard < 200000, "_no_holes が終わらない"
        one = todo.pop()
        if one.HoleCount(0) == 0:
            out.append(pcbnew.SHAPE_LINE_CHAIN(one.COutline(0))); continue
        bb = one.CHole(0, 0).BBox(); cx = bb.GetX() + max(2, min(bb.GetWidth() // 2, mm(0.02)))   # 穴の左端のすぐ右（必ず穴の中を通る）
        ob = one.BBox()
        for x0, x1 in ((ob.GetX() - big, cx + ov), (cx - ov, ob.GetRight() + big)):
            r = pcbnew.SHAPE_POLY_SET(); r.NewOutline()
            for px, py in ((x0, ob.GetY() - 10), (x1, ob.GetY() - 10), (x1, ob.GetBottom() + 10), (x0, ob.GetBottom() + 10)):
                r.Append(int(px), int(py))
            half = pcbnew.SHAPE_POLY_SET(one); half.BooleanIntersection(r, pcbnew.SHAPE_POLY_SET.PM_FAST)
            for j in range(half.OutlineCount()):
                q = pcbnew.SHAPE_POLY_SET(); q.AddOutline(half.COutline(j))
                for h in range(half.HoleCount(j)): q.AddHole(half.CHole(j, h))
                todo.append(q)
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
    for side, text, weight, cap, track, x, y, align in TEXTS:
        layers.append((pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS, _text_sps(text, weight, cap, track, x, y, align, side == "B")))
    for layer, acc in layers:
        for ol in _no_holes(acc):
            s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_POLY)
            p = pcbnew.SHAPE_POLY_SET(); p.AddOutline(ol)
            s.SetPolyShape(p); s.SetFilled(True); s.SetWidth(0); s.SetLayer(layer)
            board.Add(s); grp.AddItem(s); n += 1
    return n
