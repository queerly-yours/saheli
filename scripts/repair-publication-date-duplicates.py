"""Remove opening publication labels already represented by the article header.

Default is a read-only preview; --apply stores backups and a detailed audit.
Narrative dates, citations, and dates without usable header metadata are retained.
"""
import argparse
import copy
import hashlib
import html
import importlib.util
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('headers',ROOT/'scripts/audit-article-header-duplicates.py')
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
OUT=ROOT/'article-completion/publication-date-audit'
LABEL=r'(?:(?:English|Saheli)\s+)?News?letter|(?:सहेली\s*)?न्यू[ज़जज़]*\s*लेटर'
MONTHS=[('jan','january','जनवरी'),('feb','february','फ़रवरी','फरवरी'),('mar','march','मार्च'),
        ('apr','april','अप्रैल'),('may','मई'),('jun','june','जून'),('jul','july','जुलाई'),
        ('aug','august','अगस्त'),('sep','sept','september','सितंबर','सितम्बर'),
        ('oct','october','अक्टूबर','अक्तूबर'),('nov','november','नवंबर','नवम्बर'),('dec','december','दिसंबर','दिसम्बर')]

def date_key(text):
    text=re.sub(LABEL,' ',text,flags=re.I).lower()
    for i,names in enumerate(MONTHS):
        for name in sorted(names,key=len,reverse=True):
            text=re.sub(r'(?<!\w)'+re.escape(name)+r'(?!\w)',f' m{i+1} ',text)
    return sorted(re.findall(r'm\d+|\d+',text))

def publication_line(text):
    if len(text)>100 or not re.match(r'^\s*(?:'+LABEL+r')\b',text,re.I):return False
    tail=re.sub(r'^\s*(?:'+LABEL+r')','',text,flags=re.I)
    for names in MONTHS:
        for name in sorted(names,key=len,reverse=True):tail=re.sub(r'(?<!\w)'+re.escape(name)+r'(?!\w)','',tail,flags=re.I)
    return not re.sub(r'[\d\W_]+','',tail,flags=re.UNICODE)

def prune_changed(after,before):
    # Remove only containers emptied by this cleanup, not pre-existing blank blocks.
    if isinstance(after,list):return [v for x,y in zip(after,before) if (v:=prune_changed(x,y)) is not None]
    if not isinstance(after,dict) or after==before:return after
    result={k:prune_changed(v,before[k]) for k,v in after.items()}
    if result.get('type') in ('paragraph','subHeading','paragraphCombo'):
        content=result.get('content',{})
        if isinstance(content,dict) and all(not v or isinstance(v,str) and not v.strip() for v in content.values()):return None
    return result

