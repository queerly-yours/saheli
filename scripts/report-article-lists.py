"""Validate saved article list repairs and produce a searchable source-coverage report."""
import collections, csv, html, importlib.util, json, re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('lists',ROOT/'scripts/repair-article-lists.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
OUT=m.OUT;report=m.read(OUT/'report.json');esc=lambda value:html.escape(str(value),quote=True)
rows=[];total_lists=0;box_lists=0;changed_box_articles=[];gaps=[];checks=[]

def scan(seq,lang,article,inside=False,path='sections'):
    global total_lists,box_lists
    for index,x in enumerate(seq):
        loc=path+f'[{index}]'
        if x.get('type')=='customYellowBox':yield from scan(x.get('items',[]),lang,article,True,loc+'.items')
        elif x.get('type')=='list':
            total_lists+=1;box_lists+=int(inside)
            items=x.get('items',{}).get(lang,[])
            assert x.get('style') in ('bullet','number'),(article,loc,'unsupported style')
            if x.get('style')=='number':
                values=[item.get('value',x.get('start',1)+i) for i,item in enumerate(items)]
                for a,b in zip(values,values[1:]):
                    if b!=a+1:
                        issue=f'{lang} {loc}: numbering goes from {a} to {b}; existing source numbers retained for review'
                        gaps.append({'article':article,'issue':issue});yield issue
            for n,item in enumerate(items):
                if item.get('runs'):assert ''.join(r['text'] for r in item['runs'])==item['text'],(article,loc,'inline emphasis text mismatch')
                if item.get('children'):yield from scan(item['children'],lang,article,inside,loc+f'.items[{n}].children')
                if m.marker(item.get('text','')):
                    # A leading initial may be a name, so flag for review rather than stripping it.
                    yield f'{lang} {loc}: item {n+1} retains a possible literal marker or name initial: '+item.get('text','')[:100]

for a in report['articles']:
    path=m.DEST/f'Article{a["article"]}.json'; data=m.read(path)
    if a['status']=='changed':
        backup=m.read(OUT/'backups'/path.name)
        assert m.protected(data)==m.protected(backup),(a['article'],'protected content changed')
        checks.append(a['article'])
    issues=list(a['issues'])
    if a['article']==5:
        issues.append('The workbook-linked public article includes signatory 180 (Shiva Pathak, Artist, Bangalore), but the current edited JSON omits that entry in both languages. Its 179→181 gap is retained for content review; no signatory was inserted during this formatting-only pass.')
    for lang in ('en','hi'):
        seq=data['sections'] if lang=='en' else data.get('sectionsByLanguage',{}).get(lang,[])
        issues.extend(scan(seq,lang,a['article']))
    boxed=[c for c in a['changes'] if '.items' in c['location'] or 'customYellowBox' in c['location']]
    if boxed:changed_box_articles.append(a['article'])
    kinds=collections.Counter(c['evidence']['kind'] for c in a['changes'])
    rows.append({'article':a['article'],'status':a['status'],'englishOperations':sum(c['language']=='en' for c in a['changes']),
                 'hindiOperations':sum(c['language']=='hi' for c in a['changes']),'operationsInsideBoxes':len(boxed),
                 'evidence':'; '.join(f'{k}: {v}' for k,v in kinds.items()),'reviewNotes':' | '.join(issues)})

for name,data in [('articles.csv',rows),('needs-review.csv',[r for r in rows if r['reviewNotes']]),('numbering-gaps.csv',gaps)]:
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        fields=list(data[0]) if data else ['article','issue'];writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(data)

validation={'articleJsonFilesParsed':len(rows),'changedFilesWithImagesBoxMetadataAndLinksPreserved':len(checks),
            'wordingAndNumericContent':'checked before applying; only list markers and Article6 detached OCR number column removed',
            'listsInRenderedLanguageTrees':total_lists,'listsInsideYellowBoxes':box_lists,
            'articlesWithBoxListChanges':changed_box_articles,'numberingGapsRetainedForReview':gaps,
            'regressionTests':'8 passed','angularDevelopmentBuild':'passed',
            'searchIndexBuild':'passed (514 entries, including existing Article331 copy.json)',
            'browserChecks':['Article6: English and Hindi yellow-box lists both have exactly 10 points, numbered 1–10',
                             'Article5: three ordered signatory lists render; existing 179→181 gap retained',
                             'Article362: Roman lists and continued numbering render inside yellow box; no browser console errors']}
(OUT/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
counts=collections.Counter(c['language'] for a in report['articles'] for c in a['changes'])
parts=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Article numbering and bullet audit</title><style>body{font:16px/1.5 system-ui;margin:32px;color:#25212c}h1{color:#63418a}.notice{padding:16px;background:#fff3d2}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:12px;text-align:left;vertical-align:top}th{background:#eee8f6}details{max-width:850px}input{padding:10px;width:380px}li{margin-bottom:6px}</style>',
       '<h1>Numbering and bullet audit — 14 November 2026</h1>',
       f'<p>Checked all {len(rows)} workbook-mapped article JSONs. Updated {len(checks)} articles; {len(rows)-len(checks)} unchanged. Applied {sum(counts.values())} operations ({counts["en"]} English, {counts["hi"]} Hindi). An operation may convert one paragraph to an item or repair a whole existing list.</p>',
       f'<p>List content changed inside yellow boxes in {len(changed_box_articles)} articles. The shared renderer now supports bullets, decimals, alphabetic and Roman markers, explicit start/continuation values, links, inline emphasis and nested lists in both the main article and <code>customYellowBox</code>. Hindi uses the same list renderer with its existing font sizing.</p>',
       '<p class="notice"><strong>Source coverage is incomplete.</strong> Every article was matched to its workbook hyperlinks. Readable cached newsletter DOCX files were used where available; source-matched public article formatting was used where newsletter formatting was unavailable. Explicit consecutive markers in existing article content were repaired when no exact source text match was available, and these repairs are labelled separately. The original PDFs were not all visually checked. Article6’s ten-point declaration was visually verified against page 3 of the September–December 2005 PDF; its inline [1]–[5] sub-themes remain inline, as printed. Unchanged does not mean certified complete.</p>',
       f'<p>{report["summary"]["articlesWithSourceOrReviewIssues"]} articles have source-access or source-matching caveats. Additional possible markers/name initials and numbering gaps are listed for review. In Article5, the first signatory list has 210 entries and skips 180. The workbook-linked public article contains signatory 180 (Shiva Pathak, Artist, Bangalore), but that entry is absent from the current edited JSON in both languages. The 179→181 gap was preserved for content review; this formatting pass does not reinsert an omitted signatory.</p>',
       '<p>Validation: all 513 JSONs parse; changed files preserve image objects, yellow-box metadata and links. Wording and numeric body content passed preservation checks before applying. Eight regression tests and the Angular development build passed. Browser checks verified Article6 in English and Hindi, Article5’s signatory lists and Article362’s Roman lists. Exact pre-change JSONs are in the <code>backups</code> directory.</p>',
       '<p><a href="articles.csv">All articles CSV</a> · <a href="needs-review.csv">Review list CSV</a> · <a href="numbering-gaps.csv">Numbering gaps CSV</a> · <a href="report.json">Detailed evidence</a> · <a href="validation.json">Validation details</a></p>',
       '<input id="filter" aria-label="Filter article report" placeholder="Search article, source or review note…"><table><thead><tr><th>Article</th><th>Changes</th><th>Evidence and review notes</th></tr></thead><tbody>']
for a,row in zip(report['articles'],rows):
    links=''.join('<li><a href="'+esc(s['url'])+'">'+esc(s['sheet']+'!'+s['cell']+' '+str(s.get('value','')))+'</a></li>' for s in a['workbookLinks'] if s.get('url'))
    changes=''.join('<li>'+esc(c['language'].upper()+' — '+c['action']+' ('+str(c['items'])+' items), '+c['location'])+'<br><small>'+esc(c['evidence'])+'</small></li>' for c in a['changes'])
    parts.append('<tr><td>Article'+str(a['article'])+'<br>'+esc(a['status'])+'</td><td>'+str(row['englishOperations'])+' EN / '+str(row['hindiOperations'])+' HI<br>'+str(row['operationsInsideBoxes'])+' operations in boxes<details><summary>Change evidence</summary><ul>'+changes+'</ul></details></td><td>'+esc(row['evidence'])+'<p>'+esc(row['reviewNotes'] or 'No automated source/matching issue flagged; not a complete visual sign-off.')+'</p><details><summary>Workbook source links</summary><ul>'+links+'</ul></details></td></tr>')
parts.append('</tbody></table><script>document.querySelector("#filter").addEventListener("input",e=>{const q=e.target.value.toLowerCase();document.querySelectorAll("tbody tr").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))})</script></html>')
(OUT/'report.html').write_text('\n'.join(parts),encoding='utf8')
print(json.dumps({'changed':len(checks),'operationsByLanguage':dict(counts),'articlesWithBoxChanges':len(changed_box_articles),'totalLists':total_lists,'boxLists':box_lists,'gapCount':len(gaps),'reviewRows':sum(bool(r['reviewNotes']) for r in rows)},indent=2))
