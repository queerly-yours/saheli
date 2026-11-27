"""Cache formatting from the workbook's public article sources, without editing articles."""
import concurrent.futures, json, re, urllib.request
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'article-completion';OUT=BASE/'refinement'/'english-sources';OUT.mkdir(parents=True,exist_ok=True)
def collect(path):
    old=json.loads(path.read_text(encoding='utf8'));url=old.get('url','');dest=OUT/path.name
    if dest.exists():return 'cached'
    if not url.startswith('https://www.saheliwomen.org/'):return 'unavailable'
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
        with urllib.request.urlopen(req,timeout=30) as response:page=response.read()
        root=html.fromstring(page);entries=[]
        for node in root.xpath('//*[self::p or self::h1 or self::h2 or self::h3 or self::h4 or self::li][contains(concat(" ",normalize-space(@class)," ")," zfr3Q ")]'):
            runs=[]
            def walk(el,bold=False,italic=False):
                style=el.get('style','').lower();tag=el.tag
                bold=bold or tag in ('b','strong') or bool(re.search(r'font-weight\s*:\s*(?:bold|[6-9]00)',style))
                italic=italic or tag in ('i','em') or bool(re.search(r'font-style\s*:\s*italic',style))
                cls=' '.join(c for c,on in [('fw-bold',bold),('fs-italic',italic)] if on)
                def add(t):
                    if not t:return
                    if runs and runs[-1]['class']==cls:runs[-1]['text']+=t
                    else:runs.append({'text':t,'class':cls})
                add(el.text)
                for child in el:
                    if child.tag=='br':add('\n')
                    else:walk(child,bold,italic)
                    add(child.tail)
            walk(node)
            text=''.join(r['text'] for r in runs).strip()
            if text:entries.append({'index':len(entries),'text':text,'runs':runs,'list':'bullet' if node.tag=='li' and node.getparent().tag=='ul' else None,'tag':node.tag})
        if not entries:raise ValueError('No source paragraphs')
        dest.write_text(json.dumps({'url':url,'paragraphs':entries},ensure_ascii=False,indent=2),encoding='utf8');return 'downloaded'
    except Exception as e:return str(e)
paths=list((BASE/'english').glob('Article*.json'))
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    results=list(pool.map(collect,paths))
from collections import Counter
print(json.dumps(dict(Counter(results)),indent=2))
