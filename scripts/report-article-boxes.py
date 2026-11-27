"""Produce an honest article/source coverage report, separate from edit counts."""
import csv, hashlib, html, importlib.util, json, re, zipfile
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'article-completion';OUT=BASE/'box-audit'
spec=importlib.util.spec_from_file_location('boxes',ROOT/'scripts/audit-article-boxes.py');b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
audit=b.read(OUT/'audit.json');sources=b.read(OUT/'source-access.json');catalog={int(x['id'].replace('Article','')):x for x in b.read(ROOT/'src/assets/articles-summary.json')}
targeted={}
for target_file in sorted(OUT.glob('range-*/fixes.json')):
 for r in b.read(target_file):targeted[r['article']]={**r,'reportPath':target_file.parent.name+'/report.txt'}
try:import pymupdf
except ImportError:pymupdf=None
cache={}
for source in sources:
 checks=[]
 for name in source['localFiles']:
  if name not in cache:
   p=Path(name);check={'path':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'visualReviewComplete':False}
   try:
    if p.suffix.lower()=='.docx':
     ps,groups=b.document(p);check.update({'inspection':'DOCX text and explicit box structure scanned','paragraphs':len(ps),'boundedBoxCandidates':len(groups)})
    elif pymupdf:
     pdf=pymupdf.open(p);chars=sum(len(page.get_text()) for page in pdf);check.update({'inspection':'PDF text extracted; visual box boundaries not fully reviewed','pages':len(pdf),'textCharacters':chars});pdf.close()
    else:check['inspection']='PDF available; reader unavailable'
   except Exception as e:check['inspection']='Local read failed: '+str(e)
   cache[name]=check
  checks.append(cache[name])
 source['localInspection']=checks
 source['layoutVerified']=False
(OUT/'source-access.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
rows=[]
for r in audit['articles']:
 aid=r['article'];c=catalog.get(aid,{});linked=[s for s in sources if aid in s['articles']];converted=[x for x in audit['conversions'] if x['article']==aid]
 reasons=list(r['unresolvedMarkers'])
 unmatched=[x for x in r['boxEvidence'] if x.get('result')!='converted']
 if aid in targeted:
  reasons=[]
  unmatched=[]
  r['changed']=r['changed'] or targeted[aid].get('changed',True)
  reasons.append(targeted[aid].get('reviewResolution','Known box issues repaired in a follow-up')+'; see '+targeted[aid]['reportPath'])
  if aid==6:reasons.append('English OCR text still needs proofreading against the original scan')
  if aid==13:reasons.append('Fireman callout end inferred from the following condolence messages; needs visual confirmation')
 if unmatched:reasons.append(f'{len(unmatched)} bounded source boxes could not be safely aligned/rendered')
 absent=sum(not s['localFiles'] for s in linked)
 if absent:reasons.append(f'{absent} linked sources not locally available')
 if linked:reasons.append('Full visual review of every linked PDF/document is not complete')
 else:reasons.append('No mapped PDF/document source; cannot confirm box completeness')
 row={'article':'Article'+str(aid),'title_en':c.get('title',{}).get('en',''),'title_hi':c.get('title',{}).get('hi',''),'action':'Changed' if r['changed'] else 'Untouched','verification':'Unsure','confirmed_boxes_converted_en':sum(x['language']=='en' for x in converted),'confirmed_boxes_converted_hi':sum(x['language']=='hi' for x in converted),'existing_boxes_en':r['existingBoxesEn'],'existing_boxes_hi':r['existingBoxesHi'],'linked_sources':len(linked),'local_sources':len(linked)-absent,'remaining_questions':' | '.join(reasons),'conversion_evidence':' | '.join(f"{x['language']}: {Path(x['source']).name}, paragraphs {x['paragraphs'][0]}–{x['paragraphs'][1]-1}; {x['evidence']}" for x in converted)}
 rows.append(row)
def csvfile(name,entries):
 if not entries:return
 with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(entries[0]));writer.writeheader();writer.writerows(entries)
csvfile('article-report.csv',rows)
csvfile('untouched-articles.csv',[r for r in rows if r['action']=='Untouched'])
csvfile('unsure-articles.csv',[r for r in rows if r['verification']=='Unsure'])
remaining_ids={r['article'] for r in audit['articles'] if r['article'] not in targeted and (r['unresolvedMarkers'] or any(x.get('result')!='converted' for x in r['boxEvidence']))}
csvfile('doubtful-articles.csv',[r for r in rows if int(r['article'].replace('Article','')) in remaining_ids])
if not remaining_ids:
 with (OUT/'doubtful-articles.csv').open('w',encoding='utf-8-sig',newline='') as f:csv.DictWriter(f,fieldnames=list(rows[0])).writeheader()
