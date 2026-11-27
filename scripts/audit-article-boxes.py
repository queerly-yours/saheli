"""Source-backed box audit. Converts only exact, bounded source matches."""
import collections, concurrent.futures, copy, csv, hashlib, json, re, sys, urllib.request, zipfile
from pathlib import Path
from lxml import etree as E
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'article-completion';OUT=BASE/'box-audit';DEST=ROOT/'src/assets/content/article-content'
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
OUT.mkdir(exist_ok=True);(OUT/'backups').mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def norm(s):return re.sub(r'\s+','',s)
def ptext(p):return ''.join(x.text or '' for x in p.iter(W+'t') if not any(a.tag==W+'del' for a in x.iterancestors())).strip()
def text(s,lang):
 if isinstance(s,str):return s
 if not isinstance(s,dict):return ''
 c=s.get('content',{})
 if isinstance(c,dict):
  v=c.get(lang)
  if isinstance(v,str):return v
  if isinstance(v,list):return ''.join(text(x,lang) for x in v)
 items=s.get('items',{})
 if isinstance(items,list):return ''.join(text(x,lang) for x in items)
 if isinstance(items,dict):return ''.join(x.get('text','') for x in items.get(lang,[]))
 if s.get('type')=='table':return ''.join(''.join(r) for r in s['rows'].get(lang,[]))
 return ''
def document(path):
 root=E.fromstring(zipfile.ZipFile(path).read('word/document.xml'));body=root.find(W+'body');ps=list(body.iter(W+'p'));indexes={p:i for i,p in enumerate(ps)};groups=[]
 for t in body.iter(W+'tbl'):
  cells=t.findall('./'+W+'tr/'+W+'tc')
  if len(cells)!=1 or t.findall('.//'+W+'tbl'):continue
  ids=[indexes[p] for p in t.iter(W+'p')]
  marked=any(re.match(r'^(?:BOX|Box|बॉक्स|बाक्स)\b',ptext(ps[i])) for i in ids)
  borders=t.findall('.//'+W+'tblBorders/*')+t.findall('.//'+W+'tcBorders/*')
  sides={E.QName(b).localname for b in borders if b.get(W+'val') not in (None,'nil','none','0')}
  bordered={'top','bottom'}.issubset(sides) and bool(sides & {'left','start'}) and bool(sides & {'right','end'})
  if marked or bordered:groups.append({'start':min(ids),'end':max(ids)+1,'reason':'single-cell source box with border/box marker'})
 for box in body.iter(W+'txbxContent'):
  ids=[indexes[p] for p in box.iter(W+'p') if p in indexes]
  if ids:groups.append({'start':min(ids),'end':max(ids)+1,'reason':'source text box'})
 # Explicitly delimited editorial box ranges are evidence, not commands.
 start=None
 for i,p in enumerate(ps):
  t=ptext(p)
  if re.fullmatch(r'\s*BOX\s+(?:START|BEGINS?)\s*[:.-]?\s*',t,re.I):start=i
  elif start is not None and re.fullmatch(r'\s*BOX\s+(?:END|ENDS?)\s*[:.-]?\s*',t,re.I):groups.append({'start':start,'end':i+1,'reason':'explicit source Box start / Box end markers'});start=None
 return ps,sorted(groups,key=lambda g:(g['start'],-(g['end']-g['start'])))

def links_inventory():
 links={}
 for article in read(BASE/'manifest.json'):
  for cell in article['sources']:
   url=cell.get('url') or '';m=re.search(r'https://(?:drive\.google\.com/file|docs\.google\.com/document)/d/([^/]+)',url)
   if not m:continue
   item=links.setdefault(m[1],{'id':m[1],'url':url,'titles':[],'articles':[],'localFiles':[]})
   if str(cell.get('value','')) not in item['titles']:item['titles'].append(str(cell.get('value','')))
   if article['id'] not in item['articles']:item['articles'].append(article['id'])
 roots=[BASE/'hindi',BASE/'english-documents',BASE/'pdf',Path('C:/Users/User/Downloads')]
 for item in links.values():
  for root in roots:
   for p in root.glob('*'):
    if p.suffix.lower() not in ('.pdf','.docx'):continue
    if p.stem==item['id'] or p.name in item['titles']:
     try:
      magic=p.read_bytes()[:5]
      if (p.suffix=='.pdf' and magic==b'%PDF-') or (p.suffix=='.docx' and magic[:2]==b'PK'):item['localFiles'].append(str(p.resolve()))
     except OSError:pass
  item['availability']='local source available' if item['localFiles'] else 'not locally available'
 return list(links.values())

