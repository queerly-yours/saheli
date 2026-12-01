"""Plan and apply reviewed body/header duplicate removals without changing metadata."""
import argparse
import copy
import difflib
import json
import re
import unicodedata
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'article-completion/header-duplicate-audit'
ARTICLES = ROOT / 'src/assets/content/article-content'

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def norm(text):
    return ''.join(c.lower() for c in unicodedata.normalize('NFC', text)
                   if unicodedata.category(c)[0] in 'LMN' and c not in '़ः')

def leaves(value, lang, path=()):
    if isinstance(value, dict):
        # Image descriptions, credits, lists, quotations and table cells are not headings.
        if value.get('type') in ('image', 'bannerImage', 'imageCombo', 'pullQuote', 'quote', 'list', 'table'):
            return
        for key, child in value.items():
            if key == lang and isinstance(child, str):
                yield path + (key,), child
            elif key in ('content', 'items', lang):
                yield from leaves(child, lang, path + (key,))
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from leaves(child, lang, path + (i,))

def metadata():
    source = (ROOT / 'src/app/utils/all-articles-summary.ts').read_text(encoding='utf-8-sig')
    rows = json.loads(source.split('export const articlesSummary: articleList[] = ', 1)[1].strip().rstrip(';'))
    by_id = {x['id']: x for x in rows}
    for p in ARTICLES.glob('*.json'):
        if p.stem not in by_id and p.stem.endswith(' copy'):
            row = copy.deepcopy(by_id[p.stem.removesuffix(' copy')])
            row['id'] = p.stem
            rows.append(row)
    return rows

def audit():
    OUT.mkdir(parents=True, exist_ok=True)
    matches, openings = [], []
    for meta in metadata():
        p = ARTICLES / (meta['id'] + '.json')
        if not p.exists():
            continue
        data = read(p)
        branches = [('sections', data['sections'])] + [('sectionsByLanguage.' + k, v) for k, v in data.get('sectionsByLanguage', {}).items()]
        for branch, seq in branches:
            for lang in meta['title']:
                units = list(leaves(seq, lang))
                targets = [meta.get(k, {}).get(lang, '') for k in ('title', 'subtitle')]
                targets += [' '.join(targets), ' '.join(reversed(targets))]
                targets += [x.strip() for t in targets for x in re.split(r'\n+|[.:;!?]\s+', t) if len(norm(x)) >= 12]
                targets = list(dict.fromkeys(t for t in targets if norm(t)))
                openings.append({'article': meta['id'], 'branch': branch, 'lang': lang,
                                 'title': meta['title'].get(lang), 'subtitle': meta['subtitle'].get(lang),
                                 'units': [{'path': list(k), 'text': t[:900]} for k, t in units[:5]]})
                for index, (path, text) in enumerate(units[:8]):
                    n = norm(text)
                    if not n:
                        continue
                    best = max(targets, key=lambda t: difflib.SequenceMatcher(None, n, norm(t), autojunk=False).ratio(), default='')
                    ratio = difflib.SequenceMatcher(None, n, norm(best), autojunk=False).ratio()
                    kind = None
                    if n == norm(best) or (len(n) >= 8 and ratio >= .84):
                        kind = 'whole'
                    elif index < 5 and len(n) >= 8 and any(n in norm(t) for t in targets):
                        kind = 'fragment'
                    elif index < 3:
                        for t in sorted(targets, key=len, reverse=True):
                            if len(norm(t)) >= 18 and n.startswith(norm(t)):
                                best, kind = t, 'prefix'
                                break
                    if kind:
                        matches.append({'article': meta['id'], 'branch': branch, 'lang': lang,
                                        'path': list(path), 'kind': kind, 'ratio': round(ratio, 3),
                                        'target': best, 'text': text, 'unit': index})
    (OUT / 'candidates.json').write_text(json.dumps(matches, ensure_ascii=False, indent=2), encoding='utf8')
    (OUT / 'openings.json').write_text(json.dumps(openings, ensure_ascii=False, indent=2), encoding='utf8')
    print('Articles:', len(metadata()), 'candidates:', len(matches))
    for i, m in enumerate(matches):
        print(i, m['article'], m['branch'], m['lang'], m['kind'], m['ratio'], repr(m['text'][:190]), 'TARGET', repr(m['target']))