def run(apply=False):
    OUT.mkdir(exist_ok=True);rows=[];conflicts=[];retained=[];pending=[]
    for meta in h.metadata():
        path=h.ARTICLES/(meta['id']+'.json')
        if not path.exists():continue
        raw=path.read_bytes();before=json.loads(raw);after=copy.deepcopy(before);ops=[]
        for branch,seq in [('sections',after['sections']),*[(f'sectionsByLanguage.{k}',v) for k,v in after.get('sectionsByLanguage',{}).items()]]:
            for lang in ['en','hi']:
                pub=meta.get('publishedDate',{}).get(lang,'')
                valid=bool(re.search(r'\d{4}',pub)) and "CAN'T FIND" not in pub
                for i,node in enumerate(seq[:5]):
                    units=list(h.leaves(node,lang));text=' '.join(t for _,t in units).strip()
                    if not text:continue
                    marked=publication_line(text)
                    # Bare dates are duplicates only when the entire date matches the header.
                    remainder=text
                    for names in MONTHS:
                        for name in sorted(names,key=len,reverse=True):
                            remainder=re.sub(r'(?<!\w)'+re.escape(name)+r'(?!\w)','',remainder,flags=re.I)
                    plain=len(text)<65 and bool(re.search(r'\d{4}',text)) and not re.sub(r'[\d\W_]+','',remainder)
                    plain=plain and date_key(text)==date_key(pub)
                    if meta['id'] in ('Article159','Article236') and not marked:plain=False # Letter/statement issue date.
                    if not valid:
                        if marked:retained.append(dict(article=meta['id'],language=lang,text=text,reason='No usable published date in the header'))
                        continue
                    if marked or plain:
                        if marked and date_key(text) and date_key(text)!=date_key(pub):
                            conflicts.append(dict(article=meta['id'],language=lang,body=text,header=pub))
                        for leaf,old in units:
                            parent=h.at(node,leaf[:-1]);parent[leaf[-1]]=''
                            ops.append(dict(branch=branch,path=[i,*leaf],before=old,after='',reason='Opening publication label already belongs in the header'))
                    # Reviewed mixed line: retain the event date and organiser, remove publication suffix.
                    elif meta['id']=='Article149' and lang=='hi' and i==0 and branch=='sectionsByLanguage.hi':
                        old=node['content']['hi'];new=old.removesuffix(' न्यूज़लेटर, मार्च 1986।')
                        if old!=new:
                            node['content']['hi']=new;ops.append(dict(branch=branch,path=[i,'content','hi'],before=old,after=new,reason='Retain event details and remove publication suffix'))
        if ops:
            after=prune_changed(after,before)
            assert h.protected(before)==h.protected(after),path
            output=(json.dumps(after,ensure_ascii=False,indent=2)+'\n').encode('utf8')
            rows.append(dict(article=meta['id'],operations=ops,beforeSha256=hashlib.sha256(raw).hexdigest(),afterSha256=hashlib.sha256(output).hexdigest()))
            pending.append((path,raw,output))
    report=dict(filesChecked=len(list(h.ARTICLES.glob('*.json'))),articlesChanged=len(rows),textEdits=sum(len(x['operations']) for x in rows),
                headerDateConflicts=conflicts,retainedWithoutHeaderDate=retained,articles=rows)
    if apply:
        backup=OUT/'backups';backup.mkdir(exist_ok=True)
        for path,raw,output in pending:
            assert path.read_bytes()==raw
            assert not (backup/path.name).exists(),'Existing backup; do not overwrite prior work'
        for path,raw,output in pending:
            (backup/path.name).write_bytes(raw);path.write_bytes(output)
        (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        esc=html.escape
        page='<html lang="en"><meta charset="utf-8"><title>Publication date cleanup</title><style>body{font:16px/1.6 system-ui;max-width:1000px;margin:40px auto}li{margin:12px 0}summary{cursor:pointer}</style><h1>Publication date cleanup</h1>'
        page+=f'<p>Checked {report["filesChecked"]} JSON files; updated {len(rows)} articles. Header dates, narrative dates, images, lists, tables and quotations are preserved.</p>'
        page+='<h2>Header date discrepancies for review</h2><p>The existing header date remains. No factual date corrections were inferred.</p><ul>'
        page+=''.join('<li>'+esc(f'{r["article"]} ({r["language"]}): body: {r["body"]}; header: {r["header"]}')+'</li>' for r in conflicts)+'</ul>'
        page+='<h2>Dates retained because the header has no usable date</h2><ul>'+''.join('<li>'+esc(f'{r["article"]} ({r["language"]}): {r["text"]}')+'</li>' for r in retained)+'</ul><h2>Changes</h2>'
        for row in rows:
            page+='<details><summary>'+row['article']+'</summary><ul>'+''.join('<li>'+esc(op['before'])+(' → '+esc(op['after']) if op['after'] else '')+'</li>' for op in row['operations'])+'</ul></details>'
        (OUT/'report.html').write_text(page+'</html>',encoding='utf8')
    else:(OUT/'preview.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k!='articles'},ensure_ascii=False))
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');run(parser.parse_args().apply)
