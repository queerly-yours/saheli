"""Read-only triage. Flags are review candidates, never editorial sign-off."""
import collections
import hashlib
import html
import json
import re
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parents[1]
out = root / 'article-completion/editorial-review'
out.mkdir(exist_ok=True)
summary = (root / 'src/app/utils/all-articles-summary.ts').read_text(encoding='utf-8')
catalogue = json.loads(summary.split('export const articlesSummary: articleList[] = ', 1)[1].strip().rstrip(';'))
manifest = json.loads((root / 'article-completion/manifest.json').read_text(encoding='utf-8'))
sources = {f"Article{r['id']}": r.get('sources', []) for r in manifest}

def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)

def text(value, lang):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ''.join(text(v, lang) for v in value)
    if isinstance(value, dict):
        if lang in value:
            return text(value[lang], lang)
        return text(value.get('content', value.get('text', '')), lang)
    return ''

def norm(s):
    return re.sub(r'[\W_]+', '', s.casefold())

notes = {
 'Article6': 'Pilot: English OCR corrections and joined sentence; smaller illustration in both languages. Blurry decoration retained for editorial decision. Hindi full proofing pending.',
 'Article12': 'Pilot: restored 12-row table and footnotes in both languages; cartoon moved into text. English OCR corrections. Hindi linguistic proofing pending.',
 'Article42': 'Pilot: three illustrations placed in relevant sections in both languages; Hindi song titles italicized; English split sentence joined. Full bilingual proofing pending.',
 'Article471': 'Pilot: verse layout in both languages; English lines checked against cached proofread document. Original PDF unavailable; Hindi translation sign-off pending. Fundraising subtitle excluded in pilot display because absent from the poem source.',
}
records = []
for meta in catalogue:
    aid = meta['id']
    path = root / f'src/assets/content/article-content/{aid}.json'
    rec = {'article': aid, 'status': 'pilot prepared—review pending' if aid in notes else 'not visually reviewed',
           'notes': notes.get(aid, ''), 'sources': sources.get(aid, []), 'languages': {}}
    if not path.exists():
        rec['status'] = 'missing article JSON'
        records.append(rec)
        continue
    d = json.loads(path.read_text(encoding='utf-8'))
    for lang in ('en', 'hi'):
        sections = d.get('sectionsByLanguage', {}).get(lang, d.get('sections', []))
        images = [n for n in walk(sections) if n.get('type') == 'image']
        urls = [n.get('url', '') for n in images]
        flags = []
        counts = collections.Counter(urls)
        flags += ['Repeated image URL: ' + u for u, count in counts.items() if u and count > 1]
        wanted = [norm(meta.get(k, {}).get(lang, '')) for k in ('title', 'subtitle')]
        for i, section in enumerate(sections[:8]):
            t = text(section, lang)
            if norm(t) and norm(t) in wanted:
                flags.append(f'Possible header repeat at section {i}')
        for i, section in enumerate(sections):
            t = text(section, lang)
            if re.search(r'[^\s]\s{4,}[^\s]', t):
                flags.append(f'Wide internal spaces / possible flattened table at section {i}')
        if len(images) > 1 and all(s.get('type') == 'imageCombo' for s in sections[-2:]):
            flags.append('Multiple image groups at article end—check contextual placement')
        media = []
        for u in dict.fromkeys(urls):
            p = root / 'article-images' / aid / u.lstrip('/')
            item = {'url': u}
            if p.is_file():
                try:
                    with Image.open(p) as im:
                        item['width'], item['height'] = im.size
                    item['sha256'] = hashlib.sha256(p.read_bytes()).hexdigest()
                    if item['width'] < 600:
                        flags.append(f'Small source width ({item["width"]}px): {u}; inspect at display size')
                except Exception:
                    item['localImageReadError'] = True
            else:
                item['localCopyUnavailable'] = True
            media.append(item)
        rec['languages'][lang] = {'sectionCount': len(sections), 'imageCount': len(images), 'flags': flags, 'images': media}
    records.append(rec)

result = {'date': '2026-12-01', 'scope': 'Automated triage of catalogue; four-article editorial pilot. No full-collection visual sign-off.',
          'articles': records, 'statusCounts': dict(collections.Counter(r['status'] for r in records))}
(out / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
rows = []
for r in records:
    flags = [f'{lang}: {flag}' for lang, data in r['languages'].items() for flag in data['flags']]
    links = ' '.join(f'<a href="{html.escape(s["url"], quote=True)}">{html.escape(s.get("cell", "Source"))}</a>' for s in r['sources'] if s.get('url'))
    rows.append('<tr><td>' + html.escape(r['article']) + '</td><td>' + html.escape(r['status']) + '</td><td>' + html.escape(r['notes']) + '<ul>' + ''.join('<li>' + html.escape(f) + '</li>' for f in flags) + '</ul></td><td>' + links + '</td></tr>')
page = '''<!doctype html><meta charset="utf-8"><title>Saheli editorial review</title>
<style>body{font:16px/1.55 system-ui;margin:32px;color:#272727}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #ddd;text-align:left;vertical-align:top}th{background:#fff0be}input{padding:10px;width:340px}a{margin-right:8px}li{margin-bottom:5px}</style>
<h1>Editorial review — 1 December 2026</h1><p>Four-article pilot prepared: 6, 12, 42 and 471. Other entries have automated triage only. Flags are candidates for review, not confirmed errors. Small image dimensions alone do not justify deletion.</p>
<p>Style proposal: sentence case with proper names and acronyms preserved; song titles italicized; verse line breaks preserved; images beside related passages at appropriate sizes; source-backed text corrections. No image files deleted.</p>
<p>Review checklist for each language: title/subtitle, headings, songs/verse, word spacing and paragraph continuity, lists/boxes/tables, image identity/placement/quality, desktop/mobile preview. Article471 still needs original-PDF comparison. Article446 is missing its JSON. Article331 copy.json is an extra file outside the canonical catalogue.</p>
<label>Find an article or issue <input id="filter" placeholder="Article12, table, small source…"></label>
<table><thead><tr><th>Article</th><th>Status</th><th>Findings / pending review</th><th>Workbook source links</th></tr></thead><tbody>''' + ''.join(rows) + '''</tbody></table>
<script>document.querySelector('#filter').addEventListener('input',e=>{const q=e.target.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))})</script>'''
(out / 'report.html').write_text(page, encoding='utf-8')
print(json.dumps(result['statusCounts']))
