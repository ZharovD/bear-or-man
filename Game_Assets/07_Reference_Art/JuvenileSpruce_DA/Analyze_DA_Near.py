import sys,re,json
from pathlib import Path
D=Path(sys.argv[1]);out={}
for tag in ('Control','Candidate'):
 s=(D/tag/(tag+'.log')).read_text(encoding='utf-8',errors='replace')
 cap=re.findall(r'RAVENWOOD_DA_CAPTURE rows=(\d+) target=(.+?) eye=(.+?) height=([\d.]+) original=(.+?) rendered=(.+?) asset=(\S+) noCollision=1',s)
 near=re.findall(r'RAVENWOOD_DA_NEAR plans=(\d+) swaps=(\d+) existing=(\d+) total=(\d+) actualNew=(\d+)',s);total=re.findall(r'RAVENWOOD_TALL_UNDERGROWTH crowns=(\d+) fronds=(\d+) bankGroups=(\d+)',s);pose=re.findall(r'RAVENWOOD_CAPTURE kind=4 pose=(.*)',s)
 assert len(cap)==len(near)==len(total)==len(pose)==1,(tag,len(cap),len(near),len(total),len(pose));out[tag]=dict(cap=cap[0],near=list(map(int,near[0])),total=total[0],pose=pose[0])
a,b=out['Control'],out['Candidate'];assert a['cap'][:5]==b['cap'][:5] and a['pose']==b['pose'] and a['total']==b['total'],(a,b)
assert a['near'][0]==b['near'][0]>0 and a['near'][1]==0 and a['near'][3]==b['near'][3] and b['near'][1]==b['near'][4]==b['near'][0] and b['near'][2]+b['near'][4]==b['near'][3]
assert a['cap'][6].startswith('SM_Understory_') and b['cap'][6]=='SM_Raven_JuvenileSpruce_DA'
(D/'DA_NearNumerical.json').write_text(json.dumps(out,indent=2));print('DA_NEAR_MATCHED_CAPTURE_PASS',json.dumps(out))
