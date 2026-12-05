"""Report source coverage honestly: matching is evidence, not editorial sign-off."""
import collections
import csv
import html
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'article-completion/editorial-review/full-proofreading'
rows=json.loads((OUT/'comparison.json').read_text(encoding='utf-8'))
corrections=json.loads((OUT/'applied-corrections.json').read_text(encoding='utf-8'))
restricted=json.loads((OUT/'restricted-sources.json').read_text(encoding='utf-8-sig'))
fixes={r['article']:r['changes'] for r in corrections}
pages=OUT/'articles';pages.mkdir(exist_ok=True)
esc=lambda x:html.escape(str(x))
css='body{font:16px/1.6 system-ui,sans-serif;max-width:1100px;margin:32px auto;padding:0 20px;color:#25212a}h1,h2{color:#71489a}table{border-collapse:collapse;width:100%}th,td{padding:9px;border:1px solid #ddd;text-align:left;vertical-align:top}input{padding:12px;width:95%;margin:12px 0}details{border:1px solid #ddd;border-radius:6px;margin:12px 0;padding:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}.note{background:#fff2ca;padding:16px}.old{color:#9c2828}.new{color:#21633d}small{color:#555}'
by_article=collections.defaultdict(list)
summary=[]
for row in rows:
    by_article[row['article']].append(row)
    counts=collections.Counter(u['status'] for u in row['units'])
    unresolved=[u for u in row['units'] if u['status'] not in ('exact','typography-only','nonverbal')]
    # Even exact OCR matches need checking against page images.
    pdf_units=sum(u.get('kind','').startswith('pdf') for u in row['units'])
    numeric=sum(u['status']=='nonverbal' and any(c.isdigit() for c in u['text']) for u in row['units'])
    if not row['wordAvailable'] and not row['pdfAvailable']:status='Source unavailable in this language'
    elif unresolved:status='Unresolved source differences'
    elif pdf_units:status='Text matched; PDF visual review pending'
    elif numeric:status='Prose matched; numeric/table review pending'
    else:status='Word text matched; editorial sign-off pending'
    summary.append({'article':row['article'],'language':row['language'],'status':status,
        'wordAvailable':row['wordAvailable'],'pdfAvailable':row['pdfAvailable'],
        'textUnits':len(row['units']),'exactMatches':counts['exact'],'typographyOnly':counts['typography-only'],
        'unresolvedUnits':len(unresolved),'numericUnits':numeric,
        'headerDifferences':sum(u['status'] not in ('exact','typography-only') for u in row.get('headers',[])),
        'corrections':sum(c['language']==row['language'] for c in fixes.get(row['article'],[]))})

for article, versions in by_article.items():
    parts=[f'<!doctype html><meta charset="utf-8"><title>{article} proofreading</title><style>{css}</style>',
           '<a href="../report.html">All articles</a>',f'<h1>{article}: proofreading evidence</h1>',
           '<p class="note">This is a source-comparison record, not a completed editorial sign-off. Word is preferred; PDFs are fallback evidence. OCR differences need visual confirmation. No website text was used as a proofing master.</p>']
    for version in versions:
        lang=version['language'];stats=next(s for s in summary if s['article']==article and s['language']==lang)
        parts+=[f'<h2>{"English" if lang=="en" else "Hindi"}</h2><p>{esc(stats["status"])}</p>',
                '<p>Sources: '+ ' · '.join(f'<a href="{esc(u)}">Source {i+1}</a>' for i,u in enumerate(version['sourceLinks']))+'</p>']
        changed=[c for c in fixes.get(article,[]) if c['language']==lang]
        parts.append(f'<h3>Applied corrections ({len(changed)})</h3>')
        for c in changed:
            parts.append(f'<details><summary>{esc(c["basis"])}</summary><p class="old">Before: {esc(c["before"])}</p><p class="new">After: {esc(c["after"])}</p><small>{esc(c.get("source",""))} {esc(c.get("locator",""))}</small></details>')
        parts.append('<h3>Title and subtitle comparison</h3>')
        for u in version.get('headers',[]):
            parts.append(f'<details><summary>{esc(u["type"])}: {esc(u["status"])}</summary><pre>{esc(u["text"])}</pre><pre>{esc(u.get("sourceText","No confident source match"))}</pre></details>')
        parts.append('<h3>Remaining text checks</h3>')
        for i,u in enumerate(version['units']):
            if u['status'] in ('exact','typography-only'):continue
            if u['status']=='nonverbal' and not any(c.isdigit() for c in u['text']):continue
            parts.append(f'<details><summary>Unit {i+1}: {esc(u["status"])} — {esc(u["text"][:85])}</summary><small>JSON path: {esc(u["paths"])}<br>Source: {esc(u.get("source",""))} {esc(u.get("locator",""))}</small><p>Article:</p><pre>{esc(u["text"])}</pre><p>Source candidate:</p><pre>{esc(u.get("sourceText","No confident match. A manual source review is required."))}</pre></details>')
    (pages/(article+'.html')).write_text(''.join(parts),encoding='utf-8')

