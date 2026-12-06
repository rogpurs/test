"""自前の自動配線（2 層・格子 A*）。

out/lulune_board_placed.kicad_pcb を読み、全ネットを配線して out/lulune_board.kicad_pcb に保存する。
- 格子 0.05mm、8 方向＋ビア。線幅 0.2（電源系 0.4、細ピッチから出る所も同じ幅で通る）、間隔 0.15
- NFC アンテナの内側と ESP32 アンテナの下は配線禁止
- 既にあるアンテナコイルの線は動かさず、その端から配線する
- 最後に GND ベタを埋め直し、KiCad の接続チェックで未配線数を出す
"""
import heapq
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

G = 0.05                      # 格子 [mm]
CLR = 0.15                    # 間隔
MARGIN = 0.035                 # 格子の誤差分の余裕
EDGE = 0.3                    # 基板の縁からの距離
W_SIG, W_PWR = 0.2, 0.4
U1_EXTRA = 0.12
W_PWR_MIN = 0.25
VIA_D, VIA_DRILL = 0.6, 0.3
VIA_COST = 14.0               # ビア 1 個 ≒ 0.7mm 分
FCU_COST = 1.25               # 表面（アンテナ側の GND 面）はなるべく使わない
BEND = 0.4
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)   # 0 = 部品面（v9 以降は基板ごと反転して F）, 1 = 電極面

# 配線する範囲（KiCad 座標 mm）：基板の下の帯（アンテナより下）
X0, X1 = 100.0, 100.0 + D.BOARD_W
Y0, Y1 = 100.0 + D.BOARD_H - (getattr(D, "ANT_Y0", D.BOARD_H + 0.8) - 0.8), 100.0 + D.BOARD_H
NX = int(round((X1 - X0) / G)) + 1
NY = int(round((Y1 - Y0) / G)) + 1
SS = 4                        # ラスタ化のときの細分割（なめらかに）

DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


def mm(v):
    return pcbnew.FromMM(float(v))


def tomm(v):
    return pcbnew.ToMM(v)


def gx(x):
    return int(round((x - X0) / G))


def gy(y):
    return int(round((y - Y0) / G))


def poly_mask(polys):
    """polys: [[(x, y) mm ...]] → bool[NY, NX]（格子点が中に入るか）"""
    img = Image.new("1", (NX, NY), 0)
    d = ImageDraw.Draw(img)
    for pts in polys:
        if len(pts) >= 3:
            d.polygon([((x - X0) / G, (y - Y0) / G) for x, y in pts], fill=1, outline=1)
    return np.array(img, dtype=bool)


def crop(m):
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return None
    j0, j1, i0, i1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return (j0, j1, i0, i1, m[j0:j1, i0:i1].copy())


def sps_polys(sps):
    out = []
    for i in range(sps.OutlineCount()):
        o = sps.COutline(i)
        out.append([(tomm(o.CPoint(j).x), tomm(o.CPoint(j).y)) for j in range(o.PointCount())])
    return out


def capsule_mask(a, b, r, shape=(None,)):
    """線分 a-b（mm）から距離 r 以内の格子点"""
    (ax, ay), (bx, by) = a, b
    i0 = max(0, int(math.floor((min(ax, bx) - r - X0) / G)))
    i1 = min(NX - 1, int(math.ceil((max(ax, bx) + r - X0) / G)))
    j0 = max(0, int(math.floor((min(ay, by) - r - Y0) / G)))
    j1 = min(NY - 1, int(math.ceil((max(ay, by) + r - Y0) / G)))
    if i1 < i0 or j1 < j0:
        return None
    xs = X0 + np.arange(i0, i1 + 1) * G
    ys = Y0 + np.arange(j0, j1 + 1) * G
    X, Y = np.meshgrid(xs, ys)
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        t = np.zeros_like(X)
    else:
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
    px, py = ax + t * dx, ay + t * dy
    m = (X - px) ** 2 + (Y - py) ** 2 <= r * r
    return (j0, j1 + 1, i0, i1 + 1, m)


