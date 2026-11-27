"""Check every workbook PDF/document link; distinguish access from verification."""
import concurrent.futures, json, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'article-completion/box-audit';items=json.loads((OUT/'sources.json').read_text(encoding='utf8'))
previous={x['id']:x for x in json.loads((OUT/'source-access.json').read_text(encoding='utf8'))} if (OUT/'source-access.json').exists() else {}
def check(item):
 if item['id'] in previous:return {**item,**{k:v for k,v in previous[item['id']].items() if k.startswith('access') or k=='layoutVerified'}}
 result={**item,'layoutVerified':False}
 try:
  req=urllib.request.Request(item['url'],headers={'User-Agent':'Mozilla/5.0'})
  with urllib.request.urlopen(req,timeout=15) as response:
   final=response.url;body=response.read(300000).decode('utf8',errors='replace')
  result['accessFinalUrl']=final
  if 'accounts.google.com' in final or ('ServiceLogin' in body and 'Sign in' in body and item['id'] not in body):result['access']='sign-in required for live link'
  elif 'You need access' in body or 'Request access' in body:result['access']='access request page'
  elif 'file you have requested does not exist' in body.lower():result['access']='file not found page'
  else:result['access']='viewer reachable; contents/layout not verified by this request'
 except Exception as e:result['access']='request failed: '+str(e)
 return result
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 results=[]
 for i,r in enumerate(pool.map(check,items),1):
  results.append(r)
  if i%50==0:print(f'Checked {i}/{len(items)} source links',flush=True)
(OUT/'source-access.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
from collections import Counter
print(json.dumps(dict(Counter(x['access'] for x in results)),indent=2))
