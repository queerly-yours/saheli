"""Restore verifiable source formatting; dry-run unless --apply is supplied.

Preserves manually changed articles, article wording, and existing image URLs.
Unresolved visual/source issues are recorded, never filled by guessed layouts.
"""
import argparse, collections, copy, hashlib, json, re, zipfile
from pathlib import Path
from lxml import etree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'article-completion'
DEST = ROOT / 'src/assets/content/article-content'
OUT = BASE / 'refinement'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def norm(t): return re.sub(r'\s+', '', t)
def text_of(p):
    return ''.join((e.text or '') if e.tag == W+'t' else '\n' if e.tag in (W+'br', W+'cr') else '\t' if e.tag == W+'tab' else '' for e in p.iter() if not any(a.tag == W+'del' for a in e.iterancestors())).strip()
def flag(p, key):
    e = p.find(W+key) if p is not None else None
    return e is not None and e.get(W+'val', '1') not in ('0','false','off')
def source_doc(path):
    with zipfile.ZipFile(path) as z:
        body = ET.fromstring(z.read('word/document.xml')).find(W+'body')
        numbering = ET.fromstring(z.read('word/numbering.xml')) if 'word/numbering.xml' in z.namelist() else None
    ps = list(body.iter(W+'p'))
    formats = {}
    if numbering is not None:
        abstracts = {a.get(W+'abstractNumId'): a for a in numbering.findall(W+'abstractNum')}
        for n in numbering.findall(W+'num'):
            aid=n.find(W+'abstractNumId'); a=abstracts.get(aid.get(W+'val')) if aid is not None else None
            if a is not None:
                for lvl in a.findall(W+'lvl'):
                    fmt=lvl.find(W+'numFmt')
                    if fmt is not None: formats[(n.get(W+'numId'),lvl.get(W+'ilvl'))]=fmt.get(W+'val')
    entries=[]
    for i,p in enumerate(ps):
        runs=[]
        for r in p.iter(W+'r'):
            if any(a.tag == W+'del' for a in r.iterancestors()): continue
            t=''.join((e.text or '') if e.tag==W+'t' else '\n' if e.tag in (W+'br',W+'cr') else '\t' if e.tag==W+'tab' else '' for e in r.iter())
            if not t: continue
            rp=r.find(W+'rPr'); cls=' '.join(c for c,b in [('fw-bold',flag(rp,'b')),('fs-italic',flag(rp,'i'))] if b)
            if runs and runs[-1]['class']==cls:runs[-1]['text']+=t
            else:runs.append({'text':t,'class':cls})
        pp=p.find(W+'pPr'); num=pp.find(W+'numPr') if pp is not None else None
        fmt=None
        if num is not None:
            nid=num.find(W+'numId'); il=num.find(W+'ilvl')
            if nid is not None:fmt=formats.get((nid.get(W+'val'),il.get(W+'val') if il is not None else '0'))
        entries.append({'index':i,'text':text_of(p),'runs':runs,'list':fmt,'element':p})
    indexes={p:i for i,p in enumerate(ps)}; tables=[]
    for table in body.iter(W+'tbl'):
        if any(a.tag==W+'tbl' for a in table.iterancestors()):continue
        # Avoid flattening merged or nested table semantics without visual review.
        complex_table=bool(table.findall('.//'+W+'gridSpan') or table.findall('.//'+W+'vMerge') or table.findall('.//'+W+'tbl'))
        rows=[]; paragraphs=[]
        for row in table.findall(W+'tr'):
            cells=[]
            for cell in row.findall(W+'tc'):
                cellps=list(cell.iter(W+'p')); paragraphs.extend(indexes[p] for p in cellps)
                cells.append('\n'.join(text_of(p) for p in cellps if text_of(p)))
            rows.append(cells)
        tables.append({'rows':rows,'paragraphs':paragraphs,'complex':complex_table})
    return entries,tables

def visible(sections,lang):
    def walk(s):
        if isinstance(s,str):return s
        if not isinstance(s,dict):return ''
        if s.get('type')=='imageCombo' or s.get('type')=='bannerImage':return ''
        c=s.get('content',{})
        if isinstance(c,dict) and isinstance(c.get(lang),str):return c[lang]
        if isinstance(c,dict) and isinstance(c.get(lang),list):return ''.join(walk(i) for i in c[lang])
        if s.get('type')=='table':return ''.join(''.join(r) for r in s['rows'][lang])
        it=s.get('items',{})
        if isinstance(it,dict):return ''.join(i.get('text','') for i in it.get(lang,[]))
        if isinstance(it,list):return ''.join(walk(i) for i in it)
        return ''
    return ''.join(walk(s) for s in sections)