csvfile('completed-conversions.csv',[{'article':'Article'+str(c['article']),'language':c['language'],'source':c['source'],'source_paragraph_start_zero_based':c['paragraphs'][0],'source_paragraph_end_exclusive':c['paragraphs'][1],'evidence':c['evidence'],'first_text':c['preview'][0] if c['preview'] else ''} for c in audit['conversions']])
csvfile('source-report.csv',[{'source_id':s['id'],'url':s['url'],'titles':' | '.join(s['titles']),'articles':', '.join('Article'+str(i) for i in s['articles']),'access':s['access'],'local_files':' | '.join(s['localFiles']),'inspection':' | '.join(x['inspection'] for x in s['localInspection']),'full_visual_verification':'No'} for s in sources])
summary={'articlesAudited':len(rows),'fullyVerifiedCompletedArticles':0,'articlesChanged':sum(r['action']=='Changed' for r in rows),'untouchedArticles':sum(r['action']=='Untouched' for r in rows),'unsureArticles':len(rows),'confirmedBoxConversions':len(audit['conversions']),'sourceLinksChecked':len(sources),'localSources':sum(bool(s['localFiles']) for s in sources),'localFilesStructurallyInspected':len(cache),'accessResults':dict(Counter(s['access'] for s in sources))}
(OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
esc=lambda x:html.escape(str(x),quote=True)
tr=''.join('<tr data-action="'+r['action']+'"><td>'+esc(r['article'])+'</td><td>'+esc(r['title_en'])+'</td><td>'+esc(r['action'])+'</td><td>Unsure</td><td>'+str(r['confirmed_boxes_converted_en'])+' / '+str(r['confirmed_boxes_converted_hi'])+'</td><td>'+esc(r['remaining_questions'])+'</td></tr>' for r in rows)
page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Saheli box audit</title><style>body{font:16px/1.5 system-ui;color:#242424;background:#faf8f0;margin:32px auto;max-width:1400px;padding:0 20px}h1{margin-bottom:8px}.notice{background:#fff2c8;border-left:4px solid #9a7519;padding:16px}table{border-collapse:collapse;width:100%;background:white;font-size:14px}th,td{text-align:left;border-bottom:1px solid #ddd;padding:12px;vertical-align:top}th{background:#efe9d9;position:sticky;top:0}input,select{font:inherit;padding:8px;margin:16px 12px 16px 0}.scroll{overflow:auto}a{color:#744b82}</style><h1>Saheli article box audit</h1><p>Canonical JSON type: <code>customYellowBox</code>. Scope: all 513 article JSON files and all 352 mapped PDF/document links.</p><div class="notice"><strong>Not a complete visual verification.</strong> Confirmed source-backed conversions are complete. No article is labelled fully completed, because every linked source has not received a complete visual review. “Untouched” describes file edits, not approval. Untouched and unsure counts overlap.</div>'''
page+=f'<p><strong>{summary["confirmedBoxConversions"]} confirmed boxes converted · {summary["articlesChanged"]} files changed · {summary["untouchedArticles"]} files untouched · 0 articles fully verified</strong></p>'
if targeted:
 links=' · '.join(f'<a href="{esc(p)}">{esc(p.split("/")[0])} results</a>' for p in sorted({x['reportPath'] for x in targeted.values()}))
 page+=f'<p>Follow-up: box issues reviewed in {len(targeted)} articles ({sum(x.get("changed",True) for x in targeted.values())} files edited; remaining entries were incorrect source matches). {links}. These edits are additional to the initial confirmed-conversion count above.</p>'
page+='<p><a href="article-report.csv">All articles CSV</a> · <a href="completed-conversions.csv">Completed conversions</a> · <a href="untouched-articles.csv">Untouched articles</a> · <a href="unsure-articles.csv">Unsure articles</a> · <a href="source-report.csv">Source coverage</a></p><label>Find article <input id="search" placeholder="ID, title or issue"></label><label>Edits <select id="action"><option>All</option><option>Changed</option><option>Untouched</option></select></label><p id="count"></p><div class="scroll"><table><thead><tr><th>Article</th><th>Title</th><th>Edits</th><th>Verification</th><th>Boxes added EN / HI</th><th>Remaining questions</th></tr></thead><tbody>'+tr+'</tbody></table></div>'
page+='''<script>const rows=[...document.querySelectorAll('tbody tr')],search=document.getElementById('search'),action=document.getElementById('action');function filter(){let n=0;for(const row of rows){const show=row.textContent.toLowerCase().includes(search.value.toLowerCase())&&(action.value==='All'||row.dataset.action===action.value);row.hidden=!show;if(show)n++;}document.getElementById('count').textContent=n+' articles shown';}search.addEventListener('input',filter);action.addEventListener('change',filter);filter();</script></html>'''
(OUT/'report.html').write_text(page,encoding='utf8');print(json.dumps(summary,indent=2))
