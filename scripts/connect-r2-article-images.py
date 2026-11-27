"""Connect staged article images without changing existing prose or image placement."""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'article-completion/r2-image-audit'
CONTENT = ROOT / 'src/assets/content/article-content'

def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)

def refs(value):
    return {v for obj in walk(value) for k, v in obj.items()
            if k in ('url', 'src', 'image') and isinstance(v, str) and v.startswith('/')}

manifest = json.loads((AUDIT / 'upload-manifest.json').read_text(encoding='utf-8'))
corrections = {r['article']: {c['from']: c['to'] for c in r['changes']}
               for r in json.loads((AUDIT / 'proposed-reference-changes.json').read_text(encoding='utf-8'))}
grouped = {}
selection_file = AUDIT / 'photo-count-repair/report.json'
selections = {r['article']: set(r['kept']) for r in json.loads(selection_file.read_text(encoding='utf-8'))} if selection_file.exists() else {}
review_file = AUDIT / 'source-review/selections.json'
reviewed = {r['article']: r['selection'] for r in json.loads(review_file.read_text(encoding='utf-8')) if r.get('selection') is not None} if review_file.exists() else {}
for article, languages in reviewed.items():
    selections[article] = set().union(*(set(urls) for urls in languages.values()))
for image in manifest['files']:
    url = '/' + Path(image['key']).name
    if image['article'] not in selections or url in selections[image['article']]:
        grouped.setdefault(image['article'], []).append(url)
report = []
backup = AUDIT / 'json-backup'
backup.mkdir(exist_ok=True)
for article, urls in grouped.items():
    path = CONTENT / f'{article}.json'
    original = path.read_text(encoding='utf-8-sig')
    data = json.loads(original)
    old = copy.deepcopy(data)
    # Only remap once; the Article225 correction swaps two filenames.
    if not (backup / path.name).exists():
        for obj in walk(data):
            for key in ('url', 'src', 'image'):
                if isinstance(obj.get(key), str):
                    obj[key] = corrections.get(article, {}).get(obj[key], obj[key])
    branches = [('sections', data['sections'])]
    branches += [(lang, sections) for lang, sections in data.get('sectionsByLanguage', {}).items()]
    added = {}
    for lang, sections in branches:
        language_urls = reviewed.get(article, {}).get('en' if lang == 'sections' else lang, urls)
        missing = sorted(set(language_urls) - refs(sections), key=lambda s: int(Path(s).stem))
        added[lang] = missing
        # Append a gallery: retain all manually curated inline positions.
        for offset in range(0, len(missing), 2):
            pair = missing[offset:offset + 2]
            sections.append({'type': 'imageCombo', 'class': 'newsletter-images' + (' newsletter-single' if len(pair) == 1 else ''),
                'content': [{'type': 'image', 'url': url,
                    'alt': {'en': f'{article} — image {Path(url).stem}', 'hi': f'लेख {article[7:]} — चित्र {Path(url).stem}'},
                    'credit': '', 'creditUrl': '', 'creditType': 'text'} for url in pair]})
        assert set(language_urls) <= refs(sections), article
    if data != old:
        if not (backup / path.name).exists():
            (backup / path.name).write_text(original, encoding='utf-8')
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report.append({'article': article, 'images': len(urls), 'added': added, 'changed': data != old})
(AUDIT / 'json-image-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'articles': len(report), 'changed': sum(r['changed'] for r in report), 'images': len(manifest['files'])}))
