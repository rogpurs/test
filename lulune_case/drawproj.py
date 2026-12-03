"""3D形状 → 2D の線（隠れ線処理つき）。図面作成用"""
import numpy as np
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_QuasiUniformDeflection

# 視点：eye = 目のある方向（物体→目）, right = 画面の右方向
VIEWS = {
    "front":  ((0, 1, 0), (-1, 0, 0)),   # 正面図（壁の反対側から見る）
    "back":   ((0, -1, 0), (1, 0, 0)),   # 背面図（壁側から見る）
    "right":  ((-1, 0, 0), (0, -1, 0)),  # 右側面図（正面に向かって右から）
    "left":   ((1, 0, 0), (0, 1, 0)),    # 左側面図
    "top":    ((0, 0, 1), (-1, 0, 0)),   # 上面図（画面上 = 壁側）
    "bottom": ((0, 0, -1), (-1, 0, 0)),  # 下面図（画面上 = 正面側）
    "axial":  ((0, -1, 0), (0, 0, 1)),   # 部品の Z 軸を横向きに描く（押し棒）
}


def _edges_to_lines(comp, defl=0.02):
    out = []
    if comp is None or comp.IsNull():
        return out
    ex = TopExp_Explorer(comp, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge_s(ex.Current())
        c = BRepAdaptor_Curve(e)
        d = GCPnts_QuasiUniformDeflection(c, defl)
        if d.IsDone() and d.NbPoints() > 1:
            out.append(np.array([(d.Value(i).X(), d.Value(i).Y()) for i in range(1, d.NbPoints() + 1)]))
        ex.Next()
    return out


def project(shape, view):
    """shape: cq.Workplane/Shape. 戻り値 (見える線, 隠れ線) の list[np.ndarray(N,2)]"""
    s = shape.val().wrapped if hasattr(shape, "val") else getattr(shape, "wrapped", shape)
    eye, right = VIEWS[view] if isinstance(view, str) else view
    ax = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*eye), gp_Dir(*right))
    algo = HLRBRep_Algo()
    algo.Add(s)
    algo.Projector(HLRAlgo_Projector(ax))
    algo.Update()
    algo.Hide()
    h = HLRBRep_HLRToShape(algo)
    vis = _edges_to_lines(h.VCompound()) + _edges_to_lines(h.OutLineVCompound()) + \
        _edges_to_lines(h.Rg1LineVCompound())
    hid = _edges_to_lines(h.HCompound()) + _edges_to_lines(h.OutLineHCompound())
    return vis, hid


def to2d(p, view):
    """世界座標の点 → 図面上の (x, y)"""
    eye, right = VIEWS[view]
    e, r = np.array(eye, float), np.array(right, float)
    up = np.cross(e, r)
    p = np.asarray(p, float)
    return float(p @ r), float(p @ up)
