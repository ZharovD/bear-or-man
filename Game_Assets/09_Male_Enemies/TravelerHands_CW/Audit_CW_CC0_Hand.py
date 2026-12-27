"""Read-only local CC0 anatomical mesh audit for relaxed NPC hands."""
from pathlib import Path
import collections,json,hashlib,sys
root=Path(sys.argv[1]);p=root/'Game_Assets/09_Male_Enemies/RangerHead_CR/base.obj'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c'
v=[];uv=[];groups=collections.defaultdict(list);g=''
for l in p.read_text().splitlines():
 a=l.split()
 if not a:continue
 if a[0]=='v':v.append(tuple(map(float,a[1:4])))
 elif a[0]=='vt':uv.append(tuple(map(float,a[1:3])))
 elif a[0]=='g':g=a[1]
 elif a[0]=='f':groups[g].append([tuple(int(i)-1 for i in x.split('/')[:2])for x in a[1:]])
ids={i for f in groups['body']for i,_ in f}
print('BODY',len(ids),len(groups['body']),[(min(v[i][j]for i in ids),max(v[i][j]for i in ids))for j in range(3)])
joints={}
for k in groups:
 if k.startswith(('joint-l-hand','joint-l-finger','joint-l-elbow','joint-r-hand','joint-r-finger','joint-r-elbow')):
  indices={i for f in groups[k] for i,_ in f};p0=[sum(v[i][a]for i in indices)/len(indices)for a in range(3)];joints[k]=p0;print(k,[round(x,4)for x in p0])
for cutoff in (5,5.5,6,6.5,7,7.5):
 sub=[f for f in groups['body'] if all(v[i][0]>cutoff for i,_ in f)];ii={i for f in sub for i,_ in f};edges=collections.Counter(tuple(sorted((a[0],b[0])))for f in sub for a,b in zip(f,f[1:]+f[:1]));bd={i for edge,n in edges.items()if n==1 for i in edge}
 print('CUT',cutoff,len(ii),len(sub),len(bd),[(round(min(v[i][j]for i in ii),4),round(max(v[i][j]for i in ii),4))for j in range(3)] if ii else [])
(root/'Saved/CW_NPCHand_Audit/CW_CC0_Joints.json').write_text(json.dumps(joints,indent=2))
