"""Render several native SynthV take choices in one pass, then comp by note."""
import copy,json,sys,uuid,shutil
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import workflow
    workflow.guard_experiment(Path(__file__), sys.argv[1:])


def uid():
    return str(uuid.uuid4())

def load(job,name):
    return json.loads((job/'04_sv2'/name).read_bytes().rstrip(b'\0'))

def save(job,data,tag):
    dest=job/'05_render'/tag
    data['uuid']=uid()
    data['renderConfig'].update(destination=str(dest.resolve()),filename=tag)
    with (job/'04_sv2'/('HALO_'+tag+'.svp')).open('xb') as f:
        f.write(json.dumps(data,ensure_ascii=False).encode()+b'\0')
    dest.mkdir(exist_ok=False)

def variant(src,key):
    d=copy.deepcopy(src)
    for k,g in enumerate(d['library']):
        if k>=3 and key!='E':continue
        for i,n in enumerate(g['notes'],1):
            if n['lyrics'] in ('-','.cl'):continue
            bank=n['takes']
            prev=next(t for t in bank['takes'] if t['id']==bank['activeTakeId'])
            t=dict(prev,id=max(t['id'] for t in bank['takes'])+1,liked=False)
            step='ABCDE'.index(key)+2+k*9
            t['seedTimbre']+=step
            if key in 'CE':t['seedPitch']+=step
            if key=='B' or k>=3:t['seedDuration']+=step
            bank['takes'].append(t)
            bank['activeTakeId']=t['id']
        if key=='D':
            ref=d['tracks'][0]['groups'][k]['voice']['vocalModeParams']
            if k==1:
                ref['Pop_ex']['timbre']=54
                ref['Pop']['timbre']=31
            else:ref['Soft']['timbre']=75 if k==0 else 84
    return d

def batch(job):
    src=load(job,'HALO_07_Retakes.svp')
    batch=copy.deepcopy(src)
    batch['tracks']=[]
    batch['library']=[]
    for key in 'ABCDE':
        d=variant(src,key)
        save(job,d,'V7'+key)
        for k,t in enumerate(d['tracks'][:3 if key=='E' else 1]):
            t['name']=key+str(k)
            t['dispOrder']=len(batch['tracks'])
            t['mainRef']['uuid']=uid()
            t['mainGroup']['uuid']=t['mainRef']['groupID']=uid()
            for ref in t['groups']:
                g=next(g for g in d['library'] if g['uuid']==ref['groupID'])
                ref['uuid']=uid()
                ref['groupID']=g['uuid']=uid()
                for n in g['notes']:n['uuid']=uuid.uuid4().hex[:16]
                batch['library'].append(g)
            batch['tracks'].append(t)
    for t in src['tracks'][3:]:
        t['dispOrder']=len(batch['tracks'])
        batch['tracks'].append(t)
    save(job,batch,'Bank')

def distribute(job):
    root=job/'05_render'
    for key in 'ABCDE':
        tag='V7'+key
        for i,name in enumerate(['Lead','Double_L','Double_R']):
            source=root/'Bank'/('Bank_'+key+str(i)+'.wav') if not i or key=='E' else root/'V7'/('V7_'+name+'.wav')
            dest=root/tag/(tag+'_'+name+'.wav')
            if not dest.exists():shutil.copyfile(source,dest)

def comp(job):
    spec=json.loads((job/'04_sv2/V8.json').read_text(encoding='utf-8-sig'))
    choices={k:load(job,'HALO_V7'+k+'.svp') for k in 'ABCDE'}
    out=load(job,'HALO_07_Retakes.svp')
    for k,g in enumerate(out['library']):
        first=0
        for end,key in spec['phrases'][k]:
            assert first<end<=len(g['notes'])
            for i in range(first,end):
                bank=g['notes'][i]['takes']
                for letter,d in choices.items():
                    other=d['library'][k]['notes'][i]['takes']
                    take=next(t for t in other['takes'] if t['id']==other['activeTakeId'])
                    if take['id']<=max(t['id'] for t in other['takes'][:1]) or (k>=3 and letter!='E'):continue
                    if g['notes'][i]['lyrics'] in ('-','.cl'):continue
                    new=dict(take,id=bank['takes'][-1]['id']+1,liked=letter==key)
                    bank['takes'].append(new)
                    if letter==key:bank['activeTakeId']=new['id']
                if len(bank['takes'])>1:
                    bank.setdefault('scriptData',{})['synthv-agent-bridge.retakeIds']=[t['id'] for t in bank['takes'][1:]]
            first=end
        assert first==len(g['notes'])
    for k,key in enumerate(spec['voices']):
        out['tracks'][0]['groups'][k]['voice']=choices[key]['tracks'][0]['groups'][k]['voice']
    save(job,out,'V8')

if __name__=='__main__':
    {'batch':batch,'distribute':distribute,'comp':comp}[sys.argv[2]](Path(sys.argv[1]))