statuses=dict(collections.Counter(r['status'] for r in summary))
result={'date':'2026-12-04','status':'INCOMPLETE — source comparison and reviewed corrections; full editorial proofreading remains pending',
        'articlesCompared':len(by_article),'languageVersionsCompared':len(rows),'articlesCorrected':len(corrections),
        'textCorrections':sum(len(r['changes']) for r in corrections),'statusCounts':statuses,
        'missingCatalogueArticle':'Article446','excludedNoncanonicalCopy':'Article331 copy.json',
        'limitations':['Not all source paragraphs/pages have been manually proofread.',
            '24 previously uncached Word masters were recovered through Chrome. Three Word masters and the first-four-years PDF still require access in both Saheli and Swapnil profiles.',
            'Some Hindi translations have no accessible same-language source.',
            'Some source masters and PDF text layers contain errors; these were not blindly copied.',
            'Numbers, tables, unclear scans, and unmatched passages remain explicitly flagged.'],
        'restrictedSources':restricted,'articles':summary}
(OUT/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
with (OUT/'article-status.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=summary[0].keys());w.writeheader();w.writerows(summary)
parts=[f'<!doctype html><meta charset="utf-8"><title>Saheli proofreading report</title><style>{css}</style>',
 '<h1>Word-first / PDF-fallback proofreading</h1><p>4 December 2026</p>',
 '<p class="note"><strong>Full proofreading is not complete.</strong> Every existing canonical article was included in the source-comparison pass. Exact matches and typography equivalents are evidence, not a claim that every page was manually proofread.</p>',
 f'<p>{len(by_article)} articles · {len(rows)} language versions · {len(corrections)} articles corrected · {result["textCorrections"]} corrected text fields.</p>',
 '<h2>Source coverage and remaining work</h2><ul>'+''.join(f'<li>{esc(k)}: {v}</li>' for k,v in statuses.items())+'</ul>',
 '<p>Article446 has no content JSON. The noncanonical Article331 copy was excluded. Source conflicts, unavailable masters, and unclear OCR remain pending.</p>',
 '<p><a href="article-status.csv">Download article status CSV</a> · <a href="report.json">Machine-readable report</a> · <a href="applied-corrections.json">Correction log</a></p>',
 '<h2>Sources requiring access</h2><ul>'+''.join(f'<li><a href="https://drive.google.com/file/d/{esc(r["sourceId"])}/view">Source {i+1}</a>: {esc(", ".join(r["affectedVersions"]))}</li>' for i,r in enumerate(restricted))+'</ul>',
 '<h2>Article-by-article report</h2><input id="filter" placeholder="Filter by article, language, or status" aria-label="Filter report"><table><thead><tr><th>Article</th><th>Language</th><th>Status</th><th>Corrections</th><th>Unresolved units</th></tr></thead><tbody>']
for r in summary:
    parts.append(f'<tr><td><a href="articles/{r["article"]}.html">{r["article"]}</a></td><td>{r["language"]}</td><td>{esc(r["status"])}</td><td>{r["corrections"]}</td><td>{r["unresolvedUnits"]}</td></tr>')
parts.append('</tbody></table><script>document.querySelector("#filter").addEventListener("input",e=>{let q=e.target.value.toLowerCase();document.querySelectorAll("tbody tr").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))})</script>')
(OUT/'report.html').write_text(''.join(parts),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='articles'},ensure_ascii=False))
