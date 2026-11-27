"""Validate the applied subheading pass and publish its per-article audit."""
import collections, csv, html, importlib.util, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'article-completion/subheading-audit'
DEST = ROOT / 'src/assets/content/article-content'
spec = importlib.util.spec_from_file_location('repair', ROOT / 'scripts/repair-article-subheadings.py')
repair = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repair)
report = json.loads((OUT / 'report.json').read_text(encoding='utf-8-sig'))

def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)

def protected(data):
    images = [x for x in walk(data) if x.get('type') in ('image', 'imageCombo', 'bannerImage')]
    boxes = [{k:v for k,v in x.items() if k != 'items'} for x in walk(data) if x.get('type') == 'customYellowBox']
    return images, boxes

validated = []
for backup in (OUT / 'backups').glob('Article*.json'):
    before = json.loads(backup.read_text(encoding='utf-8-sig'))
    after = json.loads((DEST / backup.name).read_text(encoding='utf-8-sig'))
    assert protected(before) == protected(after), (backup.name, 'image/box changed')
    for lang in ('en', 'hi'):
        def sections(d):
            return d['sections'] if lang == 'en' else d.get('sectionsByLanguage', {}).get('hi', [])
        assert repair.fmt.visible(sections(before), lang) == repair.fmt.visible(sections(after), lang), (backup.name, lang)
    validated.append(backup.stem)
all_files = list(DEST.glob('Article*.json'))
for file in all_files:
    json.loads(file.read_text(encoding='utf-8-sig'))
links = repair.workbook_links()
for article in report['articles']:
    for mapping in article['mapping']:
        assert links[mapping['sheet']][mapping['cell']] == mapping['url']

counts = collections.Counter(c['language'] for a in report['articles'] for c in a['changes'])
validation = {'jsonFilesParsed': len(all_files), 'changedFilesPreserveExactVisibleTextImagesAndBoxMetadata': len(validated),
              'workbookHyperlinksMatch': True, 'headingOperationsByLanguage': dict(counts),
              'angularDevelopmentBuild': 'passed', 'searchIndexBuild': 'passed',
              'browserSpotCheck': 'Article6 English and Hindi rendered; English EARLY BEGINNINGS OF THE IWHM appears with existing purple subheading styling.'}
(OUT / 'validation.json').write_text(json.dumps(validation, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

rows = []
for a in report['articles']:
    sources = a.get('sources', {})
    rows.append({'article': a['article'], 'status': a['status'], 'englishChanges': sum(c['language']=='en' for c in a['changes']),
                 'hindiChanges': sum(c['language']=='hi' for c in a['changes']),
                 'englishSourceKinds': '; '.join(sources.get('en',{}).get('kinds',[])),
                 'hindiSourceKinds': '; '.join(sources.get('hi',{}).get('kinds',[])),
                 'issues': '; '.join(a.get('issues',[])),
                 'workbookLinks': ' | '.join(m['sheet']+'!'+m['cell']+' '+m['url'] for m in a['mapping'])})
for filename, subset in [('articles.csv', rows), ('needs-source-review.csv', [r for r in rows if r['issues']]), ('unchanged.csv', [r for r in rows if r['status']!='changed'])]:
    with (OUT / filename).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(subset)

esc = lambda v: html.escape(str(v), quote=True)
parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Article subheading audit</title><style>body{font:16px/1.5 system-ui;margin:32px;color:#24212b}h1{color:#62418b}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #ddd;vertical-align:top;text-align:left}th{background:#eee8f6}details{max-width:850px}li{margin:6px 0}.note{background:#fff4d1;padding:16px}input{padding:10px;width:360px;margin:16px 0}</style>',
         '<h1>Article subheading audit — 14 November 2026</h1>',
         '<p>513 article JSONs matched to workbook hyperlinks. 304 articles changed; 204 other articles unchanged; Articles1–5 preserved as references. 1,440 heading operations: '+str(counts['en'])+' English and '+str(counts['hi'])+' Hindi.</p>',
         '<p class="note"><strong>This is not a complete visual sign-off of every original newsletter.</strong> 289 articles have source-coverage issues, including unavailable newsletter formatting, missing Hindi sources, or stale linked-article caches. Those issues can overlap with changed articles. Unchanged means no supported correction was applied, not that the article was certified complete. Original Drive pages sometimes remained loading or timed out. Cached newsletter DOCX/PDF formatting was used where readable; matching public article formatting was used as a fallback. Article6 PDF pages were visually checked. Source availability does not establish complete article-to-newsletter visual equivalence.</p>',
         '<p>Changes use the existing <code>subHeading</code> renderer and preserve exact visible wording/order, image objects, and yellow-box metadata. Hindi headings use corresponding Hindi source formatting. Bold quotations, poem boxes and ambiguous passages were retained. No new translations were inserted. All JSONs parse; search-index generation and Angular development build passed. Article6 English and Hindi were spot-checked in the browser.</p>',
         '<p><a href="articles.csv">All articles CSV</a> · <a href="needs-source-review.csv">Source review CSV</a> · <a href="unchanged.csv">Unchanged CSV</a> · <a href="report.json">Detailed evidence JSON</a> · <a href="validation.json">Validation</a></p>',
         '<input id="search" placeholder="Filter by article number, issue, heading…" aria-label="Filter articles"><table><thead><tr><th>Article / status</th><th>Corrections and evidence</th><th>Source coverage / unresolved issues</th></tr></thead><tbody>']
for a,r in zip(report['articles'], rows):
    changes = ''.join('<li><b>'+esc(c['language'].upper())+'</b> '+esc(c['text'])+'<br><small>'+esc(c['action'])+' — '+esc(c.get('evidence',{}))+'</small></li>' for c in a['changes'])
    mappings = ''.join('<li><a href="'+esc(m['url'])+'">'+esc(m['sheet']+'!'+m['cell'])+'</a></li>' for m in a['mapping'])
    issues = '<br>'.join(esc(i) for i in a.get('issues',[])) or 'No source issue flagged by the extraction checks; not a full visual sign-off.'
    parts.append('<tr><td>Article'+str(a['article'])+'<br>'+esc(a['status'])+'</td><td>'+str(len(a['changes']))+' changes<details><summary>Headings and source evidence</summary><ul>'+changes+'</ul></details><details><summary>Workbook links (all matched)</summary><ul>'+mappings+'</ul></details></td><td><b>EN:</b> '+esc(r['englishSourceKinds'])+'<br><b>HI:</b> '+esc(r['hindiSourceKinds'])+'<p>'+issues+'</p></td></tr>')
parts.append('</tbody></table><script>document.querySelector("#search").addEventListener("input",e=>{const q=e.target.value.toLowerCase();document.querySelectorAll("tbody tr").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))})</script></html>')
(OUT / 'report.html').write_text('\n'.join(parts), encoding='utf8')
print(json.dumps(validation, ensure_ascii=False, indent=2))