def refine(sections,lang,source,tables,span,changes,issues):
    result=copy.deepcopy(sections)
    lo,hi=span; src=source[lo:hi]
    lookup=collections.defaultdict(list)
    for p in src:
        if p['text']:lookup[norm(p['text'])].append(p)
    # Rebuild simple source tables only when all cell paragraphs match a
    # contiguous sequence of current sections, without missing prose.
    for table in tables:
        ids=table['paragraphs']
        if not ids or min(ids)<lo or max(ids)>=hi:continue
        if table['complex']:
            issues.add('Merged/nested source table needs visual review');continue
        texts=[source[i]['text'] for i in ids if source[i]['text']]
        if len(texts)<4 or len(table['rows'])<2 or min(map(len,table['rows']))<2:continue
        for i in range(len(result)-len(texts)+1):
            group=result[i:i+len(texts)]
            if all(s.get('type') in ('paragraph','subHeading') and norm(s.get('content',{}).get(lang,''))==norm(t) for s,t in zip(group,texts)):
                result[i:i+len(texts)]=[{'type':'table','class':'article-source-table','rows':{lang:table['rows']}}]
                changes['source_tables']+=1;break
        else:issues.add('Source table could not be safely aligned')
    # Use exact source text matches; do not match by article position.
    for i,s in enumerate(result):
        t=s.get('content',{}).get(lang) if isinstance(s.get('content'),dict) else None
        if s.get('type')!='paragraph' or not isinstance(t,str):continue
        candidates=lookup.get(norm(t),[])
        if len(candidates)!=1:continue
        p=candidates[0];runs=p['runs']
        if p['list'] in ('bullet','decimal'):
            s['_sourceList']=p['list']
        if not runs or norm(''.join(r['text'] for r in runs))!=norm(t):continue
        if len(runs)==1 and runs[0]['class']:
            cls=' '.join(dict.fromkeys((s.get('class','')+' '+runs[0]['class']).split()))
            if cls!=s.get('class'):s['class']=cls;changes['source_emphasis']+=1
        elif any(r['class'] for r in runs) and not s.get('class'):
            if s.get('_sourceList'):continue
            # Whitespace-only runs are retained; no words are rewritten.
            result[i]={'type':'paragraphCombo','class':'','content':{lang:[{'type':'paragraph','class':r['class'],'content':{lang:r['text']}} for r in runs]}}
            changes['source_inline_emphasis']+=1
    # Consecutive explicit bullet markers or DOCX bullets become real lists.
    output=[];i=0
    while i<len(result):
        s=result[i];t=s.get('content',{}).get(lang,'') if isinstance(s.get('content'),dict) else ''
        bullet=isinstance(t,str) and bool(re.match(r'^\s*[•●▪]\s*\S',t))
        fmt=s.pop('_sourceList',None)
        if (bullet or fmt=='bullet') and s.get('type')=='paragraph':
            items=[]
            while i<len(result):
                item=result[i];value=item.get('content',{}).get(lang,'') if isinstance(item.get('content'),dict) else ''
                marked=isinstance(value,str) and bool(re.match(r'^\s*[•●▪]\s*\S',value))
                source_bullet=(fmt=='bullet' if not items else item.get('_sourceList')=='bullet')
                if item.get('type')!='paragraph' or not(marked or source_bullet):break
                item.pop('_sourceList',None)
                items.append({'type':'text','class':item.get('class',''),'text':re.sub(r'^\s*[•●▪]\s*','',value) if marked else value});i+=1
            output.append({'type':'list','style':'bullet','class':'','items':{lang:items}});changes['bullet_lists']+=1
        else:output.append(s);i+=1
    for s in output:s.pop('_sourceList',None)
    # Ignore only bullet glyphs/whitespace in this preservation check.
    clean=lambda value:re.sub(r'[\s•●▪]','',value)
    assert clean(visible(sections,lang))==clean(visible(output,lang)), 'Source text changed'
    return output

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    OUT.mkdir(exist_ok=True);(OUT/'backups').mkdir(exist_ok=True)
    previous={r['article']:r for r in read(OUT/'report.json').get('records',[])} if (OUT/'report.json').exists() else {}
    statuses={r['id']:r for r in read(BASE/'article-status.json')}
    en_matches=read(BASE/'english-matches.json')
    if (BASE/'reviewed-english-boundaries.json').exists():
        overrides=read(BASE/'reviewed-english-boundaries.json');replaced={r['article'] for r in overrides}
        en_matches=[r for r in en_matches if r['article'] not in replaced]+overrides
    documents={};records=[];totals=collections.Counter()
    for path in sorted(DEST.glob('Article*.json'),key=lambda p:int(re.search(r'\d+',p.name)[0])):
        if not re.fullmatch(r'Article\d+\.json',path.name):continue
        aid=int(re.search(r'\d+',path.name)[0]);data=read(path);original=copy.deepcopy(data);changes=collections.Counter();issues=set()
        snapshot=BASE/'applied-snapshots'/path.name
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        prior=previous.get(aid,{}).get('fileHash')
        protected=aid<=5 or (prior is not None and prior!=digest) or (prior is None and snapshot.exists() and read(snapshot)!=data)
        if protected:
            records.append({'article':aid,'status':'protected manual edits','changes':{},'review':[],'fileHash':digest});continue
        status=statuses.get(aid,{})
        for lang,key in [('en','sections'),('hi','hi')]:
            sections=data['sections'] if lang=='en' else data.get('sectionsByLanguage',{}).get('hi',[])
            source=[];tables=[];span=(0,0)
            if lang=='hi':
                match=re.search(r'/document/d/([^/]+)',status.get('hindiSource',''))
                if match:
                    doc=BASE/'hindi'/(match[1]+'.docx')
                    if doc.exists():
                        if str(doc) not in documents:documents[str(doc)]=source_doc(doc)
                        source,tables=documents[str(doc)];span=tuple(status.get('hindiParagraphRange') or (0,len(source)))
            else:
                cached=OUT/'english-sources'/path.name
                if cached.exists():
                    source=read(cached)['paragraphs'];span=(0,len(source))
                else:
                    matches=[m for m in en_matches if m['article']==aid and m.get('score',0)>=.82]
                    if matches:
                        m=max(matches,key=lambda m:m['score']);doc=BASE/'english-documents'/(m['document']+'.docx')
                        if doc.exists():
                            if str(doc) not in documents:documents[str(doc)]=source_doc(doc)
                            source,tables=documents[str(doc)];span=(m['start'],m['end'])
            if not source:issues.add(lang+': source run formatting unavailable')
            revised=refine(sections,lang,source,tables,span,changes,issues)
            if lang=='en':data['sections']=revised
            else:data['sectionsByLanguage']['hi']=revised
            texts=[s.get('content',{}).get(lang,'') for s in revised if isinstance(s.get('content'),dict)]
            if any(isinstance(t,str) and re.fullmatch(r'\s*[-–—]?\s*\d{1,3}\s*[-–—]?\s*',t) for t in texts):issues.add(lang+': numeric fragments require page/table review')
            if any(isinstance(t,str) and re.match(r'^(?:BOX\b|Box\s+\d|बॉक्स|बाक्स|INSERT|PHOTO CAPTION)',t) for t in texts):issues.add(lang+': inset/caption boundaries require visual review')
        # Existing bilingual authoring provides stronger placement evidence than
        # relative paragraph counts, which differ between language editions.
        en=original['sections'];hi=data['sectionsByLanguage']['hi']
        for i,section in enumerate(en):
            if section.get('type') not in ('imageCombo','bannerImage'):continue
            if any(s==section for s in hi):continue
            location=None
            if i==0:location=0
            elif i==len(en)-1:location=len(hi)
            else:
                prev=en[i-1].get('content',{});nxt=en[i+1].get('content',{})
                for anchor,offset in [(prev,1),(nxt,0)]:
                    t=anchor.get('hi') if isinstance(anchor,dict) else None
                    if not isinstance(t,str) or len(t.strip())<30:continue
                    matches=[j for j,s in enumerate(hi) if norm(visible([s],'hi'))==norm(t)]
                    if len(matches)==1:location=matches[0]+offset;break
            if location is not None:
                hi.insert(location,copy.deepcopy(section));changes['aligned_hindi_image_groups']+=1
        for box in en:
            if box.get('type')!='customYellowBox':continue
            texts=[visible([item],'hi') for item in box.get('items',[])]
            if not texts or any(not t.strip() for t in texts):continue
            for i in range(len(hi)-len(texts)+1):
                if all(norm(visible([s],'hi'))==norm(t) for s,t in zip(hi[i:i+len(texts)],texts)):
                    hi[i:i+len(texts)]=[{**{k:copy.deepcopy(v) for k,v in box.items() if k!='items'},'items':hi[i:i+len(texts)]}]
                    changes['aligned_hindi_boxes']+=1;break
        def images(v):
            if isinstance(v,list):return sum((images(x) for x in v),[])
            if not isinstance(v,dict):return []
            if v.get('type') in ('image','bannerImage','imageText'):return [v]
            return sum((images(x) for x in v.values()),[])
        en_images=images(data['sections']);hi_images=images(data['sectionsByLanguage']['hi'])
        folder=ROOT/'article-images'/path.stem
        staged=[p for p in folder.glob('*') if p.suffix.lower() in ('.jpg','.jpeg','.png','.heic','.webp')]
        if len(en_images)!=len(hi_images):issues.add('English/Hindi image placement needs source alignment')
        if staged and not en_images:issues.add('Staged images need source-based placement')
        if any(s.get('type')=='customYellowBox' for s in data['sections']) and not any(s.get('type')=='customYellowBox' for s in data['sectionsByLanguage']['hi']):issues.add('English/Hindi inset boundaries need source alignment')
        if changes:
            totals.update(changes)
            if args.apply:
                backup=OUT/'backups'/path.name
                if not backup.exists():backup.write_bytes(path.read_bytes())
                path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        records.append({'article':aid,'status':'refined' if changes else 'audited','changes':dict(changes),'review':sorted(issues),'fileHash':hashlib.sha256(path.read_bytes()).hexdigest()})
    report={'applied':args.apply,'articles':len(records),'protected':sum(r['status']=='protected manual edits' for r in records),'changed':sum(bool(r['changes']) for r in records),'changes':dict(totals),'needsReview':sum(bool(r['review']) for r in records),'records':records}
    (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k!='records'},indent=2))

if __name__=='__main__':main()
