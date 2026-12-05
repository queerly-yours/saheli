"""Apply individually reviewed differences from recovered Word masters."""
import json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'article-completion/editorial-review/full-proofreading'
rows=json.loads((OUT/'new-word-review.json').read_text(encoding='utf-8'))
log=json.loads((OUT/'applied-corrections.json').read_text(encoding='utf-8'))
rules={
 'Article48': [('The Bill contain no','The Bill contains no'),('Non- Delhi based','Non-Delhi-based'),('A.V.V.Ayyar','A.V.V. Ayyar')],
 'Article276': [('27 फरवरी 1667','27 फरवरी 1967'),('दोहराता है, को दोहराता है।','दोहराता है।'),("बनी 'झुग्गी",'बनी झुग्गी')],
 'Article410': [('1617','1917'),('1656','1956'),('1660','1960'),('(द्रावड़','(द्राविड़'),('शुरुआत हुई श्री ब्राह्मणवादी','शुरुआत हुई - ब्राह्मणवादी'),('की खिलाफत में उसने','की खिलाफत में - उसने')],
 'Article499': [('forms if disability like blindness','forms of disability such as blindness.')],
 'Article501': [('USangramU','Sangram'),('Uanti-trafficking billU','anti-trafficking bill'),('this, ‘ Kiran','this, ’ Kiran'),('ourselves. ‘ There','ourselves. ’ There')],
}
for article,pairs in rules.items():
 p=ROOT/f'src/assets/content/article-content/{article}.json'
 backup=OUT/'backups'/p.name
 if not backup.exists():shutil.copyfile(p,backup)
 d=json.loads(p.read_text(encoding='utf-8-sig'));changes=[]
 for row in rows:
  if row['article']!=article:continue
  u=row['unit']
  for path in u['paths']:
   parent=d
   for k in path[:-1]:parent=parent[k]
   before=parent[path[-1]];after=before
   for a,b in pairs:after=after.replace(a,b)
   if before!=after:
    parent[path[-1]]=after
    changes.append(dict(language=row['lang'],path=path,before=before,after=after,source=u['source'],locator=u['locator'],basis='Reviewed against newly recovered Word master'))
 if article=='Article499':
  for i,next_i,quote_i in [(112,113,111),(105,106,103)]:
   before=d['sections'][i]['content']['en']
   quote=d['sections'][quote_i]['content']['en']
   if quote not in before:continue
   after=before.replace(quote,'').rstrip()+' '+d['sections'][next_i]['content']['en']
   after=after.replace('stand up comedian','stand-up comedian')
   d['sections'][i]['content']['en']=after
   del d['sections'][next_i]
   u=next(r['unit'] for r in rows if r['article']==article and r['unit']['paths']==[['sections',i,'content','en']])
   changes.append(dict(language='en',path=['sections',i,'content','en'],before=before,after=after,source=u['source'],locator=u['locator'],basis='Rejoined sentence across paragraphs; removed embedded duplicate of retained pull quote'))
 if changes:
  p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
  record=next((r for r in log if r['article']==article),None)
  if record:record['changes'].extend(changes)
  else:log.append({'article':article,'changes':changes})
(OUT/'applied-corrections.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(sum(len(r['changes']) for r in log),'corrected fields;',len(log),'articles')
