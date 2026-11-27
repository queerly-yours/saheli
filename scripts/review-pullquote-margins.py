import json,re
from pathlib import Path
from PIL import Image,ImageDraw
p=Path('article-completion/pullquote-audit');q=json.loads((p/'ocr-queue.json').read_text());rows=[]
for j in q:
 if j['side']=='page' or not Path(j['output']).exists():continue
 d=json.loads(Path(j['output']).read_text(encoding='utf-8-sig')); lines=[]
 for l in d['lines']:
  w=l['words'];good=[x for x in w if x['width']>x['height']*1.3 and len(x['text'])>2]
  if len(good)>=3 and len(good)>=len(w)*.5:lines.append(l['text'])
 if lines:rows.append({**j,'text':' | '.join(lines)})
previous=json.loads((p/'margin-review-batch1.json').read_text())+json.loads((p/'margin-review-batch2.json').read_text());seen={(x['source'],x['page'],x['side']) for x in previous}
rows=[x for x in rows if (x['source'],x['page'],x['side']) not in seen]
(p/'margin-candidates.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
for base in range(0,len(rows),10):
 canvas=Image.new('RGB',(1200,1800),'white');draw=ImageDraw.Draw(canvas)
 for k,r in enumerate(rows[base:base+10]):
  im=Image.open(r['image']);im.thumbnail((1180,150));y=k*180
  draw.text((10,y+2),f"{base+k}  {r['source']}  PDF page {r['page']}  {r['side']}",fill='black');canvas.paste(im,(10,y+22))
 canvas.save(p/f'margins-next-{base//10:02}.jpg')
print(len(rows),'candidates')