def branch_data(data, branch):
    return data['sections'] if branch == 'sections' else data['sectionsByLanguage'][branch.split('.')[1]]

def at(data, path):
    for key in path:
        data = data[key]
    return data

def plan():
    """Freeze the reviewed matches, including explicit exceptions and spelling variants."""
    if (OUT/'report.json').exists():
        raise RuntimeError('Cleanup already applied. Keep the reviewed plan; audit is read-only and may be rerun.')
    operations = {}
    retained = []
    exclusions = {
        ('Article16', 'hi', 7), ('Article128', 'en', 3), ('Article128', 'en', 6),
        ('Article207', 'en', 3), ('Article152', 'en', 6), ('Article160', 'en', 5),
        ('Article153', 'hi', 1), ('Article153', 'hi', 5), ('Article351', 'hi', 5),
        ('Article492', 'en', 7), ('Article492', 'hi', 6), ('Article280', 'en', 4),
        ('Article94', 'en', 2),
    }
    def add(article, branch, path, new='', reason='Reviewed duplicate of the displayed article title/subtitle'):
        data = read(ARTICLES / (article + '.json'))
        old = at(branch_data(data, branch), path)
        operations[(article, branch, tuple(path))] = dict(article=article, branch=branch, path=list(path), before=old, after=new, reason=reason)
    for m in read(OUT / 'candidates.json'):
        key = (m['article'], m['lang'], m['path'][0])
        nested = len(m['path']) > 3
        reject = key in exclusions or m['article'] == 'Article460'
        reject |= nested and m['article'] not in ('Article348', 'Article352', 'Article353', 'Article354')
        reject |= m['kind'] == 'prefix' and m['lang'] == 'hi' and m['article'] != 'Article5'
        if reject:
            retained.append(dict(m, reason='Preserved narrative reference, letter structure, source heading, date, or repeated slogan'))
            continue
        if m['article'] == 'Article6':
            new = m['text'][m['text'].index('The 10th IWHM held'):]
        elif m['article'] == 'Article5' and m['branch'] == 'sections':
            new = 'नई दिल्ली | न्यूयॉर्क'
        elif m['article'] == 'Article13' and m['path'][0] == 0:
            new = '13 May 2011'
        elif m['article'] == 'Article462':
            new = 'May 11, 1985'
        else:
            new = ''
        add(m['article'], m['branch'], m['path'], new)
    # Reviewed alternate spellings, shortened source titles and split subtitle lines.
    english = {
        15:[0],27:[0],28:[0,1],34:[2],44:[2],58:[0],70:[2],78:[0,1],98:[1],
        106:[0],110:[0],129:[0,1],134:[0,3],136:[0],149:[0,1],159:[2],196:[0],
        201:[0],216:[1],244:[0,1],257:[2],265:[1],273:[0],296:[2],297:[0],
        427:[0],439:[1],470:[0],502:[1],512:[0,2],
    }
    for number, indices in english.items():
        for index in indices:
            add(f'Article{number}', 'sections', [index, 'content', 'en'])
    hindi = {29:[0],35:[0],48:[0],161:[0],194:[0],251:[0],256:[0],290:[0]}
    for number, indices in hindi.items():
        for index in indices:
            add(f'Article{number}', 'sectionsByLanguage.hi', [index, 'content', 'hi'])
    # Preserve the unique date or extra subtitle when only the title is repeated.
    for number, index, lang, branch, new in [
        (72,0,'en','sections','Newsletter May 1988'),
        (74,0,'en','sections','Newsletter Sep 2009 – April 2010'),
        (153,1,'en','sections','NO TO COERCIVE POPULATION POLICIES!'),
        (468,1,'en','sections','Dec. 3, 1984'),
        (468,0,'hi','sectionsByLanguage.hi','दिसंबर 3, 1984'),
        (296,0,'hi','sectionsByLanguage.hi','न्यूज़लेटर, जुलाई 1999'),
    ]:
        add(f'Article{number}', branch, [index,'content',lang],new)
    add('Article348','sections',[0,'content','en',1,'content','en'],
        at(read(ARTICLES/'Article348.json'),['sections',0,'content','en',1,'content','en']).lstrip('. '),
        'Remove the separator left after the duplicated inline title')
    frozen = {'operations': list(operations.values()), 'retained': retained}
    (OUT / 'reviewed-plan.json').write_text(json.dumps(frozen, ensure_ascii=False, indent=2)+'\n',encoding='utf8')
    print('Planned edits:',len(operations),'articles:',len({x['article'] for x in operations.values()}))