def run():
 apply='--apply' in sys.argv
 statuses={x['id']:x for x in read(BASE/'article-status.json')};cache={};conversions=[];report=[]
 en_matches=read(BASE/'english-matches.json')
 overrides=read(BASE/'reviewed-english-boundaries.json');replaced={m['article'] for m in overrides};en_matches=[m for m in en_matches if m['article'] not in replaced]+overrides
 for p in sorted(DEST.glob('Article*.json'),key=lambda p:int(re.search(r'\d+',p.name)[0])):
  if not re.fullmatch(r'Article\d+\.json',p.name):continue
  aid=int(re.search(r'\d+',p.name)[0]);d=read(p);original=copy.deepcopy(d);notes=[];bounds=[]
  # Canonicalize known box type spellings, never paragraph labels alone.
  def canonical(v):
   if isinstance(v,list):
    for x in v:canonical(x)
   elif isinstance(v,dict):
    if re.sub(r'[-_\s]','',str(v.get('type',''))).lower()=='customyellowbox':v['type']='customYellowBox'
    for x in v.values():canonical(x)
  canonical(d)
  r=statuses.get(aid,{})
  for lang in ['en','hi']:
   sections=d['sections'] if lang=='en' else d.get('sectionsByLanguage',{}).get('hi',[])
   url=r.get('hindiSource' if lang=='hi' else 'englishSource','');m=re.search(r'/d/([^/]+)',url);doc=None;span=r.get('hindiParagraphRange') if lang=='hi' else None
   if m:
    candidate=BASE/('hindi' if lang=='hi' else 'english-documents')/(m[1]+'.docx')
    if candidate.exists():doc=candidate
   if lang=='en':
    matches=[m for m in en_matches if m['article']==aid and m.get('score',0)>=.82 and (m.get('singleArticleDocument') or (m.get('runnerUp') is not None and m['score']-m['runnerUp']>=.15))]
    if matches:
     match=max(matches,key=lambda m:m['score']);candidate=BASE/'english-documents'/(match['document']+'.docx')
     if candidate.exists():doc=candidate;span=[match['start'],match['end']]
   if doc:
    if str(doc) not in cache:cache[str(doc)]=document(doc)
    ps,groups=cache[str(doc)]
    if not span:span=[0,len(ps)]
    for group in groups:
     lo,hi=group['start'],group['end']
     if lo<span[0] or hi>span[1]:continue
     source=[ptext(ps[i]) for i in range(lo,hi) if ptext(ps[i])]
     wanted=norm(''.join(source))
     # Previously removed placement-only labels do not count as missing prose.
     filtered=[t for t in source if not re.fullmatch(r'(?:BOX\s+(?:START|END|BEGINS?|ENDS?)|BOX|बॉक्स|बाक्स)\s*[:.-]?',t,re.I)]
     options={wanted,norm(''.join(filtered))};options.discard('')
     if not options:continue
     matches=[]
     for start in range(len(sections)):
      combined=''
      for end in range(start,len(sections)):
       combined+=norm(text(sections[end],lang))
       if combined in options:matches.append((start,end+1));break
       if len(combined)>max(map(len,options)):break
     if len(matches)!=1:
      bounds.append({'language':lang,'source':str(doc),'paragraphs':[lo,hi],'evidence':group['reason'],'result':'ambiguous or unmatched','preview':source[:2]});continue
     start,end=matches[0]
     if end==start+1 and sections[start].get('type')=='customYellowBox':continue
     if any(s.get('type')=='customYellowBox' for s in sections[start:end]):continue
     supported={'paragraph','paragraphCombo','subHeading','imageCombo','bannerImage','list'}
     if any(s.get('type') not in supported or (s.get('type')=='list' and s.get('style')!='bullet') for s in sections[start:end]):
      bounds.append({'language':lang,'source':str(doc),'paragraphs':[lo,hi],'evidence':group['reason'],'result':'box contains a section requiring renderer review','preview':source[:2]});continue
     change={'article':aid,'language':lang,'source':str(doc),'paragraphs':[lo,hi],'evidence':group['reason'],'sectionRangeBefore':[start,end],'preview':source[:2]}
     conversions.append(change);bounds.append({**change,'result':'converted'})
     sections[start:end]=[{'type':'customYellowBox','items':sections[start:end]}]
   def scan(items,inbox=False):
    for s in items:
     if s.get('type')=='customYellowBox':
      scan(s.get('items',[]),True);continue
     t=text(s,lang).strip()
     if not inbox and re.match(r'^(?:BOX(?:\s|:|$)|बॉक्स|बाक्स)',t,re.I):notes.append(lang+': unresolved box marker: '+t[:100])
   scan(sections)
   if norm(''.join(text(s,lang) for s in sections))!=norm(''.join(text(s,lang) for s in (original['sections'] if lang=='en' else original.get('sectionsByLanguage',{}).get('hi',[])))):raise ValueError(f'Text changed: {p.name} {lang}')
  changed=d!=original
  if changed and apply:
   backup=OUT/'backups'/p.name
   if not backup.exists():backup.write_bytes(p.read_bytes())
   p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
  report.append({'article':aid,'changed':changed,'existingBoxesEn':sum(s.get('type')=='customYellowBox' for s in original['sections']),'existingBoxesHi':sum(s.get('type')=='customYellowBox' for s in original.get('sectionsByLanguage',{}).get('hi',[])),'boxEvidence':bounds,'unresolvedMarkers':notes})
 inventory=links_inventory();(OUT/'sources.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding='utf8')
 (OUT/'audit.json').write_text(json.dumps({'applied':apply,'articles':report,'conversions':conversions},ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps({'articles':len(report),'changed':sum(r['changed'] for r in report),'boxesConverted':len(conversions),'unresolvedMarkerArticles':sum(bool(r['unresolvedMarkers']) for r in report),'sources':len(inventory),'localSources':sum(bool(s['localFiles']) for s in inventory)},indent=2))

if __name__=='__main__':run()
