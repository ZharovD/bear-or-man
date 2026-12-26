"""BP portable reference only: objective state and evidence bounds, not UE code.
No external assets, no runtime, no live project writes."""
from dataclasses import dataclass
from enum import Enum,auto
from pathlib import Path
import math,re,json,hashlib,sys
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BP_ExplorationLoop_Audit'
class Phase(Enum):
    FREE=auto(); FIND_NOTE=auto(); FIND_RADIO=auto(); CALLING=auto(); WON=auto()
@dataclass(frozen=True)
class Hit:
    role:str
    actual_registered:bool=True
    line_of_sight:bool=True
    distance_cm:float=150.
    alive:bool=True
    visible:bool=True
    valid_approach:bool=True
    correct_seed:bool=True
    def allowed(self):
        return (self.actual_registered and self.line_of_sight and self.alive and
                self.visible and self.valid_approach and self.correct_seed and 0<=self.distance_cm<=300.)
@dataclass
class Session:
    phase:Phase
    radio_identity:str|None=None
    call_elapsed:float=0.
    wins:int=0
    note_count:int=0
    def interact(self,hit:Hit,identity:str):
        if not hit.allowed():return False
        if self.phase is Phase.FIND_NOTE and hit.role=='note':
            self.phase=Phase.FIND_RADIO;self.note_count+=1;return True
        if self.phase is Phase.FIND_RADIO and hit.role=='radio':
            self.phase=Phase.CALLING;self.radio_identity=identity;self.call_elapsed=0.;return True
        return False
    def tick_call(self,dt:float,alive=True,stays_near=True,registered=True,same_identity=True):
        if self.phase is not Phase.CALLING:return
        if not alive:self.death();return
        if not (stays_near and registered and same_identity):
            self.phase=Phase.FIND_RADIO;self.radio_identity=None;self.call_elapsed=0.;return
        self.call_elapsed+=max(0.,dt)
        if self.call_elapsed>=4.:
            self.phase=Phase.WON;self.wins+=1;self.radio_identity=None
    def death(self):
        if self.phase not in (Phase.FREE,Phase.WON):
            self.phase=Phase.FIND_NOTE;self.radio_identity=None;self.call_elapsed=0.;self.note_count=0
def start(enabled,both_sites,within_budget):
    return Session(Phase.FIND_NOTE if enabled and both_sites and within_budget else Phase.FREE)
def clue(from_xy,to_xy):
    dx=to_xy[0]-from_xy[0];dy=to_xy[1]-from_xy[1]
    # World +X = compass north, +Y = east. 10 degree written bearing,
    # 25-meter distance band. Not dynamic/path/target marker.
    bearing=math.degrees(math.atan2(dy,dx))%360
    rounded=int(math.floor(bearing/10+.5)*10)%360
    metres=math.hypot(dx,dy)/100
    lower=int(math.floor(metres/25)*25)
    return rounded,(lower,lower+25)
# Gate examples: wrong order, invisible/invalid/far/foreign seed, alternative
# real site, call interruption and retry, death, duplicate success, free mode.
s=start(True,True,True)
assert not s.interact(Hit('radio'),'early') and s.phase is Phase.FIND_NOTE
assert not s.interact(Hit('note',actual_registered=False),'fake')
assert not s.interact(Hit('note',line_of_sight=False),'behind_tree')
assert not s.interact(Hit('note',distance_cm=301),'far')
assert not s.interact(Hit('note',correct_seed=False),'old_world')
assert not s.interact(Hit('note',visible=False),'hidden')
assert not s.interact(Hit('note',valid_approach=False),'bad_floor')
assert s.interact(Hit('note'),'alt_cabin') and s.phase is Phase.FIND_RADIO and s.note_count==1
assert not s.interact(Hit('note'),'same') and s.note_count==1
assert s.interact(Hit('radio'),'alt_tower');s.tick_call(3.9);assert s.phase is Phase.CALLING and s.wins==0
s.tick_call(.1,stays_near=False);assert s.phase is Phase.FIND_RADIO and s.wins==0
assert s.interact(Hit('radio'),'tower2');s.tick_call(1.,registered=False);assert s.phase is Phase.FIND_RADIO
assert s.interact(Hit('radio'),'tower2');s.tick_call(1.,alive=False);assert s.phase is Phase.FIND_NOTE and s.note_count==0
assert s.interact(Hit('note'),'cabin') and s.interact(Hit('radio'),'tow')
for _ in range(8):s.tick_call(.5)
assert s.phase is Phase.WON and s.wins==1
s.tick_call(10.);s.death();assert s.phase is Phase.WON and s.wins==1
assert not s.interact(Hit('radio'),'tow')
for cond in [(False,True,True),(True,False,True),(True,True,False)]:
    f=start(*cond);assert f.phase is Phase.FREE and not f.interact(Hit('note'),'cabin')