def prune(value):
    if isinstance(value,list):
        return [y for x in value if (y := prune(x)) is not None]
    if not isinstance(value,dict):
        return value
    if value.get('type') in ('image','bannerImage','imageCombo','pullQuote','quote','list','table'):
        return value
    result = {k:prune(v) for k,v in value.items()}
    if result.get('type') in ('paragraph','subHeading','paragraphCombo'):
        content = result.get('content',{})
        if isinstance(content,dict) and all(not v or (isinstance(v,str) and not v.strip()) for v in content.values()):
            return None
    return result

def protected(value):
    result=[]
    if isinstance(value,list):
        for child in value: result.extend(protected(child))
    elif isinstance(value,dict):
        if value.get('type') in ('image','bannerImage','imageCombo','pullQuote','quote','list','table'):
            result.append(value)
        else:
            for child in value.values(): result.extend(protected(child))
    return result

def apply():
    approved=read(OUT/'reviewed-plan.json'); grouped={}
    for op in approved['operations']: grouped.setdefault(op['article'],[]).append(op)
    pending=[];results=[]
    for article,ops in grouped.items():
        path=ARTICLES/(article+'.json'); raw=path.read_bytes(); before=json.loads(raw); data=copy.deepcopy(before)
        for op in ops:
            seq=branch_data(data,op['branch']); parent=at(seq,op['path'][:-1]); key=op['path'][-1]
            assert parent[key]==op['before'],(article,op['path'],'Source changed since review')
            parent[key]=op['after']
        data=prune(data)
        assert protected(data)==protected(before),article
        assert set(data)==set(before),article
        pending.append((path,raw,data))
        results.append({'article':article,'languages':sorted({op['path'][-1] for op in ops}),
                        'edits':len(ops),'beforeSha256':hashlib.sha256(raw).hexdigest()})
    backup=OUT/'backups';backup.mkdir(exist_ok=True)
    for path,raw,data in pending:
        assert not (backup/path.name).exists(),'Backup exists: do not reapply a stale plan'
        assert path.read_bytes()==raw
    for (path,raw,data),result in zip(pending,results):
        (backup/path.name).write_bytes(raw)
        output=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode('utf8')
        path.write_bytes(output);result['afterSha256']=hashlib.sha256(output).hexdigest()
    report={'filesAudited':len(list(ARTICLES.glob('*.json'))),'articlesChanged':len(results),
            'edits':sum(x['edits'] for x in results),'protectedImagesListsQuotesTablesUnchanged':True,
            'missingContentFiles':['Article446'],'articles':results}
    (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print({k:v for k,v in report.items() if k!='articles'})

if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',nargs='?',choices=['audit','plan','apply'],default='audit')
    args=parser.parse_args()
    {'audit':audit,'plan':plan,'apply':apply}[args.action]()
