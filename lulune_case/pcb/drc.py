import pcbnew,sys,re,collections
b=pcbnew.LoadBoard(sys.argv[1])
out=sys.argv[2]
pcbnew.WriteDRCReport(b,out,pcbnew.EDA_UNITS_MILLIMETRES,True)
t=open(out).read()
c=collections.Counter(re.findall(r'^\[(\w+)\]',t,re.M))
print(dict(c))
