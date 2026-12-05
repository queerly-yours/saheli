"""Build a source-linked, paragraph-level proofreading comparison. No blind edits."""
import collections
import difflib
import json
import re
import unicodedata
import zipfile
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from rapidfuzz import fuzz, process
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'article-completion/editorial-review/full-proofreading'
OUT.mkdir(parents=True, exist_ok=True)
NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
queue = json.loads((ROOT/'article-completion/editorial-review/december-feedback/proofreading-queue.json').read_text())
catalogue_text = (ROOT/'src/app/utils/all-articles-summary.ts').read_text(encoding='utf-8')
catalogue = {r['id']:r for r in json.loads(catalogue_text.split('export const articlesSummary: articleList[] = ',1)[1].strip().rstrip(';'))}


def norm(s):
    return ''.join(c.casefold() for c in s if unicodedata.category(c)[0] in 'LNM')


def clean(s):
    return re.sub(r'\s+', ' ', s.replace('\u00ad', '')).strip()


def editorial_equivalent(s):
    s=unicodedata.normalize('NFKC',clean(s)).casefold()
    s=s.translate(str.maketrans({'‘':"'",'’':"'",'“':'"','”':'"','–':'-','—':'-'}))
    return re.sub(r'^[•●\uf0b7]\s*','',s)


def source_id(url):
    m = re.search(r'(?:/d/|[?&]id=)([^/&?]+)', url)
    return m.group(1) if m else None


cache = {}
def source_paragraphs(sid, kind):
    key = (sid, kind)
    if key in cache:
        return cache[key]
    if kind=='pdf' and sid=='18QZphZii3wBcoyrGDCpoq7fkNVkGk7al':
        # Workbook also links the searchable edition of this same 120-page scan.
        # Page count and a rendered page were checked against the original scan.
        result=source_paragraphs('1QEDjIjVYCPMnOfMfgRVOn8ti6v6KqLiy','pdf')
        cache[key]=result
        return result
    paras = []
    if kind == 'word':
        candidates = [ROOT/'article-completion'/folder/(sid+'.docx') for folder in ('english-documents','hindi')]
        candidates.append(OUT/'sources'/(sid+'.docx'))
        path = next((p for p in candidates if p.exists()), None)
        if path:
            try:
                with zipfile.ZipFile(path) as z:
                    xml = ET.fromstring(z.read('word/document.xml'))
                    for i, p in enumerate(xml.findall('.//w:p', NS)):
                        # Ignore tracked deletions, retain inserted and hyperlink text.
                        value = clean(''.join(p.itertext())) if False else clean(''.join(t.text or '' for t in p.findall('.//w:t', NS)))
                        if value:
                            paras.append({'text': value, 'locator': f'paragraph {i+1}', 'source': sid, 'kind': 'word'})
            except Exception as exc:
                print('Word error',sid,str(exc),flush=True)
    else:
        path = ROOT/'article-completion/pullquote-audit/sources'/(sid+'.pdf')
        if path.exists():
            try:
                with pymupdf.open(path) as doc:
                    for i, page in enumerate(doc):
                        blocks = page.get_text('blocks')
                        for b in blocks:
                            value = clean(b[4])
                            if len(norm(value)) > 5:
                                paras.append({'text':value,'locator':f'page {i+1}, block {b[5]}','source':sid,'kind':'pdf-text'})
                # OCR is evidence for matching, not authority for automatic punctuation edits.
                evidence = ROOT/'article-completion/pullquote-audit/pdf-evidence'/sid
                for p in evidence.glob('*.ocr.json'):
                    raw = json.loads(p.read_text(encoding='utf-8-sig'))
                    lines = raw.get('lines', []) if isinstance(raw,dict) else []
                    if lines:
                        value = clean(' '.join(l.get('text','') for l in lines))
                        paras.append({'text':value,'locator':p.name,'source':sid,'kind':'pdf-ocr'})
            except Exception as exc:
                print('PDF error',sid,str(exc),flush=True)
    for p in paras:
        p['norm'] = norm(p['text'])
    # Some converted article paragraphs span multiple source paragraphs/blocks.
    # Keep source locators so a cross-block match is still traceable.
    groups = collections.defaultdict(list)
    for p in paras:
        if p['kind'] != 'pdf-ocr': groups[p['kind']].append(p)
    for k, ps in groups.items():
        joined = '\n'.join(p['text'] for p in ps)
        paras.append({'text':joined,'norm':norm(joined),'locator':'cross-block passage',
                      'source':sid,'kind':k,'joined':True})
    cache[key] = paras
    return paras


SKIP = {'alt','url','class','creditUrl','creditType','type','layout','style','variant','image','imageUrl','listType','markerType','start','colspan','rowspan'}
def leaves(node, path, lang):
    if isinstance(node,str):
        if node.strip(): yield (path,node)
    elif isinstance(node,list):
        for i,v in enumerate(node): yield from leaves(v,path+[i],lang)
    elif isinstance(node,dict):
        if 'en' in node or 'hi' in node:
            if lang in node: yield from leaves(node[lang],path+[lang],lang)
        else:
            for k,v in node.items():
                if k not in SKIP and k not in ('credit','displayWidth'):
                    yield from leaves(v,path+[k],lang)


