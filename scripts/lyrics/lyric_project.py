if __name__ == "__main__":
    raise SystemExit("Historical experiment only. Use cover.py next JOB for the managed workflow.")
"""Build a separate SV2 lyric project from a one-group draft and a reviewed score."""
import copy,json,re,secrets,sys,uuid,wave
from pathlib import Path

def build(src,dest,score='phrases.txt',transform=None):
    job=src.parent.parent
    data=json.loads(src.read_bytes().rstrip(b'\0'))
    track,=data['tracks']
    group,=data['library']
    ref,=track['groups']
    if (ref['groupID']!=group['uuid'] or ref['blickOffset'] or ref['pitchOffset']
        or data['time']['tempo']!=[dict(position=0,bpm=120)]):
        raise ValueError('Expected draft with zero offsets at 120 BPM')
    template=group['notes'][0]
    notes=[]
    unit=14112000
    lines=(job/'03_analysis'/score).read_text(encoding='utf-8-sig').splitlines()
    for line in lines:
        *items,last=line.split()
        starts=[int(item.split(':')[0]) for item in items]+[int(last)]
        for item,a,b in zip(items,starts,starts[1:]):
            pitch,lyric=re.fullmatch(r'\d+:(\d+)(\D+)',item).groups()
            if b<=a or (notes and notes[-1]['onset']+notes[-1]['duration']>a*unit):
                raise ValueError(item)
            if lyric=='_':continue
            n=copy.deepcopy(template)
            n.update(uuid=secrets.token_hex(8),onset=a*unit,duration=(b-a)*unit,
                     pitch=int(pitch),lyrics=lyric,phonemes='')
            notes.append(n)
    group.update(name='Japanese lyrics',notes=notes)
    data['uuid']=str(uuid.uuid4())
    track['name']='HALO AI 2'
    for index,name in enumerate(('backing','reference'),1):
        path=(job/'02_stems'/(name+'.wav')).resolve()
        with wave.open(str(path)) as f:
            duration=f.getnframes()/f.getframerate()
        if notes[-1]['onset']+notes[-1]['duration']>duration*unit*100:
            raise ValueError('Audio shorter than score')
        t=copy.deepcopy(track)
        t.update(name=name,dispOrder=index,groups=[],renderEnabled=False)
        t['mixer'].update(mute=index==2,gainDecibel=-5.0 if index==1 else 0.0)
        uid=str(uuid.uuid4())
        t['mainGroup'].update(uuid=uid,notes=[])
        t['mainRef'].update(uuid=str(uuid.uuid4()),groupID=uid,isInstrumental=True,
            database=ref['database'],audio=dict(filename=str(path),duration=duration))
        data['tracks'].append(t)
    if transform:
        transform(data,job)
    with dest.open('x',encoding='utf8') as out:
        json.dump(data,out,ensure_ascii=False,separators=(',',':'))
    print(len(lines),len(notes),dest.name)

if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
