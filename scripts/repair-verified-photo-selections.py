"""Apply reviewed workbook photo selections, preserving prose and curated placements.

Source evidence and language-specific selections live in source-review/selections.json.
Unlike the earlier count cap, this does not treat spreadsheet counts as file limits.
"""
import copy
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'article-completion/r2-image-audit'
OUT = AUDIT / 'source-review'
CONTENT = ROOT / 'src/assets/content/article-content'

def walk(v):
    if isinstance(v, dict):
        yield v
        for child in v.values(): yield from walk(child)
    elif isinstance(v, list):
        for child in v: yield from walk(child)

def is_image(v):
    return isinstance(v, dict) and 'alt' in v and isinstance(v.get('url'), str)

def refs(v):
    return [x['url'] for x in walk(v) if is_image(x)]

def prose(v):
    if is_image(v): return []
    if isinstance(v, list): return sum((prose(x) for x in v), [])
    if isinstance(v, dict):
        return sum((prose(x) for k,x in v.items() if k not in ('type','class','layout','image')), [])
    return [v] if isinstance(v, str) else []

def clean(v, allowed, seen):
    if isinstance(v, list):
        return [r for child in v if (r := clean(child, allowed, seen)) is not None]
    if not isinstance(v, dict): return v
    if is_image(v):
        if v['url'] not in allowed or v['url'] in seen: return None
        seen.add(v['url'])
        return v
    result = {k:clean(child, allowed, seen) for k,child in v.items()}
    if result.get('type') == 'imageCombo' and not result.get('content'): return None
    if result.get('type') == 'bannerImage' and result.get('image') is None: return None
    if result.get('type') == 'imageText' and result.get('image') is None:
        return {'type':'paragraph', 'content':result['content']}
    if result.get('type') == 'pullQuote' and result.get('image') is None and result.get('layout') == 'withImage':
        result.pop('image', None)
        result['layout'] = 'left'
    return result

def main():
    selections = json.loads((OUT/'selections.json').read_text(encoding='utf8'))
    uploaded = json.loads((AUDIT/'upload-manifest.json').read_text(encoding='utf8'))['files']
    available = {(r['article'], '/'+Path(r['key']).name) for r in uploaded}
    (OUT/'backups').mkdir(exist_ok=True)
    report=[]
    for row in selections:
        article=row['article']; path=CONTENT/(article+'.json')
        data=json.loads(path.read_text(encoding='utf-8-sig')); original=copy.deepcopy(data)
        changes={}
        if row.get('selection') is not None:
            for lang,allowed in row['selection'].items():
                assert all((article,u) in available for u in allowed), (article,lang)
                sections=data['sections'] if lang=='en' else data['sectionsByLanguage'][lang]
                before=refs(sections); before_prose=prose(sections)
                result=clean(sections, set(allowed), set())
                remaining=[u for u in allowed if u not in refs(result)]
                for start in range(0,len(remaining),2):
                    pair=remaining[start:start+2]
                    result.append({'type':'imageCombo','class':'newsletter-images'+(' newsletter-single' if len(pair)==1 else ''),
                        'content':[{'type':'image','url':u,'alt':{'en':f'{article} — newsletter illustration {Path(u).stem}',
                        'hi':f'लेख {article[7:]} — पत्रिका का चित्र {Path(u).stem}'},'credit':'','creditUrl':'','creditType':'text'} for u in pair]})
                assert prose(result)==before_prose, (article,lang,'prose changed')
                assert set(refs(result))==set(allowed) and len(refs(result))==len(allowed)
                if lang=='en': data['sections']=result
                else: data['sectionsByLanguage'][lang]=result
                changes[lang]={'before':before,'after':refs(result)}
        if data!=original:
            backup=OUT/'backups'/path.name
            if not backup.exists(): backup.write_bytes(path.read_bytes())
            path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        baseline_path=OUT/'backups'/path.name
        baseline=json.loads(baseline_path.read_text(encoding='utf-8-sig')) if baseline_path.exists() else original
        for lang in changes:
            changes[lang]['before']=refs(baseline['sections'] if lang=='en' else baseline['sectionsByLanguage'][lang])
        report.append({**row,'changed':data!=baseline,'languages':changes})
    for p in CONTENT.glob('*.json'): json.loads(p.read_text(encoding='utf-8-sig'))
    (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    rows=''.join('<tr><td>'+html.escape(r['article'])+'</td><td>'+html.escape(r['status'])+'</td><td>'+html.escape(r['note'])+'</td><td>'+html.escape(str(r.get('selection') or 'Retained current images; not guessed'))+'</td><td>'+(('<a href="'+html.escape(r['photo'],quote=True)+'">Excel image source</a>') if r.get('photo') else 'No image link')+'</td></tr>' for r in report)
    (OUT/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>Article photo source review</title><style>body{font:16px system-ui;margin:40px;color:#222}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #bbb;text-align:left;vertical-align:top}th{background:#fff1a8}a{color:#065abb}</style><h1>Photo source review — 28 November 2026</h1><p>All 35 outstanding discrepancies reviewed. Selections use fresh Excel-linked folder inventories, original filenames, visual image comparison, and newsletter pages where accessible. Counts can differ from Excel when a composite is split into multiple files, or English and Hindi have different illustrations. Missing or inaccessible sources remain explicitly unresolved. Article prose is unchanged.</p><table><tr><th>Article</th><th>Status</th><th>Evidence / remaining issue</th><th>Selected files by language</th><th>Source</th></tr>'+rows+'</table>',encoding='utf8')
    print(json.dumps({'reviewed':len(report),'changed':sum(r['changed'] for r in report),'needsReview':[r['article'] for r in report if r['status']=='Needs source clarification']}))

if __name__=='__main__': main()
