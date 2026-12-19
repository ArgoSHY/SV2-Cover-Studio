"""Review a Japanese LRC against a zero-offset SV2 Voice-to-MIDI group at 120 BPM."""
import json,re,sys,uuid,copy
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import workflow
    workflow.guard_experiment(Path(__file__), sys.argv[1:])

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/ja'))
from sudachipy import dictionary

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig').rstrip(chr(0)))

def kana(text,tokenizer,settings):
    sounds=[]
    for t in tokenizer.tokenize(settings.get('substitutions',{}).get(text,text)):
        word=t.surface()
        k=settings.get('readings',{}).get(word,t.reading_form())
        if t.part_of_speech()[0]=='助詞':
            k={'は':'ワ','を':'オ','へ':'エ'}.get(word,k)
        k=re.sub('([オコゴソゾトドノホボポモヨロョ])ウ',r'\1オ',k)
        sounds.extend(chr(ord(c)-96) if 'ァ'<=c<='ヶ' else c for c in k)
    return re.findall('[ぁ-ゖー][ゃゅょぁぃぅぇぉ]?',''.join(sounds))

def run(src,lrc,output):
    analysis=src.parent.parent/'03_analysis'
    config=read(analysis/'ja.json') if (analysis/'ja.json').exists() else {}
    data=read(src)
    g,=data['library']
    ref,=data['tracks'][0]['groups']
    assert not ref['blickOffset'] and data['time']['tempo']==[dict(position=0,bpm=120)]
    tok=dictionary.Dictionary().tokenizer()
    rows=[]
    for line in lrc.read_text(encoding='utf-8-sig').splitlines():
        match=re.fullmatch(r'\[(\d+):(\d+(?:\.\d+)?)\](.+)',line)
        if not match:continue
        m,s,text=match.groups()
        reading=kana(text,tok,config)
        target=config.get('phrases',{}).get(str(len(rows)+1))
        rows.append(dict(start=int(m)*60+float(s),text=text,kana=reading,
                         target=target.replace('_','~').split() if target else reading,notes=[]))
    if not rows:raise ValueError('No timestamped lines')
    for i,n in enumerate(g['notes']):
        onset=n['onset']/1411200000
        if any(a<=onset<b for a,b in config.get('exclude',[])):continue
        units=[n]
        if i in config.get('split',[]):
            extra=copy.deepcopy(n)
            first=round(n['duration']*.55)
            extra.update(onset=n['onset']+first,duration=n['duration']-first,uuid=uuid.uuid4().hex[:16])
            n['duration']=first
            units.append(extra)
        row=next(r for r in reversed(rows) if r['start']<=onset+.05)
        row['notes'].extend(units)
    out=[]
    for i,r in enumerate(rows,1):
        r['target']=[x.replace('~',' ') for x in r['target']]
        group=r.pop('notes')
        r['native']=[n['lyrics'] for n in group]
        r['ok']=len(group)==len(r['target'])
        print(i,len(group),''.join(r['target']),'' if r['ok'] else 'CHECK')
        for n,k in zip(group,r['target']):
            n.update(lyrics=k,phonemes='')
            out.append(n)
    (analysis/'ja_review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
    if not all(r['ok'] for r in rows):raise SystemExit('Resolve line lengths first')
    g.update(notes=out,name='Japanese reviewed')
    data['uuid']=str(uuid.uuid4())
    data['renderConfig']['filename']=output.stem
    with output.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
