import importlib.util,json
from pathlib import Path
spec=importlib.util.spec_from_file_location('m','scripts/repair-article-pullquotes.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
out=Path('article-completion/pullquote-audit');jobs={};quotes=m.read(out/'hindi-green-quotes.json')
quotes.append({'article':269,'text':'विषम लैंगिकता सामान्य नहीं है, यह बस आम है','paragraph':None})
for q in quotes:
 aid=q['article'];path=Path(f'src/assets/content/article-content/Article{aid}.json')
 if aid not in jobs:jobs[aid]={'data':m.read(path),'raw':path.read_bytes(),'path':path,'changes':[]}
 j=jobs[aid];seq=j['data']['sectionsByLanguage']['hi'];hits=m.find_blocks(seq,m.norm(q['text']),'hi')
 if len(hits)!=1:raise ValueError((aid,len(hits)))
 parent,start,end,loc=hits[0]
 if end-start==1 and parent[start].get('type')=='pullQuote':continue
 parent[start:end]=[{'type':'pullQuote','layout':'left','content':{'hi':q['text']}}]
 j['changes'].append({'action':'retagged Hindi callout matching verified English source panel','quote':q})
 j['data']['sectionsByLanguage']['hi']=m.unwrap_quote_boxes(seq)
b=out/'hindi-panel-backups';b.mkdir(exist_ok=True);report=[]
for aid,j in jobs.items():
 if not j['changes']:continue
 dest=b/j['path'].name
 if dest.exists():raise ValueError('existing backup')
 assert j['path'].read_bytes()==j['raw']
 dest.write_bytes(j['raw']);j['path'].write_text(json.dumps(j['data'],ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 report.append({'article':aid,'changes':j['changes']})
r={'applied':True,'articlesChanged':len(report),'operations':sum(len(x['changes']) for x in report),'articles':report};(out/'hindi-panel-report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(r['articlesChanged'],r['operations'])
