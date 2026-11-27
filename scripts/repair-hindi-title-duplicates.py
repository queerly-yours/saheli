"""Remove reviewed Hindi opening-title duplicates, preserving other article content."""
import json,copy,re,unicodedata,difflib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'article-completion/hindi-title-audit';DEST=ROOT/'src/assets/content/article-content'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def norm(t):return ''.join(c for c in unicodedata.normalize('NFC',t) if unicodedata.category(c)[0] in 'LMN' and c not in 'ः़').lower()
def text(n):
 c=n.get('content',{});v=c.get('hi','') if isinstance(c,dict) else ''
 return v if isinstance(v,str) else ''.join(text(x) for x in v)
rows=read(OUT/'preview.json');report=[];pending=[]
for row in rows:
 path=DEST/(row['article']+'.json');raw=path.read_bytes();before=json.loads(raw);d=copy.deepcopy(before);seq=d['sectionsByLanguage']['hi'];remove=set(row['remove']);ops=[]
 # Additional reviewed duplicates represented as plain/rich paragraphs, or following a source dateline.
 extras={'Article133':[0],'Article229':[0],'Article267':[0],'Article271':[0],'Article389':[0],'Article423':[0],'Article425':[0],'Article439':[0],'Article440':[0],'Article466':[0],'Article471':[0],'Article491':[0],'Article498':[1],'Article513':[2],'Article8':[2]}
 remove.update(extras.get(row['article'],[]))
 for i in sorted(remove):ops.append({'location':f'sectionsByLanguage.hi[{i}]','removed':seq[i],'reason':'Opening title/subtitle repeats metadata displayed by article header'})
 # Only remove matched heading children from opening boxes; retain all other box contents.
 if row['article'] in ['Article106','Article208','Article352','Article353','Article354']:
  box=seq[0];targets=[norm(row['title']),norm(row['subtitle'])];keep=[]
  for j,item in enumerate(box['items']):
   t=norm(text(item));match=item.get('type')=='subHeading' and any(v and difflib.SequenceMatcher(None,t,v,autojunk=False).ratio()>=.82 for v in targets)
   if match:ops.append({'location':f'sectionsByLanguage.hi[0].items[{j}]','removed':item,'reason':'Opening boxed title/subtitle repeats article header'})
   else:keep.append(item)
  box['items']=keep
  if not keep:remove.add(0)
 d['sectionsByLanguage']['hi']=[v for i,v in enumerate(seq) if i not in remove]
 if ops:
  # All non-Hindi data must remain byte-equivalent after parsing.
  other=copy.deepcopy(d);other['sectionsByLanguage']['hi']=before['sectionsByLanguage']['hi'];assert other==before
  pending.append((path,raw,d));report.append({'article':row['article'],'changes':ops})
backup=OUT/'backups';backup.mkdir(exist_ok=True)
for path,raw,d in pending:
 assert path.read_bytes()==raw
 assert not (backup/path.name).exists(), 'Backup exists; do not reapply'
for path,raw,d in pending:
 (backup/path.name).write_bytes(raw);path.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
r={'articlesChecked':len(rows),'articlesChanged':len(report),'removedBlocks':sum(len(x['changes']) for x in report),'unchanged':[r['article'] for r in rows if r['article'] not in {a['article'] for a in report}],'articles':report};(OUT/'report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print({k:v for k,v in r.items() if k!='articles'})
