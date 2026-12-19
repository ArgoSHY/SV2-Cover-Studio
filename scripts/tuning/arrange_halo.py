"""Arrange a reviewed 120 BPM HALO performance into editable SV2 sections."""
import math, copy, uuid, json, sys, secrets
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import workflow
    workflow.guard_experiment(Path(__file__), sys.argv[1:])

U=1411200000
def uid(): return str(uuid.uuid4())
def arrange(src):
    d=json.loads(src.read_text(encoding='utf8').rstrip('\0'))
    master,=d['library']
    lead=d['tracks'][0]
    ref,=lead['groups']
    assert not ref['blickOffset'] and d['time']['tempo']==[{'position':0,'bpm':120}]
    d['uuid']=uid()
    d['library']=[]
    lead.update(name='Lead',groups=[],renderEnabled=True)
    def section(track,name,start,end,dub=0):
        g=copy.deepcopy(master)
        r=copy.deepcopy(ref)
        origin=round(start*U)
        g.update(name=name,uuid=uid())
        r.update(uuid=uid(),groupID=g['uuid'],blickOffset=origin+round(U*({-1:-.013,0:0,1:.019}[dub])),blickAbsoluteBegin=0,blickAbsoluteEnd=round((end-start)*U))
        r.update(blickAbsoluteBegin=r["blickOffset"],blickAbsoluteEnd=r["blickOffset"]+round((end-start)*U))
        notes=g['notes']=[n for n in g['notes'] if start<=n['onset']/U<end]
        for i,n in enumerate(notes):
            n['onset']-=origin
            if dub:
                n['uuid']=secrets.token_hex(8)
                for take in n['takes']['takes']:
                    take.update(seedTimbre=114+7*dub,seedDuration=35+4*dub)
        points=g['pitchControls']=[p for p in g['pitchControls'] if start<=p['pos']/U<end]
        before=[p['pitch'] for p in points]
        for i,p in enumerate(points):
            t=p['pos']/U
            p['pos']-=origin
            pitch=p['pitch']
            if 0<i<len(points)-1:
                avg=(before[i-1]+before[i+1])/2
                if abs(avg-pitch)<.9: pitch+=.24*(avg-pitch)
            if dub: pitch+=dub*(.062+.035*math.sin(3*t))
            p['pitch']=pitch
        curves={k:{} for k in ['loudness','breathiness','tension','pitchDelta','vibratoEnv']}
        def put(key,t,v):
            curves[key][max(0,round((t-start)*U))]=round(v,4)
        hook=start==43
        for i,n in enumerate(notes):
            a=start+n['onset']/U
            b=a+n['duration']/U
            prev=start+(notes[i-1]['onset']+notes[i-1]['duration'])/U if i else -1
            gap=start+notes[i+1]['onset']/U-b if i+1<len(notes) else 2
            energy=(.10 if a<60 else .16) if hook else (-.13 if a<26 or a>86 else -.065)
            breath=.018 if hook else (.14 if a<26 or a>86 else .085)
            level=(.38 if a<60 else .85) if hook else (-1.1 if a<26 or a>86 else -.4)
            if 17.3<a<18.1:level=-6
            for t in (a,b-.005):
                put('tension',t,energy-.06*abs(dub))
                put('breathiness',t,breath+.04*abs(dub))
                put('loudness',t,level)
                put('pitchDelta',t,0)
                put('vibratoEnv',t,.7)
            if a-prev>.15:
                put('loudness',a,level-.9)
                put('loudness',a+.06,level)
                put('pitchDelta',a,-12 if hook else -17)
                put('pitchDelta',a+.07,0)
            if gap>.09:
                fade=min(.14,(b-a)*.45)
                put('loudness',b-fade,level)
                put('loudness',b-.005,level-(1.6 if hook else 3.3))
                put('breathiness',b-fade,breath)
                put('breathiness',b-.005,breath+.095)
                put('pitchDelta',b-fade,0)
                put('pitchDelta',b-.005,-14 if hook else -23)
            if b-a>.32 and not n['lyrics'].endswith('cl'):
                for k in range(11):
                    f=k/10
                    put('pitchDelta',a+(b-a)*(.3+.56*f),9*math.sin(f*math.pi)*math.sin(2*math.pi*5.15*(b-a)*.56*f))
        for key,values in curves.items():
            g['parameters'][key]=dict(mode='linear',points=[v for pos,y in sorted(values.items()) for v in (pos,y)])
        d['library'].append(g)
        track['groups'].append(r)
    for name,start,end in [('Verse',0,43),('Chorus',43,80),('Outro',85,94.32)]:
        section(lead,name,start,end)
    for side,sign in [('Double L',-1),('Double R',1)]:
        t=copy.deepcopy(lead)
        t.update(name=side,groups=[])
        t['mainGroup']['uuid']=uid()
        t['mainRef'].update(uuid=uid(),groupID=t['mainGroup']['uuid'])
        t['mixer'].update(gainDecibel=-13,pan=sign*.68)
        section(t,side,43,80,sign)
        d['tracks'].insert(1 if sign<0 else 2,t)
    for i,t in enumerate(d['tracks']): t['dispOrder']=i
    out=src.parent.parent/'05_render'/'V5'
    out.mkdir(exist_ok=True)
    d['renderConfig'].update(destination=str(out.resolve()),filename='V5',bypassPan=True,bypassGain=True)
    with (src.parent/'HALO_05_mix.svp').open('x',encoding='utf8') as f: json.dump(d,f,ensure_ascii=False)

if __name__=='__main__': arrange(Path(sys.argv[1]))
