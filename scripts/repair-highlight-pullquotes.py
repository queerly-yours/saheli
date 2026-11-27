"""Repair explicitly source-labelled pull quotes; keep uncertain prose for layout review."""
import copy, hashlib, importlib.util, json, re, sys, zipfile
from pathlib import Path
from lxml import etree as E

ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'article-completion';DEST=ROOT/'src/assets/content/article-content';OUT=BASE/'pullquote-audit/highlights'
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
LABEL=re.compile(r'^\s*(?:highlighted\s*text|text\s*highli(?:ghts?|ghted|gted))\s*(?:\(use as visual\))?\s*[:：;>\-]*\s*',re.I)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def norm(t):return ''.join(c.lower() for c in t if c.isalnum())
def text(p):return ''.join(t.text or '' for t in p.iter(W+'t')).strip()

def source_quotes(path):
    with zipfile.ZipFile(path) as z:root=E.fromstring(z.read('word/document.xml'))
    ps=list(root.iter(W+'p'));out=[]
    for i,p in enumerate(ps):
        value=text(p);match=LABEL.match(value)
        if not match:continue
        if path.stem=='1T17J8MCVjoCdL3IAamoq-wTY39GfTcHY' and i==57:continue # PDF page 3: comparison section heading, not a side quote.
        inline=value[match.end():].strip()
        if inline:out.append({'text':inline,'index':i,'end':i+1,'source':str(path),'evidence':'explicit highlighted-text source annotation'});continue
        start=next((j for j in range(i+1,len(ps)) if text(ps[j])),None)
        if start is None:continue
        cell=next((a for a in ps[start].iterancestors() if a.tag==W+'tc'),None)
        if cell is not None:
            indexes=[j for j in range(start,len(ps)) if any(a is cell for a in ps[j].iterancestors())]
            content=[text(ps[j]) for j in indexes if text(ps[j])]
            end=max(indexes)+1
        else:
            content=[text(ps[start])];end=start+1
            # Adjacent short slogan/attribution lines belong to the labelled quote.
            while end<len(ps) and text(ps[end]) and len(text(ps[end]))<180 and not LABEL.match(text(ps[end])):
                if path.stem.startswith('1SMURKLT') and end==378:break
                first=ps[start].find(W+'pPr');other=ps[end].find(W+'pPr')
                if len(content)>=4 or len(' '.join(content))>450:break
                if re.search(r'New Article|IMAGE CAPTION|PHOTO CAPTION|^BOX|^बॉक्स',text(ps[end]),re.I):break
                bold=ps[end].find('.//'+W+'b') is not None
                if not bold:break
                content.append(text(ps[end]));end+=1
        joined='\n'.join(content)
        if joined and len(joined)<1800:out.append({'text':joined,'index':start,'end':end,'source':str(path),'evidence':'explicit highlighted-text source annotation'})
    return out

def visible(x,lang,strip_label=False):
    if isinstance(x,list):return ''.join(visible(v,lang,strip_label) for v in x)
    if not isinstance(x,dict):return ''
    if x.get('type') in ('image','imageCombo','bannerImage'):return ''
    if x.get('type')=='list':return ''.join(i.get('text','')+visible(i.get('children',[]),lang) for i in x.get('items',{}).get(lang,[]))
    c=x.get('content',{})
    if isinstance(c,dict) and lang in c:return LABEL.sub('',c[lang]) if isinstance(c[lang],str) and strip_label else c[lang] if isinstance(c[lang],str) else visible(c[lang],lang,strip_label)
    if isinstance(x.get('items'),list):return visible(x['items'],lang,strip_label)
    return ''

def find_blocks(seq,target,lang,path='sections'):
    hits=[]
    for i,x in enumerate(seq):
        if x.get('type') in ('paragraph','paragraphCombo','subHeading','pullQuote'):
            if not norm(visible(x,lang,True)):continue
            combined=''
            for j in range(i,min(i+40,len(seq))):
                if seq[j].get('type') not in ('paragraph','paragraphCombo','subHeading','pullQuote'):break
                combined+=visible(seq[j],lang,True)
                if norm(combined)==target:hits.append((seq,i,j+1,path));break
                if len(norm(combined))>len(target):break
        if x.get('type')=='customYellowBox':
            # Retain box structure when other content is present.
            hits+=find_blocks(x.get('items',[]),target,lang,path+f'[{i}].items')
    return hits

def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from walk(v)
    elif isinstance(x,list):
        for v in x:yield from walk(v)

def apply_quote(seq,q,lang,changes,issues):
    hits=find_blocks(seq,norm(q['text']),lang)
    if len(hits)==2 and q['source'].endswith('1AVJsocKFlyIr1WDRFWxhYir5wqjuI21L.docx') and q['index']==131:
        hits=[hits[-1]] # Source repeats body excerpt as its separate highlighted callout.
    if len(hits)!=1:
        issues.append({'language':lang,'reason':'quote text absent or ambiguous in article','matches':len(hits),'quote':q});return
    parent,start,end,path=hits[0];old=parent[start:end]
    if start>0 and LABEL.match(visible(parent[start-1],lang)) and not norm(visible(parent[start-1],lang,True)):
        start-=1;old=parent[start:end]
    if len(old)==1 and old[0].get('type')=='pullQuote':return
    if any(x.get('type') in ('image','link') for n in old for x in walk(n)):
        issues.append({'language':lang,'reason':'quote contains rich content requiring manual preservation','quote':q});return
    value='\n'.join(visible(x,lang,True) for x in old)
    parent[start:end]=[{'type':'pullQuote','layout':'left','content':{lang:value}}]
    changes.append({'language':lang,'location':path+f'[{start}]','action':'source-annotated highlighted side text marked as pullQuote','text':value,'source':q})

