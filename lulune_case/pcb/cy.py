import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import pcbnew,sys
b=pcbnew.LoadBoard(sys.argv[1])
import design as D; H=D.BOARD_H
for f in b.GetFootprints():
    if sys.argv[2:] and f.GetReference() not in sys.argv[2:]: continue
    bb=f.GetCourtyard(pcbnew.B_CrtYd).BBox()
    t=lambda v:pcbnew.ToMM(v)
    print(f.GetReference(), "X %.2f..%.2f  Y %.2f..%.2f"%(t(bb.GetLeft())-100,t(bb.GetRight())-100,H-(t(bb.GetBottom())-100),H-(t(bb.GetTop())-100)))
