
import math, random, struct, wave
from pathlib import Path
art=Path(r'G:\Bear_or_man_UE59\Game_Assets\07_Reference_Art\Audio')
art.mkdir(exist_ok=True)
rate=48000
for i in range(3):
 rng=random.Random(8261+i*313)
 count=int(rate*.83)
 out=[]
 slow=mid=prev=0.0
 echo=[0.0]*int(rate*.062)
 drift=rng.uniform(-.08,.08)
 for j in range(count):
  t=j/rate
  n=rng.uniform(-1,1)
  mid=.72*mid+.28*n
  slow=.963*slow+.037*n
  snap=(n-prev*.26)*math.exp(-t*121)*.43
  body=(mid*.84+slow*1.52)*math.exp(-t*27)
  bump=(math.sin(2*math.pi*((63+3*i)*t+(12+3*i)*(1-math.exp(-t*18))/18))*math.exp(-t*23))*.30
  dry=(snap+body+bump)*min(1.0,t*5000)
  tail=(.46*mid+.44*slow)*math.exp(-t*6.4)*(1-math.exp(-t*34))
  tap=echo[j%len(echo)]
  echo[j%len(echo)]=dry*.20+tap*.13
  out.append((math.tanh(dry*1.21+tail*.53+tap*.62))*min(1,(count-1-j)/(rate*.019)))
  prev=n
 pk=max(map(abs,out)); scale=.83/pk
 names=['S_Raven_Shot_DryA','S_Raven_Shot_DryB','S_Raven_Shot_DryC']
 path=art/(names[i]+'.wav')
 with wave.open(str(path),'wb') as w:
  w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
  w.writeframes(struct.pack(f'<{len(out)}h',*[round(x*scale*32767) for x in out]))
 with wave.open(str(path),'rb') as w:
  assert (w.getframerate(),w.getnchannels(),w.getnframes())==(48000,1,count)
 print(path.name,count,pk,flush=True)
