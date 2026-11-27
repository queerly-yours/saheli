import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'article-completion/r2-image-audit'
OUT = AUDIT / 'photo-count-repair'
OUT.mkdir(exist_ok=True)
(OUT / 'backups').mkdir(exist_ok=True)
counts = json.loads((AUDIT / 'workbook-photo-counts.json').read_text(encoding='utf-8'))
previous = {r['article']:r for r in json.loads((AUDIT / 'json-image-report.json').read_text(encoding='utf-8'))}
review_file = AUDIT / 'source-review/selections.json'
reviewed = {r['article']: r for r in json.loads(review_file.read_text(encoding='utf-8'))} if review_file.exists() else {}

def images(v):
    if isinstance(v, dict):
        if isinstance(v.get('url'), str) and 'alt' in v:
            yield v['url']
        for child in v.values(): yield from images(child)
    elif isinstance(v, list):
        for child in v: yield from images(child)

def clean(v, allowed, seen):
    if isinstance(v, list):
        return [r for child in v if (r := clean(child, allowed, seen)) is not None]
    if not isinstance(v, dict): return v
    if 'alt' in v and isinstance(v.get('url'), str):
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

report=[]
for row in counts:
    path=ROOT / 'src/assets/content/article-content' / (row['article']+'.json')
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    original=copy.deepcopy(data)
    if row['article'] in reviewed:
        # Source-reviewed articles must never be truncated by the old count heuristic.
        review = reviewed[row['article']]
        report.append({**row, 'kept':list(dict.fromkeys(images(data))), 'changed':False,
                       'languages':{}, 'review':review['note'], 'sourceReview':review['status']})
        continue
    available=list(dict.fromkeys(images(data)))
    added=set(previous.get(row['article'],{}).get('added',{}).get('sections',[]))
    inline=[u for u in images(data.get('sections',[])) if u not in added]
    priority=list(dict.fromkeys(inline+available))
    allowed=priority if row['count'] is None else priority[:row['count']]
    branches=[('en',data['sections'])]+list(data.get('sectionsByLanguage',{}).items())
    changes={}
    for lang,sections in branches:
        before=list(images(sections))
        cleaned=clean(sections,set(allowed),set())
        if lang=='en': data['sections']=cleaned
        else: data['sectionsByLanguage'][lang]=cleaned
        after=list(images(cleaned))
        assert len(after)==len(set(after))
        assert row['count'] is None or len(after)<=row['count']
        changes[lang]={'before':len(before),'after':len(after),'removed':[u for u in before if u not in after]}
    if data!=original:
        backup=OUT/'backups'/path.name
        if not backup.exists(): backup.write_bytes(path.read_bytes())
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report.append({**row,'kept':allowed,'changed':data!=original,'languages':changes,
        'review': 'Photo count unspecified' if row['count'] is None and available else
        'Fewer available images than workbook count' if row['count'] is not None and len(available)<row['count'] else
        'More source images than workbook count; retained existing inline photos first, then source order' if row['count'] and len(row['drive'])>row['count'] else None})
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'audited':len(report),'changed':sum(r['changed'] for r in report),'removedReferences':sum(v['before']-v['after'] for r in report for v in r['languages'].values()),'article6':next(r for r in report if r['article']=='Article6')}))
