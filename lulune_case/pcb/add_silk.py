"""ユーザーが EasyEDA（v12）で入れたシルク（文字・ロゴ）を、そのガーバーから読んで基板に戻す。
上面：「Hello from inside.」の文字だけ（部品の枠や NFC/SPK/BAT は元から基板にある）。下面：全部。"""
import math, os, re
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = {pcbnew.F_SilkS: ("user_silk/Gerber_TopSilkscreenLayer.GTO", lambda x, y: 119.0 < y < 126.0),
       pcbnew.B_SilkS: ("user_silk/Gerber_BottomSilkscreenLayer.GBO", lambda x, y: True)}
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
        o.Append(mm(x), mm(y))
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


def add_user_silk(board):
    for g in list(board.Groups()):
        if g.GetName() == "USER_SILK":
            for it in list(g.GetItems()): board.Remove(it)
            board.Remove(g)
    grp = pcbnew.PCB_GROUP(board); grp.SetName("USER_SILK"); board.Add(grp)
    n = 0
    for layer, (path, keep) in SRC.items():
        acc = read(path, keep)
        for i in range(acc.OutlineCount()):
            s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_POLY)
            p = pcbnew.SHAPE_POLY_SET(); p.AddOutline(acc.COutline(i))
            s.SetPolyShape(p); s.SetFilled(True); s.SetWidth(0); s.SetLayer(layer)
            board.Add(s); grp.AddItem(s); n += 1
    return n
