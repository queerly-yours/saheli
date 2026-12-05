"""Check content edits preserve bilingual structure, formatting, links, and images."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'article-completion/editorial-review/full-proofreading'
CONTENT=ROOT/'src/assets/content/article-content'
PROTECTED={'class','type','url','creditUrl','style','layout','variant','markerType'}

def skeleton(x,key=None):
    if isinstance(x,dict):return {k:skeleton(v,k) for k,v in x.items()}
    if isinstance(x,list):return [skeleton(v,key) for v in x]
    if isinstance(x,str):return x if key in PROTECTED else '<text>'
    return x

def images(x):
    if isinstance(x,list):return [v for a in x for v in images(a)]
    if isinstance(x,dict):
        if x.get('type') in ('image','bannerImage'):return [x]
        return [v for a in x.values() for v in images(a)]
    return []

checked=0
for p in (OUT/'backups').glob('Article*.json'):
    old=json.loads(p.read_text(encoding='utf-8-sig'))
    new=json.loads((CONTENT/p.name).read_text(encoding='utf-8-sig'))
    assert images(old)==images(new),f'{p.name}: images changed'
    if p.stem=='Article237':
        old['sections']=[s for s in old['sections'] if not (s.get('type')=='paragraph' and s['content'].get('en','').endswith('namelity? '))]
    if p.stem=='Article499':
        for i in (113,106):del old['sections'][i]
    assert skeleton(old)==skeleton(new),f'{p.name}: structure, formatting, or links changed'
    checked+=1
files=list(CONTENT.glob('*.json'))
for p in files:json.loads(p.read_text(encoding='utf-8-sig'))
assert not images(json.loads((CONTENT/'Article6.json').read_text(encoding='utf-8')))
report={'jsonFilesValid':len(files),'editedArticlesStructureValidated':checked,
        'imagesPreserved':True,'linksAndFormattingPreserved':True,'article6ImageRemainsRemoved':True,
        'approvedStructuralException':'Article237: removed one damaged duplicate paragraph. Article499: rejoined two interrupted paragraphs while retaining separate pull quotes.',
        'proofreadingComplete':False}
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
