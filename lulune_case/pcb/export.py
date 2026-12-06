"""発注・取り込み用のファイルをまとめる：KiCad プロジェクト一式（EasyEDA Pro に取り込む）・BOM・CPL"""
import csv, os, sys, zipfile, collections, shutil
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,"out"); REL=os.path.join(HERE,"release")
os.makedirs(REL,exist_ok=True)
src=os.path.join(OUT,"lulune_board_placed.kicad_pcb")
b=pcbnew.LoadBoard(src)
import add_silk; print("user silk shapes", add_silk.add_user_silk(b))   # v12 で EasyEDA に入れた文字・ロゴ

def zones_to_copper(board):
    """ベタ（ゾーン）を、KiCad で塗った形のままの銅の図形（穴のない形に分割）に置き換える。
    EasyEDA は取り込んだゾーンを自分で塗り直すとき、ほかの信号の線やパッドをよけずに全体を塗ってしまう
    （最終 Gerber で 44 本全部が GND とショートしていた）。完成形の銅を入れれば EasyEDA の塗り直しに頼らない。"""
    n = 0
    for zn in list(board.Zones()):
        if not zn.GetIsRuleArea():
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if not zn.IsOnLayer(layer): continue
                for ol in add_silk._no_holes(zn.GetFilledPolysList(layer)):
                    sh = pcbnew.PCB_SHAPE(board); sh.SetShape(pcbnew.SHAPE_T_POLY)
                    ps = pcbnew.SHAPE_POLY_SET(); ps.AddOutline(ol)
                    sh.SetPolyShape(ps); sh.SetFilled(True); sh.SetWidth(0); sh.SetLayer(layer)
                    board.Add(sh); n += 1      # KiCad 7 の図形には信号名を付けられない（形は KiCad で塗った通り）
        board.Remove(zn)        # 配線用の立ち入り禁止の枠も消す（もう配線は終わっている）
    return n
print("copper pieces from zones", zones_to_copper(b))
pcb=os.path.join(REL,"lulune_board.kicad_pcb"); b.Save(pcb)
shutil.copy(os.path.join(OUT,"lulune_board.kicad_sch"),os.path.join(REL,"lulune_board.kicad_sch"))
pro=os.path.join(REL,"lulune_board.kicad_pro")
if not os.path.exists(pro): shutil.copy(os.path.join(OUT,"lulune_board_placed.kicad_pro"),pro)
# BOM（JLCPCB 形式）
groups=collections.OrderedDict()
for p in D.P:
    if p["dnp"] or p["fp"].startswith("TestPoint"): continue  # テストパッドは部品なし
    key=(p["value"],p["fp"].split(":")[1],p["lcsc"],p.get("note",""))
    groups.setdefault(key,[]).append(p["ref"])
with open(os.path.join(REL,"lulune_board_BOM.csv"),"w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["Comment","Designator","Footprint","LCSC Part #","Qty","Note"])
    for (val,fp,lc,note),refs in groups.items():
        w.writerow([val,",".join(refs),fp,lc,len(refs),note])
# CPL（KiCad の画面＝部品面から見て左下が原点、Top 面実装）
H=D.BOARD_H
with open(os.path.join(REL,"lulune_board_CPL.csv"),"w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["Designator","Mid X","Mid Y","Layer","Rotation"])
    for fp in b.GetFootprints():
        if fp.GetFPID().GetLibItemName().wx_str().startswith(("TestPoint","MountingHole")): continue
        pos=fp.GetPosition()
        x=pcbnew.ToMM(pos.x)-100; y=H-(pcbnew.ToMM(pos.y)-100)
        w.writerow([fp.GetReference(),f"{x:.3f}mm",f"{y:.3f}mm","Bottom" if fp.IsFlipped() else "Top",f"{fp.GetOrientationDegrees()%360:.1f}"])
z=os.path.join(REL,"lulune_board_v13.1_for_easyeda.zip")
with zipfile.ZipFile(z,"w",zipfile.ZIP_DEFLATED) as zf:
    for n in ("lulune_board.kicad_pro","lulune_board.kicad_sch","lulune_board.kicad_pcb","lulune_board_BOM.csv","lulune_board_CPL.csv","lulune_board_placement.png","lulune_board_front.png","EASYEDA_手順.txt"):
        zf.write(os.path.join(REL,n),n)
print("ok",z, "BOM lines",len(groups))