def units(node,path,lang):
    if isinstance(node,list):
        for i,v in enumerate(node): yield from units(v,path+[i],lang)
    elif isinstance(node,dict):
        if node.get('type') in ('image','imageCombo','bannerImage'): return
        if node.get('type')=='paragraphCombo':
            fields=list(leaves(node.get('content',{}),path+['content'],lang))
            if fields: yield {'paths':[p for p,t in fields],'text':''.join(t for p,t in fields),'type':'paragraphCombo'}
        elif node.get('type') in ('paragraph','subHeading','heading','quote','poetryAuthor'):
            fields=list(leaves(node.get('content',{}),path+['content'],lang))
            if fields: yield {'paths':[p for p,t in fields],'text':''.join(t for p,t in fields),'type':node['type']}
        elif 'en' in node or 'hi' in node:
            if lang in node: yield from units(node[lang],path+[lang],lang)
        else:
            for k,v in node.items():
                if k not in SKIP and k not in ('credit','displayWidth'):
                    yield from units(v,path+[k],lang)
    elif isinstance(node,str) and node.strip():
        yield {'paths':[path],'text':node,'type':'text'}


def excerpt(source, needle):
    positions=[]
    for i,c in enumerate(source):
        if unicodedata.category(c)[0] in 'LNM': positions.extend([i]*len(c.casefold()))
    start=norm(source).find(needle)
    if start<0:return source
    a=positions[start];b=positions[start+len(needle)-1]+1
    if start==0:a=0
    if start+len(needle)==len(positions):b=len(source)
    else:
        while b<len(source) and source[b] in '.,;:?!।॥…\'"’”)]': b+=1
    return source[a:b]


def match(unit, paras):
    needle=norm(unit['text'])
    if not needle or not any(unicodedata.category(c)[0]=='L' for c in unit['text']):return {'status':'nonverbal'}
    exact=[p for p in paras if needle in p['norm'] and (len(needle)>=16 or needle==p['norm'])]
    if exact:
        p=min(exact,key=lambda p:len(p['norm']))
        target=excerpt(p['text'],needle)
        status='exact' if clean(unit['text'])==clean(target) else ('typography-only' if editorial_equivalent(unit['text'])==editorial_equivalent(target) else 'punctuation-or-case-difference')
        return {'status':status,'source':p['source'],'kind':p['kind'],'locator':p['locator'],'sourceText':target}
    if not paras or len(needle)<12:return {'status':'unmatched'}
    paras=[p for p in paras if not p.get('joined')]
    result=process.extractOne(needle,[p['norm'] for p in paras],scorer=fuzz.ratio,score_cutoff=72)
    if result:
        p=paras[result[2]]
        return {'status':'word-difference','score':round(result[1],2),'source':p['source'],'kind':p['kind'],
                'locator':p['locator'],'sourceText':p['text']}
    return {'status':'unmatched'}


records=[]
selected=set(sys.argv[1:])
previous={(r['article'],r['language']):r for r in json.loads((OUT/'comparison.json').read_text(encoding='utf-8'))} if selected else {}
for ri,row in enumerate(queue):
    if selected and row['article'] not in selected:
        records.append(previous[(row['article'],row['language'])]);continue
    path=ROOT/f'src/assets/content/article-content/{row["article"]}.json'
    d=json.loads(path.read_text(encoding='utf-8-sig'))
    lang=row['language'];key=['sectionsByLanguage',lang] if lang in d.get('sectionsByLanguage',{}) else ['sections']
    sections=d
    for k in key:sections=sections[k]
    word=[];pdf=[]
    for url in row['wordSources']:
        sid=source_id(url)
        if sid:word.extend(source_paragraphs(sid,'word'))
    # Do not treat an English PDF as the master for a Hindi translation.
    if lang=='hi' and not any(re.search('[\u0900-\u097f]',p['text']) for p in word):word=[]
    for url in row['pdfFallbacks']:
        sid=source_id(url)
        if sid:pdf.extend(source_paragraphs(sid,'pdf'))
    if lang=='hi':pdf=[p for p in pdf if re.search('[\u0900-\u097f]',p['text'])]
    entries=[]
    for u in units(sections,key,lang):
        m=match(u,word)
        if m['status']=='unmatched':m=match(u,pdf)
        entries.append({**u,**m})
    headers=[]
    for field in ('title','subtitle'):
        value=catalogue.get(row['article'],{}).get(field,{}).get(lang,'')
        if value:
            u={'text':value,'type':field}
            m=match(u,word)
            if m['status']=='unmatched':m=match(u,pdf)
            headers.append({**u,**m})
    records.append({'article':row['article'],'language':lang,'wordAvailable':bool(word),'pdfAvailable':bool(pdf),
                    'sourceLinks':row['wordSources']+row['pdfFallbacks'],'units':entries,'headers':headers})
    if (ri+1)%50==0:
        print(f'Compared {ri+1}/{len(queue)} language versions',flush=True)
        (OUT/'comparison-progress.json').write_text(json.dumps({'completed':ri+1,'total':len(queue)}))

(OUT/'comparison.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
counts=collections.Counter(u['status'] for r in records for u in r['units'])
print(json.dumps(dict(counts)))
