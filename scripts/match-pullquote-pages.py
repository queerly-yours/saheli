import json,re,importlib.util
from pathlib import Path
from collections import Counter
p=Path('article-completion/pullquote-audit');root=Path.cwd();src={x['id']:x for x in json.loads((p/'pdf-sources.json').read_text())}
spec=importlib.util.spec_from_file_location('repair',root/'scripts/repair-article-pullquotes.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def words(t):return re.findall(r'[a-z]{2,}',t.lower())
def grams(t):
 w=words(t);return set(tuple(w[i:i+3]) for i in range(len(w)-2))
arts={int(re.search(r'\d+',f.name)[0]):json.loads(f.read_text(encoding='utf-8-sig')) for f in (root/'src/assets/content/article-content').glob('Article*.json') if re.fullmatch(r'Article\d+.json',f.name)}
texts={a:m.visible(d['sections'],'en') for a,d in arts.items()};ags={a:grams(t) for a,t in texts.items()}
rows=json.loads((p/'visual-quotes.json').read_text())
for q in rows:
 ids=src[q['source']]['articles'];pg=p/'pdf-evidence'/q['source']/f"page-{q['page']:03}-page-native.ocr.json";pt=json.loads(pg.read_text(encoding='utf-8-sig'))['text'] if pg.exists() else '';g=grams(pt);qg=grams(q['text']);scores=[]
 for a in ids:
  if a not in arts:continue
  overlap=len(g&ags[a]);qs=len(qg&ags[a])/max(1,len(qg));scores.append({'article':a,'pageMatches':overlap,'quoteScore':round(qs,3),'title':arts[a].get('title')})
 scores.sort(key=lambda x:x['quoteScore']*30+x['pageMatches'],reverse=True);q['matches']=scores[:3]
 print(q['index'],q['text'][:65],[(v['article'],v['pageMatches'],v['quoteScore']) for v in scores[:3]])
(p/'visual-quote-matches.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
