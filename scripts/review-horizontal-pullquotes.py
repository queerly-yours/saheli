import json,statistics
from pathlib import Path
from PIL import Image,ImageDraw
p=Path('article-completion/pullquote-audit');q=json.loads((p/'ocr-queue.json').read_text());rows=[]
for j in q:
 if j['side']!='page' or not Path(j['output']).exists():continue
 d=json.loads(Path(j['output']).read_text(encoding='utf-8-sig'));im=Image.open(j['image']);W,H=im.size
 hs=[w['height'] for l in d['lines'] for w in l['words'] if len(w['text'])>3];median=statistics.median(hs) if hs else 10
 ls=[]
 for l in d['lines']:
  ws=l['words']
  if not ws or len(l['text'])<6:continue
  x=min(w['x'] for w in ws);y=min(w['y'] for w in ws);right=max(w['x']+w['width'] for w in ws);ht=statistics.median(w['height'] for w in ws)
  if y<H*.17 or y>H*.90 or ht<median*1.3:continue
  if right-x<W*.4 and (right<W*.28 or x>W*.72 or (x>W*.25 and right<W*.75)):
   ls.append({'text':l['text'],'x':x,'y':y,'r':right,'h':ht})
 if len(ls)>=2:
  rows.append({**j,'lines':ls})
(p/'horizontal-candidates.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
for base in range(0,len(rows),8):
 can=Image.new('RGB',(1800,1800),'white');draw=ImageDraw.Draw(can)
 for k,r in enumerate(rows[base:base+8]):
  im=Image.open(r['image']);im.thumbnail((440,850));x=(k%4)*450;y=(k//4)*900
  can.paste(im,(x,y+30));draw.text((x+5,y+2),f"{base+k}: {r['source'][:9]} p{r['page']}",fill='black')
 can.save(p/f'horizontal-{base//8:02}.jpg')
print('Horizontal candidate pages',len(rows))
