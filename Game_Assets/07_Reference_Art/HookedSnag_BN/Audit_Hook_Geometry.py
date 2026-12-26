"""Pure Python independent geometry precheck, no Blender import/process or output mesh."""
from pathlib import Path
import math,json,hashlib
class V:
 def __init__(self,a): self.a=tuple(a.a if isinstance(a,V) else a)
 def __getitem__(self,i):return self.a[i]
 x=property(lambda s:s[0]);y=property(lambda s:s[1]);z=property(lambda s:s[2])
 def __add__(s,o):return V(a+b for a,b in zip(s.a,o.a))
 def __sub__(s,o):return V(a-b for a,b in zip(s.a,o.a))
 def __mul__(s,k):return V(a*k for a in s.a)
 __rmul__=__mul__
 @property
 def length(s):return math.sqrt(s.dot(s))
 def dot(s,o):return sum(a*b for a,b in zip(s.a,o.a))
 def normalized(s):return s*(1/s.length)
 def cross(s,o):return V((s.y*o.z-s.z*o.y,s.z*o.x-s.x*o.z,s.x*o.y-s.y*o.x))
P=Path(__file__).parent
old=P.parent/'HorrorVisual_Audit'/'Build_Broken_Snag.py'
new=P/'Build_Hooked_Snag.py'
def geom(p):
 s=p.read_text(); fragment=s[s.index('v=[]; faces=[];'):s.index('mesh=bpy.data.meshes.new(name)')]
 env={'Vector':V,'math':math}; exec(compile(fragment,str(p),'exec'),env)
 return env['v'],env['faces'],env['mids']
a,af,am=geom(old); b,bf,bm=geom(new)
lo=[min(q[i] for q in b) for i in range(3)]; hi=[max(q[i] for q in b) for i in range(3)]
lower_a=[v.a for v in a if v.z<5.2]; lower_b=[v.a for v in b if v.z<5.2]
assert lower_a==lower_b, 'lower trunk geometry changed'
assert max(math.hypot(q.x,q.y) for q in b if q.z<4.8)<.32
assert -1.4205<lo[0] and hi[0]<2.1686 and -2.4344<lo[1] and hi[1]<1.2057
assert -0.16<lo[2]<-0.02 and 12.<hi[2]<13.3
assert max(math.hypot(q.x,q.y) for q in b)<2.45
count=lambda fs:sum(len(f)-2 for f in fs)
assert count(bf)<=count(af)==1620
edges={}
for f in bf:
 for x,y in zip(f,f[1:]+f[:1]):
  k=tuple(sorted((x,y))); pair=edges.setdefault(k,[0,0]); pair[0]+=1; pair[1]+=1 if x<y else -1
 for idx in range(1,len(f)-1): assert (b[f[idx]]-b[f[0]]).cross(b[f[idx+1]]-b[f[0]]).length>1e-10
assert all(c==2 and o==0 for c,o in edges.values())
report={'portableGeometryOnly':True,'oldScriptSHA256':hashlib.sha256(old.read_bytes()).hexdigest(),'newScriptSHA256':hashlib.sha256(new.read_bytes()).hexdigest(),'oldTriangles':count(af),'newTriangles':count(bf),'newVertices':len(b),'newFaces':len(bf),'lowerVerticesExactlyIdentical':len(lower_b),'lowerMaxRadius':max(math.hypot(q.x,q.y) for q in b if q.z<4.8),'bounds_m':[lo,hi],'maxRadius_m':max(math.hypot(q.x,q.y) for q in b),'section_triangles':{str(k):sum(len(f)-2 for f,m in zip(bf,bm) if m==k) for k in set(bm)},'closedDirectedEdges':len(edges)}
print(json.dumps(report,indent=2))