class Router:
    def __init__(self, board):
        self.b = board
        self.nets = {}               # net 名 → {"pads": [...], "w": 幅}
        # cover[w][layer]：他のネットの銅から（間隔＋その幅の半分）以内の点の数（ネット別の数は own で引く）
        self.widths = (W_SIG, W_PWR_MIN, W_PWR)
        self.cover = {w: np.zeros((2, NY, NX), np.int16) for w in self.widths}
        self.vcover = np.zeros((2, NY, NX), np.int16)   # ビアを置けない（ビア半径＋間隔）
        self.items = {}              # net → [(kind, layer(s), geom)]  後で own を作る用
        self.hard = np.zeros((2, NY, NX), bool)         # 誰も通れない（縁・禁止エリア・NPTH）
        self.hardvia = np.zeros((NY, NX), bool)
        self.new_tracks = []         # (net, layer_index, a, b, w)
        self.new_vias = []           # (net, (x, y))

    # ---------- 障害物 ----------
    def _add(self, net, li, sl, sign=1):
        j0, j1, i0, i1, m = sl
        pass

    def add_pad(self, pad, net, extra=0.0):
        for li, L in enumerate(LAYERS):
            if not pad.IsOnLayer(L):
                continue
            for w in self.widths:
                s = pcbnew.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(s, L, mm(CLR + w / 2 + MARGIN + extra), mm(0.005))
                sl = crop(poly_mask(sps_polys(s)))
                if sl:
                    j0, j1, i0, i1, m = sl
                    self.cover[w][li, j0:j1, i0:i1] += m
                    self.items.setdefault(net, []).append(("m", li, w, sl))
            s = pcbnew.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(s, L, mm(CLR + VIA_D / 2 + MARGIN + extra), mm(0.005))
            sl = crop(poly_mask(sps_polys(s)))
            if sl:
                j0, j1, i0, i1, m = sl
                self.vcover[li, j0:j1, i0:i1] += m
                self.items.setdefault(net, []).append(("v", li, None, sl))

    def add_seg(self, net, li, a, b, w, sign=1):
        for ww in self.widths:
            sl = capsule_mask(a, b, w / 2 + CLR + ww / 2 + MARGIN)
            if sl:
                j0, j1, i0, i1, m = sl
                self.cover[ww][li, j0:j1, i0:i1] += sign * m
        sl = capsule_mask(a, b, w / 2 + CLR + VIA_D / 2 + MARGIN)
        if sl:
            j0, j1, i0, i1, m = sl
            self.vcover[li, j0:j1, i0:i1] += sign * m

    def add_via_obs(self, net, p, d, sign=1):
        for li in (0, 1):
            self.add_seg(net, li, p, p, d, sign)

    def own_masks(self, net, w):
        """そのネット自身が作っている cover（他ネットだけを見るために引く）"""
        own = np.zeros((2, NY, NX), np.int16)
        ownv = np.zeros((2, NY, NX), np.int16)
        for kind, li, ww, (j0, j1, i0, i1, m) in self.items.get(net, []):
            if kind == "m" and ww == w:
                own[li, j0:j1, i0:i1] += m
            elif kind == "v":
                ownv[li, j0:j1, i0:i1] += m
        for (n, li, a, b, tw) in self.track_list(net):
            sl = capsule_mask(a, b, tw / 2 + CLR + w / 2 + MARGIN)
            if sl:
                j0, j1, i0, i1, m = sl
                own[li, j0:j1, i0:i1] += m
            sl = capsule_mask(a, b, tw / 2 + CLR + VIA_D / 2 + MARGIN)
            if sl:
                j0, j1, i0, i1, m = sl
                ownv[li, j0:j1, i0:i1] += m
        for (n, p, d) in self.via_list(net):
            for li in (0, 1):
                sl = capsule_mask(p, p, d / 2 + CLR + w / 2 + MARGIN)
                if sl:
                    j0, j1, i0, i1, m = sl
                    own[li, j0:j1, i0:i1] += m
                sl = capsule_mask(p, p, d / 2 + CLR + VIA_D / 2 + MARGIN)
                if sl:
                    j0, j1, i0, i1, m = sl
                    ownv[li, j0:j1, i0:i1] += m
        return own, ownv

    def track_list(self, net):
        return [t for t in self.fixed_tracks + self.new_tracks if t[0] == net]

    def via_list(self, net):
        return [v for v in self.fixed_vias + [(n, p, VIA_D) for n, p in self.new_vias] if v[0] == net]

    # ---------- 読み込み ----------
    def load(self):
        b = self.b
        self.fixed_tracks, self.fixed_vias = [], []
        self.deep = set()
        self.pads = {}
        self.plabel = {}
        for fp in b.GetFootprints():
            for pad in fp.Pads():
                self.plabel[pad.m_Uuid.AsString()] = fp.GetReference() + "." + pad.GetNumber()
                net = pad.GetNetname()
                if not (pad.IsOnLayer(pcbnew.F_Cu) or pad.IsOnLayer(pcbnew.B_Cu)):
                    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                        pass
                    else:
                        continue
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    # 穴：両面とも通れない
                    pos = pad.GetPosition()
                    r = max(tomm(pad.GetDrillSize().x), tomm(pad.GetDrillSize().y)) / 2
                    for li in (0, 1):
                        for w in self.widths:
                            sl = capsule_mask((tomm(pos.x), tomm(pos.y)), (tomm(pos.x), tomm(pos.y)),
                                              r + 0.25 + w / 2)
                            if sl:
                                j0, j1, i0, i1, m = sl
                                self.hard[li, j0:j1, i0:i1] |= m if w == W_PWR else False
                    sl = capsule_mask((tomm(pos.x), tomm(pos.y)), (tomm(pos.x), tomm(pos.y)), r + 0.25 + VIA_D / 2)
                    j0, j1, i0, i1, m = sl
                    self.hardvia[j0:j1, i0:i1] |= m
                    # 細い線用は幅に合わせて（簡単のため太い方で塞ぐ）
                    continue
                # ESP32-C6（U1）：EasyEDA が自分の部品ライブラリの形（パッドが少し大きい）に置き換えるので、
                # まわりは 0.12mm 余分に空け、線はパッドの真ん中近くで終える
                if fp.GetReference() == "U1":
                    self.deep.add(pad.m_Uuid.AsString())
                self.add_pad(pad, net, U1_EXTRA if fp.GetReference() == "U1" else 0.0)
                # パッドの上にはビアを置かない（自分のネットでも。はんだが穴に吸われる／EasyEDA でつながらない）
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                    s = pcbnew.SHAPE_POLY_SET()
                    pad.TransformShapeToPolygon(s, pcbnew.F_Cu if pad.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu,
                                                mm(VIA_D / 2 + 0.05), mm(0.005))
                    sl = crop(poly_mask(sps_polys(s)))
                    if sl:
                        j0, j1, i0, i1, m = sl
                        self.hardvia[j0:j1, i0:i1] |= m
                if net:
                    self.pads.setdefault(net, []).append(pad)
        for t in b.GetTracks():
            net = t.GetNetname()
            if t.GetClass() == "PCB_VIA":
                p = (tomm(t.GetPosition().x), tomm(t.GetPosition().y))
                d = tomm(t.GetWidth())
                self.fixed_vias.append((net, p, d))
                self.add_via_obs(net, p, d)
            else:
                L = t.GetLayer()
                if L not in LAYERS:
                    continue
                li = LAYERS.index(L)
                a = (tomm(t.GetStart().x), tomm(t.GetStart().y))
                bb = (tomm(t.GetEnd().x), tomm(t.GetEnd().y))
                w = tomm(t.GetWidth())
                self.fixed_tracks.append((net, li, a, bb, w))
                self.add_seg(net, li, a, bb, w)
        # 縁
        ii = X0 + np.arange(NX) * G
        jj = Y0 + np.arange(NY) * G
        Xg, Yg = np.meshgrid(ii, jj)
        dist_edge = np.minimum.reduce([Xg - X0, X1 - Xg, Yg - Y0, Y1 - Yg])
        for li in (0, 1):
            self.edge_d = dist_edge
        # 禁止エリア
        for z in b.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
                m = poly_mask(sps_polys(z.Outline()))
                # 線の幅の分だけ広げる
                from scipy.ndimage import binary_dilation
                k = int(math.ceil((W_PWR / 2 + 0.05) / G))
                yy, xx = np.ogrid[-k:k + 1, -k:k + 1]
                m = binary_dilation(m, structure=(xx * xx + yy * yy) <= k * k)
                for li, L in enumerate(LAYERS):          # その面だけ（電極面だけの禁止もある）
                    if z.IsOnLayer(L):
                        self.hard[li] |= m
                if z.GetDoNotAllowVias():
                    kv = int(math.ceil((VIA_D / 2 + 0.05) / G))
                    yy, xx = np.ogrid[-kv:kv + 1, -kv:kv + 1]
                    self.hardvia |= binary_dilation(poly_mask(sps_polys(z.Outline())),
                                                    structure=(xx * xx + yy * yy) <= kv * kv)
        # 表の銅（アンテナ側）は上の端（アンテナ禁止エリアの手前）までに
        self.hardvia |= dist_edge < EDGE + VIA_D / 2
        # ネットの幅
        for net in self.pads:
            self.nets[net] = W_PWR if net in D.POWER_NETS else W_SIG
        self.base_cover = {w: c.copy() for w, c in self.cover.items()}
        self.base_vcover = self.vcover.copy()

    def ideal(self, net):
        """他のネットの新しい線がない状態での、そのネットの経路（ぶつかっているネットを探す用）"""
        saved = (self.cover, self.vcover, self.new_tracks, self.new_vias, self.failed)
        self.cover = {w: c.copy() for w, c in self.base_cover.items()}
        self.vcover = self.base_vcover.copy()
        self.new_tracks, self.new_vias, self.failed = [], [], []
        f = self.route_net(net)
        res = (list(self.new_tracks), list(self.new_vias), f)
        self.cover, self.vcover, self.new_tracks, self.new_vias, self.failed = saved
        return res

    # ---------- 経路探索 ----------
    def free_map(self, net, w):
        own, ownv = self.own_masks(net, w)
        other = (self.cover[w] - own) > 0
        free = ~other & ~self.hard
        free &= (self.edge_d >= EDGE + w / 2)[None]
        vfree = ((self.vcover - ownv) <= 0).all(axis=0) & ~self.hardvia
        return free, vfree

    def pad_cells(self, pad, li):
        s = pcbnew.SHAPE_POLY_SET()
        sh = -0.3 if pad.m_Uuid.AsString() in getattr(self, "deep", ()) else -0.02
        pad.TransformShapeToPolygon(s, LAYERS[li], mm(sh), mm(0.005))
        m = poly_mask(sps_polys(s))
        if not m.any():
            p = pad.GetPosition()
            m = np.zeros((NY, NX), bool)
            m[gy(tomm(p.y)), gx(tomm(p.x))] = True
        return m

    def astar(self, net, w, src, dst, free, vfree, box):
        """src, dst: bool[2, NY, NX]。box: (j0, j1, i0, i1)。戻り値：[(li, j, i)] の経路"""
        j0, j1, i0, i1 = box
        H, Wd = j1 - j0, i1 - i0
        fr = free[:, j0:j1, i0:i1] | src[:, j0:j1, i0:i1] | dst[:, j0:j1, i0:i1]
        vf = vfree[j0:j1, i0:i1]
        ds = dst[:, j0:j1, i0:i1]
        tj = np.argwhere(ds)
        if len(tj) == 0:
            return None
        # 目標までの距離の目安：目標の外接箱
        tl, tjj, tii = tj[:, 0], tj[:, 1], tj[:, 2]
        bj0, bj1, bi0, bi1 = tjj.min(), tjj.max(), tii.min(), tii.max()

        def h(j, i):
            dj = max(bj0 - j, 0, j - bj1)
            di = max(bi0 - i, 0, i - bi1)
            return (max(dj, di) + 0.41421356 * min(dj, di))

        g = np.full((2, H, Wd), np.inf)
        par = np.full((2, H, Wd), -1, np.int64)
        pdir = np.full((2, H, Wd), -1, np.int8)
        heap = []
        for li, j, i in np.argwhere(src[:, j0:j1, i0:i1]):
            g[li, j, i] = 0
            heapq.heappush(heap, (h(j, i), 0.0, int(li), int(j), int(i)))
        fcost = (1.0, FCU_COST)
        found = None
        while heap:
            f, gc, li, j, i = heapq.heappop(heap)
            if gc > g[li, j, i]:
                continue
            if ds[li, j, i]:
                found = (li, j, i)
                break
            dprev = pdir[li, j, i]
            for k, (di, dj) in enumerate(DIRS):
                nj, ni = j + dj, i + di
                if nj < 0 or nj >= H or ni < 0 or ni >= Wd or not fr[li, nj, ni]:
                    continue
                if k >= 4 and not (fr[li, j, ni] or fr[li, nj, i]):
                    continue
                c = (1.41421356 if k >= 4 else 1.0) * fcost[li]
                if dprev >= 0 and dprev != k:
                    c += BEND
                ng = gc + c
                if ng < g[li, nj, ni]:
                    g[li, nj, ni] = ng
                    par[li, nj, ni] = (li * H + j) * Wd + i
                    pdir[li, nj, ni] = k
                    heapq.heappush(heap, (ng + h(nj, ni), ng, li, nj, ni))
            # ビア
            if vf[j, i]:
                ol = 1 - li
                if fr[ol, j, i]:
                    ng = gc + VIA_COST
                    if ng < g[ol, j, i]:
                        g[ol, j, i] = ng
                        par[ol, j, i] = (li * H + j) * Wd + i
                        pdir[ol, j, i] = -1
                        heapq.heappush(heap, (ng + h(j, i), ng, ol, j, i))
        if not found:
            return None
        path = []
        li, j, i = found
        while True:
            path.append((li, j + j0, i + i0))
            p = par[li, j, i]
            if p < 0:
                break
            li, rem = divmod(int(p), H * Wd)
            j, i = divmod(rem, Wd)
        return path[::-1]

    def commit(self, net, w, path):
        """格子の経路を、まっすぐな部分ごとの線とビアにする"""
        def xy(j, i):
            return (X0 + i * G, Y0 + j * G)
        segs = []
        start = path[0]
        prev = path[0]
        d = None
        for cur in path[1:]:
            if cur[0] != prev[0]:          # ビア
                if prev != start:
                    segs.append((start[0], xy(start[1], start[2]), xy(prev[1], prev[2])))
                self.new_vias.append((net, xy(prev[1], prev[2])))
                self.add_via_obs(net, xy(prev[1], prev[2]), VIA_D)
                start = cur
                d = None
            else:
                nd = (cur[1] - prev[1], cur[2] - prev[2])
                if d is not None and nd != d:
                    segs.append((prev[0], xy(start[1], start[2]), xy(prev[1], prev[2])))
                    start = prev
                d = nd
            prev = cur
        if prev != start and prev[0] == start[0]:
            segs.append((start[0], xy(start[1], start[2]), xy(prev[1], prev[2])))
        for li, a, b in segs:
            self.new_tracks.append((net, li, a, b, w))
            self.add_seg(net, li, a, b, w)
        return len(segs)

    def route_net(self, net):
        w = self.nets[net]
        pads = self.pads[net]
        free, vfree = self.free_map(net, w)
        pcells = []
        for p in pads:
            m = np.zeros((2, NY, NX), bool)
            for li in (0, 1):
                if p.IsOnLayer(LAYERS[li]):
                    m[li] = self.pad_cells(p, li)
            pcells.append(m)
        # 固定の線・ビアも「つなぐ相手」として扱う（固定の線どうしがつながっているとは限らない）
        for (n, li, a, b, tw) in self.track_list(net):
            sl = capsule_mask(a, b, tw / 2)
            if sl:
                j0, j1, i0, i1, m = sl
                mm_ = np.zeros((2, NY, NX), bool)
                mm_[li, j0:j1, i0:i1] |= m
                pcells.append(mm_)
        for (n, p, d) in self.via_list(net):
            if Y0 <= p[1] <= Y1:
                mm_ = np.zeros((2, NY, NX), bool)
                mm_[:, gy(p[1]), gx(p[0])] = True
                pcells.append(mm_)
        # 重なっているものは先にまとめる
        tree = np.zeros((2, NY, NX), bool)
        todo = list(range(len(pcells)))
        tree |= pcells[todo.pop(0)]
        grown = True
        while grown:
            grown = False
            for k in list(todo):
                if (tree & pcells[k]).any():
                    tree |= pcells[k]; todo.remove(k); grown = True
        fails = 0
        while todo:
            # 木にいちばん近いパッド
            tj = np.argwhere(tree.any(axis=0))
            best = None
            for k in todo:
                c = np.argwhere(pcells[k].any(axis=0)).mean(axis=0)
                dd = np.min(np.abs(tj - c).sum(axis=1))
                if best is None or dd < best[0]:
                    best = (dd, k)
            k = best[1]
            todo.remove(k)
            if (tree & pcells[k]).any():
                tree |= pcells[k]
                continue
            path = None
            for mg in (2.0, 5.0, 12.0, 100.0):
                sj = np.argwhere(tree.any(axis=0))
                dj = np.argwhere(pcells[k].any(axis=0))
                # 探す範囲：パッドと、パッドに近い木の部分
                c = dj.mean(axis=0)
                near = sj[np.abs(sj - c).sum(axis=1) <= np.abs(sj - c).sum(axis=1).min() + mg / G * 2]
                allp = np.vstack([near, dj])
                m = int(mg / G)
                box = (max(0, allp[:, 0].min() - m), min(NY, allp[:, 0].max() + m + 1),
                       max(0, allp[:, 1].min() - m), min(NX, allp[:, 1].max() + m + 1))
                path = self.astar(net, w, tree, pcells[k], free, vfree, box)
                if path:
                    break
            if not path and w > W_SIG:
                wn = W_PWR_MIN               # 電源は細くても 0.25mm（EasyEDA の Power 規則）
                free2, vfree2 = self.free_map(net, wn)
                for mg in (2.0, 6.0, 100.0):
                    sj = np.argwhere(tree.any(axis=0))
                    dj = np.argwhere(pcells[k].any(axis=0))
                    allp = np.vstack([sj, dj])
                    m = int(mg / G)
                    box = (max(0, allp[:, 0].min() - m), min(NY, allp[:, 0].max() + m + 1),
                           max(0, allp[:, 1].min() - m), min(NX, allp[:, 1].max() + m + 1))
                    path = self.astar(net, wn, tree, pcells[k], free2, vfree2, box)
                    if path:
                        self.commit(net, wn, path)
                        for li, j, i in path:
                            tree[li, j, i] = True
                        tree |= pcells[k]
                        free, vfree = self.free_map(net, w)
                        break
                if path:
                    continue
            if not path:
                fails += 1
                self.failed.append((net, self.plabel[pads[k].m_Uuid.AsString()] if k < len(pads) else f"fixed#{k}"))
                continue
            self.commit(net, w, path)
            for li, j, i in path:
                tree[li, j, i] = True
            tree |= pcells[k]
            free, vfree = self.free_map(net, w)
        return fails

    def rip(self, net):
        for t in [t for t in self.new_tracks if t[0] == net]:
            self.add_seg(net, t[1], t[2], t[3], t[4], -1)
        for v in [v for v in self.new_vias if v[0] == net]:
            self.add_via_obs(net, v[1], VIA_D, -1)
        self.new_tracks = [t for t in self.new_tracks if t[0] != net]
        self.new_vias = [v for v in self.new_vias if v[0] != net]

    def run(self, order):
        self.failed = []
        for net in order:
            self.route_net(net)
        return self.failed

    def write(self):
        b = self.b
        nets = b.GetNetsByName()
        for (net, li, a, bb, w) in self.new_tracks:
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
            t.SetEnd(pcbnew.VECTOR2I(mm(bb[0]), mm(bb[1])))
            t.SetWidth(mm(w))
            t.SetLayer(LAYERS[li])
            t.SetNet(nets[net])
            b.Add(t)
        for (net, p) in self.new_vias:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(mm(p[0]), mm(p[1])))
            v.SetWidth(mm(VIA_D))
            v.SetDrill(mm(VIA_DRILL))
            v.SetNet(nets[net])
            b.Add(v)


