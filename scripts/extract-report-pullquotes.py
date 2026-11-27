import pymupdf,json
from pathlib import Path
from PIL import Image,ImageDraw
p=Path('article-completion/pullquote-audit');sid='1XTQkC9AHmcbGJcuUJoy-UyduBflgs2Lq';doc=pymupdf.open(p/'sources'/(sid+'.pdf'));rows=[]
for i,page in enumerate(doc):
 for dr in page.get_drawings():
  fill=dr['fill'];rect=dr['rect']
  if not fill or abs(fill[0]-.8)>.01 or abs(fill[1]-.906)>.01 or rect.width>page.rect.width*.55:continue
  spans=[sp for b in page.get_text('dict')['blocks'] for l in b.get('lines',[]) for sp in l['spans'] if sp['color']==28864 and rect.contains(pymupdf.Point((sp['bbox'][0]+sp['bbox'][2])/2,(sp['bbox'][1]+sp['bbox'][3])/2))]
  if not spans:continue
  txt=' '.join(s['text'].strip() for s in spans);img=p/'pages'/f'green-full-{len(rows):02}.png';page.get_pixmap(matrix=pymupdf.Matrix(1.6,1.6),clip=rect+(-3,-3,3,3)).save(img)
  rows.append({'source':sid,'page':i+1,'side':'green callout','text':txt,'image':str(img),'index':400+len(rows),'batch':3,'evidence':'PDF coloured callout text; visual verification'})
(p/'green-quotes.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
for base in range(0,len(rows),12):
 can=Image.new('RGB',(1600,1800),'white');draw=ImageDraw.Draw(can)
 for k,r in enumerate(rows[base:base+12]):
  im=Image.open(r['image']);im.thumbnail((380,550));x=(k%4)*400;y=(k//4)*600;can.paste(im,(x,y+25));draw.text((x+5,y),f"{r['index']} page {r['page']}",fill='black')
 can.save(p/f'green-full-{base//12:02}.jpg')
print(len(rows))
