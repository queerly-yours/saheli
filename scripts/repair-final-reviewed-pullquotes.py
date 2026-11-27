import importlib.util,json
from pathlib import Path
spec=importlib.util.spec_from_file_location('m','scripts/repair-article-pullquotes.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
out=Path('article-completion/pullquote-audit');jobs={}
def job(a):
 if a not in jobs:
  p=Path(f'src/assets/content/article-content/Article{a}.json');jobs[a]={'path':p,'raw':p.read_bytes(),'data':m.read(p),'changes':[]}
 return jobs[a]
qs=m.read(out/'hindi-table-review.json')
for index in [11,13,14,28]:
 q=qs[index];j=job(q['article']);seq=j['data']['sectionsByLanguage']['hi'];p,a,b,loc=m.find_blocks(seq,m.norm(q['text']),'hi')[0];p[a:b]=[{'type':'pullQuote','layout':'left','content':{'hi':q['text']}}];j['data']['sectionsByLanguage']['hi']=m.unwrap_quote_boxes(seq);j['changes'].append({'action':'Hindi table callout corresponds to verified English margin text','quote':q})
j=job(163);j['data']['sections'][9]['type']='paragraph';j['data']['sections'][9].pop('layout',None);j['changes'].append({'action':'restored inline body quotation as paragraph','source':'1-0YGPZV0kemLg4WsphG5V021cyo1HMCu','page':64})
j=job(225)
for i,page in [(0,6),(24,9)]:
 j['data']['sections'][i]['type']='imageText';j['data']['sections'][i]['layout']='right';j['changes'].append({'action':'restored body text or poster text with its existing image, not a pull quote','section':i,'source':'1ss_McluSEexPtRAdCyjOxstzzYQKrKY3','page':page})
b=out/'final-review-backups';b.mkdir(exist_ok=True);rows=[]
for a,j in jobs.items():
 p=b/j['path'].name
 if p.exists():raise ValueError('backup exists')
 p.write_bytes(j['raw']);j['path'].write_text(json.dumps(j['data'],ensure_ascii=False,indent=2)+'\n',encoding='utf8');rows.append({'article':a,'changes':j['changes']})
r={'applied':True,'articlesChanged':len(rows),'operations':sum(len(x['changes']) for x in rows),'articles':rows};(out/'final-review-report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(r['articlesChanged'],r['operations'])
