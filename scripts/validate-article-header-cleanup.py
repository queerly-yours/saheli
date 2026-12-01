"""Validate the reviewed cleanup against backups and write its readable report."""
import copy
import hashlib
import html
import importlib.util
import json
from collections import Counter

spec=importlib.util.spec_from_file_location('headers',__file__.replace('validate-article-header-cleanup.py','audit-article-header-duplicates.py'))
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)

def main():
    report=a.read(a.OUT/'report.json');plan=a.read(a.OUT/'reviewed-plan.json')['operations']
    refinements=a.read(a.OUT/'refinements.json')
    all_files=list(a.ARTICLES.glob('*.json'))
    for path in all_files:
        data=a.read(path)
        assert isinstance(data['sections'],list),path
        for lang,seq in data.get('sectionsByLanguage',{}).items():assert isinstance(seq,list),(path,lang)
    for row in report['articles']:
        article=row['article'];raw=(a.OUT/'backups'/(article+'.json')).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==row['beforeSha256']
        before=json.loads(raw);expected=copy.deepcopy(before)
        operations=[x for x in plan if x['article']==article]
        for op in operations:
            parent=a.at(a.branch_data(expected,op['branch']),op['path'][:-1]);key=op['path'][-1]
            assert parent[key]==op['before'];parent[key]=op['after']
        if operations:expected=a.prune(expected)
        adjustments=[x for x in refinements if x['article']==article]
        for op in adjustments:
            seq=a.branch_data(expected,op['branch']);start=op['start'];length=len(op['before'])
            assert seq[start:start+length]==op['before'],(article,start)
            seq[start:start+length]=op['after']
        path=a.ARTICLES/(article+'.json');actual=a.read(path)
        assert actual==expected,article
        assert a.protected(actual)==a.protected(before),article
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row['afterSha256'],article
        row['languages']=sorted(set(row['languages'])|{x['branch'].split('.')[-1] if x['branch']!='sections' else 'en' for x in adjustments})
    # Regression cases: a real subheading, an inline title reference and a letter salutation survive.
    six=a.read(a.ARTICLES/'Article6.json')
    assert six['sections'][0]['content']['en'].startswith('The 10th IWHM held')
    assert any(x.get('content',{}).get('en')=='EARLY BEGINNINGS OF THE IWHM' for x in six['sections'])
    for number in [148,460]:
        path=a.ARTICLES/f'Article{number}.json';backup=a.OUT/'backups'/path.name
        if backup.exists():
            old=[t for _,t in a.leaves(a.read(backup)['sectionsByLanguage']['hi'],'hi') if t.strip()]
            new=[t for _,t in a.leaves(a.read(path)['sectionsByLanguage']['hi'],'hi') if t.strip()]
            assert new==old,number
    changed={x['article'] for x in report['articles']}
    report['unchanged']=sorted((p.stem for p in all_files if p.stem not in changed),key=lambda x:int(x.split('Article')[1].split()[0]))
    report['languageCounts']={lang:sum(lang in x['languages'] for x in report['articles']) for lang in ['en','hi']}
    report['validation']={'allJsonFilesParse':len(all_files),'changedFilesMatchReviewedEdits':len(changed),
                          'allImagesListsPullQuotesTablesPreserved':True,'representativeNarrativeAndHeadingChecks':'passed'}
    (a.OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    esc=html.escape;rows=[]
    for row in sorted(report['articles'],key=lambda x:int(x['article'].split('Article')[1])):
        changes=[x for x in plan if x['article']==row['article']]
        details=''.join('<li><b>'+esc(x['path'][-1])+'</b> '+esc(x['before'][:260])+('…' if len(x['before'])>260 else '')+
                        ('<br><small>Retained: '+esc(x['after'][:180])+'</small>' if x['after'] else '')+'</li>' for x in changes)
        details+=''.join('<li>'+esc(x['reason'])+'</li>' for x in refinements if x['article']==row['article'])
        rows.append('<details><summary>'+esc(row['article'])+' — '+', '.join(row['languages'])+'; '+str(row['edits'])+' text edits'+
                    ('; '+str(row['refinements'])+' layout refinements' if row.get('refinements') else '')+'</summary><ul>'+details+'</ul></details>')
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Article title and subtitle cleanup</title>
<style>body{font:16px/1.6 system-ui;max-width:1000px;margin:40px auto;padding:0 24px;color:#272727}h1{line-height:1.2}details{border-bottom:1px solid #ddd;padding:10px}summary{cursor:pointer;font-weight:600}small{color:#555}li{margin:12px 0}input{width:100%;box-sizing:border-box;padding:12px;font:inherit;margin:20px 0}</style>
<h1>Article title and subtitle cleanup</h1>'''
    page+=f'<p>Audited {len(all_files)} JSON files: 513 article files and one backup copy. Updated {len(changed)} articles; {len(report["unchanged"])} files unchanged.</p>'
    page+='<p>English: '+str(report['languageCounts']['en'])+' articles updated. Hindi: '+str(report['languageCounts']['hi'])+' articles updated. '+str(report['edits'])+' reviewed text edits and '+str(report['layoutRefinements'])+' layout refinements.</p>'
    page+='<p>Removed duplicated body titles/subtitles, including split and inline headings. Preserved genuine section headings, prose references, letter subjects/salutations, dates, source-document headings and slogans. Images, lists, pull quotes and tables are unchanged.</p>'
    page+='<p><strong>Unavailable:</strong> Article446 is listed in the catalogue, but its JSON file is missing. Its content could not be audited.</p>'
    page+='<p>Validation passed: all JSON files parse; all modified files match the reviewed edits; protected media and structured content remain unchanged.</p>'
    page+='<h2>Unchanged files</h2><p>'+esc(', '.join(report['unchanged']))+'</p><h2>Changes by article</h2><input aria-label="Filter articles" placeholder="Filter by article ID or text" oninput="document.querySelectorAll(\'details\').forEach(d=>d.hidden=!d.textContent.toLowerCase().includes(this.value.toLowerCase()))">'
    page+=''.join(rows)+'</html>'
    (a.OUT/'report.html').write_text(page,encoding='utf8')
    print(json.dumps({'changed':len(changed),'languageCounts':report['languageCounts'],'validation':report['validation']},ensure_ascii=False))

if __name__=='__main__':main()
