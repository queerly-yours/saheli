"""Cache workbook-linked PDFs and extract page/margin evidence for visual review."""
import concurrent.futures, json, re, shutil, sys, time
from pathlib import Path
import numpy as np
import pymupdf

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'article-completion/pullquote-audit';PDF=OUT/'sources';OCR=OUT/'pdf-evidence'
PDF.mkdir(exist_ok=True);OCR.mkdir(exist_ok=True)
def norm(t):return ''.join(c.lower() for c in t if c.isalnum())
def inventory():
    entries=json.loads((ROOT/'article-completion/box-audit/source-access.json').read_text(encoding='utf8'))
    downloads={norm(p.stem):p for p in Path('C:/Users/User/Downloads').glob('*.pdf')}
    rows=[]
    for s in entries:
        if not any(str(t).lower().endswith('.pdf') for t in s['titles']):continue
        target=PDF/(s['id']+'.pdf'); source=None
        if not target.exists():
            for p in s['localFiles']:
                if Path(p).is_file() and p.lower().endswith('.pdf'):source=Path(p);break
            if source is None:
                for t in s['titles']:
                    source=downloads.get(norm(Path(t).stem))
                    if source is not None:break
            if source is not None:shutil.copyfile(source,target)
        rows.append({'id':s['id'],'title':s['titles'][0],'url':s['url'],'articles':s['articles'],'path':str(target) if target.exists() else None})
    (OUT/'pdf-sources.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
    return rows

_engine=None
def horizontal_text(image,limit=30,min_height=8):
    boxes,_=_engine.auto_text_det(image)
    if boxes is None:return []
    chosen=[]
    for box in boxes:
        box=np.asarray(box);width=np.linalg.norm(box[1]-box[0]);height=np.linalg.norm(box[3]-box[0])
        if width>height*2.2 and height>=min_height:chosen.append(box)
    chosen=chosen[:limit]
    if not chosen:return []
    crops=_engine.get_crop_img_list(image,chosen);values,_=_engine.text_rec(crops)
    return [(box,value[0],value[1]) for box,value in zip(chosen,values)]

def scan_page(job):
    global _engine
    source,index=job;folder=OCR/source['id'];folder.mkdir(exist_ok=True);target=folder/f'page-{index+1:03}.json'
    if target.exists():return
    from rapidocr_onnxruntime import RapidOCR
    if _engine is None:_engine=RapidOCR(intra_op_num_threads=1,inter_op_num_threads=1)
    with pymupdf.open(source['path']) as doc:
        page=doc[index];scale=1100/page.rect.height
        pix=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
        page_image=folder/f'page-{index+1:03}.png';pix.save(page_image)
        image=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,pix.n)
        text=page.get_text().strip()
        if not text:
            result=horizontal_text(image[:int(image.shape[0]*.35)],limit=16,min_height=6)
            text='\n'.join(r[1] for r in result if r[2]>.6)
        margins=[]
        for side,x1,x2 in [('left',0,.24),('right',.76,1)]:
            clip=pymupdf.Rect(page.rect.width*x1,page.rect.height*.10,page.rect.width*x2,page.rect.height*.96)
            margin=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale).prerotate(90),clip=clip,alpha=False)
            arr=np.frombuffer(margin.samples,dtype=np.uint8).reshape(margin.height,margin.width,margin.n)
            result=horizontal_text(arr,limit=10,min_height=10)
            lines=[{'text':r[1],'confidence':round(float(r[2]),3),'box':np.array(r[0]).tolist()} for r in (result or []) if r[2]>.75 and len(re.findall('[A-Za-z]{2,}',r[1]))>=2]
            if sum(len(re.findall('[A-Za-z]{2,}',r['text'])) for r in lines)>=4:
                image_path=folder/f'page-{index+1:03}-{side}.png';margin.save(image_path)
                margins.append({'side':side,'lines':lines,'image':str(image_path),'status':'OCR candidate; requires visual review'})
        target.write_text(json.dumps({'source':source['id'],'page':index+1,'text':text,'image':str(page_image),'margins':margins},ensure_ascii=False,indent=2),encoding='utf8')

def main():
    rows=inventory();available=[r for r in rows if r['path']]
    print(f'Available PDF sources: {len(available)} / {len(rows)}',flush=True)
    if '--inventory-only' in sys.argv:return
    if '--render-only' in sys.argv:
        queue=[]
        for s in available:
            folder=OCR/s['id'];folder.mkdir(exist_ok=True)
            with pymupdf.open(s['path']) as doc:
                for index,page in enumerate(doc):
                    scale=1300/page.rect.height
                    for side,x1,x2 in [('page',0,1),('left',0,.24),('right',.76,1)]:
                        image=folder/f"page-{index+1:03}-{side}-{'native' if side!='right' else 'upright'}.png"
                        if not image.exists():
                            clip=page.rect if side=='page' else pymupdf.Rect(page.rect.width*x1,page.rect.height*.10,page.rect.width*x2,page.rect.height*.96)
                            page.get_pixmap(matrix=pymupdf.Matrix(scale,scale).prerotate(0 if side=='page' else (90 if side=='left' else -90)),clip=clip,alpha=False).save(image)
                        queue.append({'image':str(image),'output':str(image.with_suffix('.ocr.json')),'source':s['id'],'page':index+1,'side':side})
        (OUT/'ocr-queue.json').write_text(json.dumps(queue,ensure_ascii=False),encoding='utf8')
        print(f'Rendered / queued {len(queue)} page and margin images',flush=True)
        return
    jobs=[]
    for s in available:
        with pymupdf.open(s['path']) as doc:
            for i in range(len(doc)):
                if not (OCR/s['id']/f'page-{i+1:03}.json').exists():jobs.append((s,i))
    print(f'Pages pending OCR: {len(jobs)}',flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        for i,_ in enumerate(pool.map(scan_page,jobs)):
            if (i+1)%20==0:print(f'Scanned {i+1}/{len(jobs)} pages',flush=True)

if __name__=='__main__':main()