assert clue((0,0),(10000,0))==(0,(100,125))
assert clue((0,0),(0,10000))==(90,(100,125))
assert clue((0,0),(-10000,0))==(180,(100,125))
assert clue((0,0),(0,-10000))==(270,(100,125))
# Real existing landmark log evidence; tile rectangles yield honest bounds,
# NOT exact actual position/route. Actual AZ fixture reload/geometry, not walking.
rows=[]
for filename,seed in [('Ravenwood_AZ_FinalLandmark_20261226.log',314159),('Ravenwood_AZ_FinalLandmarkSeed2_20261226.log',271828)]:
    path=P/'Saved'/'Logs'/filename;text=path.read_text(encoding='utf-8',errors='replace')
    assert f'RAVENWOOD_LAYOUT seed={seed}' in text
    data={}
    for role in ('cabin','lookout'):
        mat=re.search(r'RAVENWOOD_LANDMARK_PLAN type='+role+r' installedAsset=1 tile=(-?\d+),(-?\d+) distanceM=([\d.]+) seated=(\d)',text)
        assert mat,role
        x,y,d,seated=mat.groups();data[role]={'tile':[int(x),int(y)],'radius_m':float(d),'seated':bool(int(seated))}
    assert 'RAVENWOOD_LANDMARK_RENDER type=Cabin mesh=1 boxes=10 rayHits=10 reloadStable=1' in text
    assert 'RAVENWOOD_LANDMARK_RENDER type=Lookout mesh=1 boxes=4 rayHits=4 reloadStable=1' in text
    c,t=data['cabin'],data['lookout'];delta=[abs(x-y)*24 for x,y in zip(c['tile'],t['tile'])]
    pair_lo=math.hypot(*(max(0,d-24) for d in delta))
    pair_hi=min(math.hypot(*(d+24 for d in delta)),c['radius_m']+t['radius_m']+.2)
    total=[c['radius_m']+pair_lo,c['radius_m']+pair_hi]
    time=[x/5 for x in total]
    rows.append({'seed':seed,'actual_source_log':filename,'log_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'landmarks':data,
                 'pair_distance_bound_m_from_tile_rectangles_and_radial_sum':[pair_lo,pair_hi],
                 'total_straight_distance_bound_m':total,'nominal_walk_time_bound_s':time,
                 'detour_1_6x_reference_s':[x*1.6+4 for x in time],
                 'actual_capsule_path_proven':False,'actual_landmark_reload_geometry_proven':True})
report={'reference_only_not_UE':True,'state_gate_tests':'PASS','static_bearing_tests':'PASS','seed_evidence':rows,
        'budget_reference':{'nominal_walk_m_s':5,'proposed_max_straight_m':450,'radio_wait_sec':4,
                            'default_panic_time_dark_sec':80/.55,'default_panic_time_working_light_sec':80/.45}}
(A/'BP_PortableModel_QA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('RAVEN_BP_REFERENCE_PASS',json.dumps(report,indent=2))