def seg_dist(a, b, c, d):
    def pd(p, a, b):
        ax, ay = a; bx, by = b; px, py = p
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
        return math.hypot(px - ax - t * dx, py - ay - t * dy)
    return min(pd(a, c, d), pd(b, c, d), pd(c, a, b), pd(d, a, b))


def blockers(r, net):
    tr, vs, f = r.ideal(net)
    out = set()
    items = [(li, a, b, w) for (_, li, a, b, w) in tr] + [(li, p, p, VIA_D) for (_, p) in vs for li in (0, 1)]
    for (n, li, a, b, w) in r.new_tracks:
        if n == net:
            continue
        for (lj, c, d, w2) in items:
            if lj == li and seg_dist(a, b, c, d) < w / 2 + w2 / 2 + CLR + 0.05:
                out.add(n)
                break
    for (n, p) in r.new_vias:
        if n == net or n in out:
            continue
        for (lj, c, d, w2) in items:
            if seg_dist(p, p, c, d) < VIA_D / 2 + w2 / 2 + CLR + 0.05:
                out.add(n)
                break
    return out, f


def net_len(r, net):
    pts = np.array([[tomm(p.GetPosition().x), tomm(p.GetPosition().y)] for p in r.pads[net]])
    return (pts.max(0) - pts.min(0)).sum()


