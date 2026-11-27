import json,shutil,hashlib,re
from pathlib import Path
from PIL import Image,ImageOps
import pillow_heif,pymupdf
pillow_heif.register_heif_opener();root=Path.cwd();out=root/'article-completion/r2-image-audit';stage=out/'upload/articles';rows=[];skip=[]
for mp in sorted((root/'article-images').glob('*/image-map.json')):
 for entry in json.loads(mp.read_text(encoding='utf8')):
  src=mp.parent/entry['file'];num=re.match(r'\d+',src.stem)[0];fmt=None
  if src.read_bytes()[:4]==b'%PDF':
   doc=pymupdf.open(src);assert len(doc)==1;pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(2,2));im=Image.frombytes('RGB',[pix.width,pix.height],pix.samples);fmt='PDF'
  else:im=Image.open(src);fmt=im.format
  if min(im.size)<32:skip.append({'article':mp.parent.name,'file':src.name,'reason':'1x1 embedded spacer, not article image'});continue
  ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','GIF':'.gif'}.get(fmt,'.png');dest=stage/mp.parent.name/(num+ext);dest.parent.mkdir(parents=True,exist_ok=True)
  if fmt in ['JPEG','PNG','WEBP','GIF']:shutil.copy2(src,dest)
  else:ImageOps.exif_transpose(im).convert('RGBA' if 'A' in im.getbands() else 'RGB').save(dest,format='PNG')
  with Image.open(dest) as check:check.verify()
  rows.append({'article':mp.parent.name,'localSource':str(src),'source':entry,'key':'articles/'+mp.parent.name+'/'+dest.name,'stagedFile':str(dest),'format':fmt,'converted':fmt not in ['JPEG','PNG','WEBP','GIF'],'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'bytes':dest.stat().st_size})
assert len({x['key'] for x in rows})==len(rows)
r={'images':len(rows),'articleFolders':len({r['article'] for r in rows}),'bytes':sum(r['bytes'] for r in rows),'conversions':sum(r['converted'] for r in rows),'excluded':skip,'files':rows,'status':'staged, not yet uploaded'};(out/'upload-manifest.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print({k:v for k,v in r.items() if k!='files'})
