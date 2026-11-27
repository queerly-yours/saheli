import json,copy,re,hashlib,importlib.util,sys,difflib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'article-completion/pullquote-audit';DEST=ROOT/'src/assets/content/article-content'
spec=importlib.util.spec_from_file_location('repair',ROOT/'scripts/repair-article-pullquotes.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def grams(t):
 w=re.findall(r'[a-z]{2,}',t.lower());return set(tuple(w[i:i+3]) for i in range(len(w)-2))
rows=m.read(OUT/'visual-quote-matches.json');pending={};reports=[]
for q in rows:
 if q['index'] in (52,314):continue # Page is not represented by a confidently matched workbook article.
 q['text']=q['text'].replace("women 's","women’s").replace('separate living floors','separate living floor')
 a=q.get('articleOverride',q['matches'][0]['article']);ids=[a]
 if q['index']==30:ids=[11,224]
 if q['index']==400:ids=[497]
 for aid in ids:
  path=DEST/f'Article{aid}.json'
  if aid not in pending:
   raw=path.read_bytes();pending[aid]={'path':path,'before':raw,'data':json.loads(raw),'changes':[]}
  d=pending[aid]['data'];seq=d['sections'];changes=pending[aid]['changes'];val=q['text'];ng=m.norm(val)
  existing=[n for n in m.walk(seq) if n.get('type')=='pullQuote' and (m.norm(m.visible(n,'en'))==ng or (aid==105 and m.norm(m.visible(n,'en'))=='gujratcontinuestosmoulder'))]
  if not existing:
   existing=[n for n in m.walk(seq) if n.get('type')=='pullQuote' and (difflib.SequenceMatcher(None,m.norm(m.visible(n,'en')),ng).ratio()>.92 or (len(m.norm(m.visible(n,'en')))>30 and ng.startswith(m.norm(m.visible(n,'en')))))]
   if existing and m.norm(m.visible(existing[0],'en'))!=ng:
    existing[0]['content']['en']=val;changes.append({'action':'completed source wording of existing quote','quote':q})
  if existing:
   if aid==105 and m.norm(m.visible(existing[0],'en'))!=ng:
    existing[0]['content']['en']=val;changes.append({'action':'corrected source spelling in existing quote','quote':q})
   continue
  hits=m.find_blocks(seq,ng,'en')
  if len(hits)==1:
   parent,start,end,loc=hits[0];old=parent[start:end]
   if any(n.get('type') in ('image','link') for x in old for n in m.walk(x)):raise ValueError('Rich quote needs manual handling')
   parent[start:end]=[{'type':'pullQuote','layout':'left','content':{'en':'\n'.join(m.visible(x,'en') for x in old)}}]
   changes.append({'action':'retagged standalone margin text','quote':q,'location':loc+'['+str(start)+']'})
  else:
   # PDF text extraction sometimes appended a standalone coloured callout to a body paragraph.
   embedded=[]
   if q.get('side')=='green callout':
    for i,x in enumerate(seq):
     c=x.get('content',{});t=c.get('en') if isinstance(c,dict) else None
     if x.get('type')!='paragraph' or not isinstance(t,str):continue
     pos=[j for j,ch in enumerate(t) if ch.isalnum()];nt=m.norm(t);at=nt.find(ng)
     if at>=0 and len(nt)>len(ng):embedded.append((i,t,pos[at],pos[at+len(ng)-1]+1))
   if len(embedded)==1:
    i,t,start,end=embedded[0];before=t[:start].strip();after=t[end:].strip();parts=[]
    if before and any(c.isalnum() for c in before):parts.append({'type':'paragraph','content':{'en':before}})
    parts.append({'type':'pullQuote','layout':'left','content':{'en':t[start:end]}})
    if after and any(c.isalnum() for c in after):parts.append({'type':'paragraph','content':{'en':after}})
    seq[i:i+1]=parts;changes.append({'action':'separated margin quote merged into body during extraction','quote':q,'location':f'sections[{i}]'})
    continue
   pg=OUT/'pdf-evidence'/q['source']/f"page-{q['page']:03}-page-native.ocr.json";pt=m.read(pg)['text'] if pg.exists() else '';pgs=grams(pt);qgs=grams(val)
   scores=[]
   for i,x in enumerate(seq):
    t=m.visible(x,'en');g=grams(t)
    if not g or x.get('type') in ('pullQuote','image','imageCombo','customYellowBox'):continue
    score=len(g&qgs)/max(1,len(qgs))*3+len(g&pgs)/max(1,len(g))
    scores.append((score,i))
   score,index=max(scores) if scores else (0,0)
   if score<.2:raise ValueError(f'No anchor {aid} {q}')
   seq.insert(index,{'type':'pullQuote','layout':'left','content':{'en':val}})
   changes.append({'action':'restored missing margin text','quote':q,'anchor':m.visible(seq[index+1],'en')[:160],'location':f'sections[{index}]'})
  d['sections']=m.unwrap_quote_boxes(seq)
stage=next((x.split('=',1)[1] for x in sys.argv if x.startswith('--stage=')),'1')
apply='--apply' in sys.argv
for aid,job in pending.items():
 if not job['changes']:continue
 if apply:
  path=job['path'];backup=OUT/('visual-backups' if stage=='1' else 'visual-backups-'+stage)/path.name;backup.parent.mkdir(exist_ok=True)
  if backup.exists():raise RuntimeError('Backup already exists; inspect before reapplying')
  if path.read_bytes()!=job['before']:raise RuntimeError('Article changed during review')
  backup.write_bytes(job['before']);path.write_text(json.dumps(job['data'],ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 reports.append({'article':aid,'changes':job['changes']})
report={'applied':apply,'articlesChanged':len(reports),'operations':sum(len(x['changes']) for x in reports),'articles':reports}
(OUT/(('visual-report' if apply else 'visual-preview')+('' if stage=='1' else '-'+stage)+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('APPLIED' if apply else 'PREVIEW',len(reports),report['operations'])
for x in reports:
 print(x['article'],[(v['action'],v['quote']['index'],v.get('anchor','')) for v in x['changes']])