def unwrap_quote_boxes(seq):
    result=[]
    for x in seq:
        if x.get('type')=='customYellowBox':
            x['items']=unwrap_quote_boxes(x.get('items',[]))
            if x['items'] and all(item.get('type')=='pullQuote' for item in x['items']):
                result.extend(x['items']);continue
        result.append(x)
    return result

def article6_visual_corrections(data,changes):
    seq=data['sections'];source='C:/Users/User/Downloads/SEPTEMBER DECEMBER 2005.pdf'
    for x in seq:
        value=visible(x,'en')
        if x.get('type')=='pullQuote' and value.startswith(('It was expected that','In many ways, the most was not made')):
            x['type']='paragraph';x.pop('layout',None)
            changes.append({'language':'en','action':'restored body paragraph incorrectly tagged as pullQuote','text':value,'source':{'source':source,'page':4,'evidence':'visually checked main text column'}})
    rules=[("Women share experiences, debate, review and analyse women’s health movement",'THE 10TH IWHM COMES TO DELHI',2),
           ('The focus was academic based rather than activist based','In many ways, the most was not made',4)]
    for value,anchor,page in rules:
        if any(norm(visible(x,'en'))==norm(value) for x in seq):continue
        index=next(i for i,x in enumerate(seq) if visible(x,'en').startswith(anchor))
        seq.insert(index,{'type':'pullQuote','layout':'left','content':{'en':value}})
        changes.append({'language':'en','action':'restored omitted margin quote','text':value,'source':{'source':source,'page':page,'evidence':'visually transcribed vertical margin text'}})

def main():
    apply='--apply' in sys.argv;OUT.mkdir(exist_ok=True)
    statuses={x['id']:x for x in read(BASE/'article-status.json')};manifest={x['id']:x for x in read(BASE/'manifest.json')}
    cache={};records=[];pending=[]
    for path in sorted(DEST.glob('Article*.json'),key=lambda p:int(re.search(r'\d+',p.name)[0])):
        if not re.fullmatch(r'Article\d+\.json',path.name):continue
        aid=int(re.search(r'\d+',path.name)[0]);before=read(path);data=copy.deepcopy(before);changes=[];issues=[];checked=[]
        for lang in ('en','hi'):
            candidates=[];st=statuses.get(aid,{})
            if lang=='hi':
                match=re.search(r'/d/([^/]+)',st.get('hindiSource',''));paths=[BASE/'hindi'/(match[1]+'.docx')] if match else []
            else:
                ids={m[1] for s in manifest.get(aid,{}).get('sources',[]) if (m:=re.search(r'/d/([^/]+)',s.get('url') or ''))}
                paths=[BASE/'english-documents'/(sid+'.docx') for sid in sorted(ids)]
            for p in paths:
                if not p.exists():continue
                if str(p) not in cache:cache[str(p)]=source_quotes(p)
                qs=cache[str(p)]
                if lang=='hi':
                    lo,hi=st.get('hindiParagraphRange',[0,999999]);qs=[q for q in qs if lo<=q['index']<hi]
                else:
                    # A newsletter includes many articles. Only exact standalone matches establish ownership.
                    seq=data['sections'];qs=[q for q in qs if find_blocks(seq,norm(q['text']),lang)]
                candidates+=qs;checked.append({'language':lang,'source':str(p),'labelledQuotesForArticle':len(qs)})
            seq=data['sections'] if lang=='en' else data.get('sectionsByLanguage',{}).get('hi',[])
            seen=set()
            for q in candidates:
                key=norm(q['text'])
                if key not in seen:apply_quote(seq,q,lang,changes,issues);seen.add(key)
            updated=unwrap_quote_boxes(seq)
            if lang=='en':data['sections']=updated
            else:data['sectionsByLanguage']['hi']=updated
            assert norm(visible(before['sections'] if lang=='en' else before.get('sectionsByLanguage',{}).get('hi',[]),lang,True))==norm(visible(updated,lang,True)),(aid,lang,'text changed')
        changed=data!=before
        if aid==6:
            article6_visual_corrections(data,changes)
            changed=data!=before
        if changed:pending.append((path,data,hashlib.sha256(path.read_bytes()).hexdigest()))
        records.append({'article':aid,'status':'changed' if changed else 'unchanged','changes':changes,'issues':issues,'checkedLabelSources':checked,'visualLayoutReview':'pending except separately recorded page checks'})
    if apply:
        (OUT/'backups').mkdir(exist_ok=True)
        for path,data,digest in pending:
            assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
            backup=OUT/'backups'/path.name;assert not backup.exists()
            backup.write_bytes(path.read_bytes());path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    else:
        (OUT/'proposed').mkdir(exist_ok=True)
        for path,data,digest in pending:(OUT/'proposed'/path.name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    summary={'articlesChecked':len(records),'articlesChanged':len(pending),'quotesRetagged':sum(len(r['changes']) for r in records),'unresolvedLabelMatches':sum(len(r['issues']) for r in records)}
    (OUT/('label-report.json' if apply else 'label-preview.json')).write_text(json.dumps({'applied':apply,'summary':summary,'articles':records},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(summary))

if __name__=='__main__':main()