def main():
    src = os.path.join(OUT, "lulune_board_placed.kicad_pcb")
    b = pcbnew.LoadBoard(src)
    r = Router(b)
    r.load()
    nets = [n for n in r.pads if len(r.pads[n]) + len(r.track_list(n)) >= 2 and n]
    # 順番：GND 以外を短い順 → GND（ベタでもつながるので最後）
    nfc = [n for n in nets if any(p.GetParentFootprint() is not None and False for p in [])]
    nfc_refs = {"U3", "Y1"} | {f"C{i}" for i in range(11, 36)} | {"L2", "L3"} | {f"R{i}" for i in range(9, 17)}
    def is_nfc(n):
        return any(r.plabel[p.m_Uuid.AsString()].split(".")[0] in nfc_refs for p in r.pads[n])
    first = [n for n in nets if n != "GND" and is_nfc(n)]
    rest = [n for n in nets if n != "GND" and n not in first]
    def u3pin(n):
        ks = [int(r.plabel[p.m_Uuid.AsString()].split(".")[1]) for p in r.pads[n]
              if r.plabel[p.m_Uuid.AsString()].startswith("U3.") and r.plabel[p.m_Uuid.AsString()].split(".")[1].isdigit()]
        return min(ks) if ks else 999
    u3 = sorted([n for n in first if u3pin(n) < 999], key=lambda n: (-(11 <= u3pin(n) <= 30), u3pin(n)))
    first = [n for n in first if n not in u3]
    order = u3 + sorted(first, key=lambda n: net_len(r, n)) + sorted(rest, key=lambda n: net_len(r, n)) + ["GND"]
    print("order", order[:20], flush=True)
    failed = r.run(order)
    best = (len(failed), list(r.new_tracks), list(r.new_vias), list(failed))
    # つながらなかったネットを先頭にして、邪魔をしたネットを外してやり直す（数回）
    import random, time as _t
    random.seed(1)
    status = {}
    for n, _ in failed:
        status[n] = status.get(n, 0) + 1
    t0 = _t.time()
    hist = {}
    for it in range(60):
        bad = [n for n, c in status.items() if c > 0]
        total = sum(status.values())
        print(f"iter {it}: unrouted {total} {bad}", flush=True)
        if not bad or _t.time() - t0 > 3600:
            break
        net = bad[it % len(bad)]
        blk, f_ideal = blockers(r, net)
        if f_ideal:
            print("  ideal also fails:", net, flush=True)
            status[net] = status[net]  # 形の上で通らない
            hist[net] = hist.get(net, 0) + 1
            if hist[net] > 2:
                continue
        blk.discard("GND")
        blk = list(blk)
        random.shuffle(blk)
        print("  rip", net, "blockers", blk, flush=True)
        for n in [net] + blk:
            r.rip(n)
        r.failed = []
        for n in [net] + blk:
            status[n] = r.route_net(n)
        total = sum(status.values())
        if total < best[0]:
            best = (total, list(r.new_tracks), list(r.new_vias), [x for x in status.items() if x[1]])
    failed = [x for x in status.items() if x[1]]
    if sum(c for _, c in failed) > best[0]:
        r.new_tracks, r.new_vias, failed = best[1], best[2], best[3]
    print("unrouted connections:", failed, flush=True)
    r.write()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    print("KiCad unconnected:", b.GetConnectivity().GetUnconnectedCount(False))
    out = os.path.join(OUT, "lulune_board.kicad_pcb")
    b.Save(out)
    print("saved", out, len(r.new_tracks), "tracks", len(r.new_vias), "vias")


if __name__ == "__main__":
    main()
