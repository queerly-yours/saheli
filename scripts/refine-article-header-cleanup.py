"""Apply reviewed layout refinements after header-duplicate cleanup."""
import copy
import hashlib
import importlib.util
import json

spec=importlib.util.spec_from_file_location('headers',__file__.replace('refine-article-header-cleanup.py','audit-article-header-duplicates.py'))
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)

def main():
    output=a.OUT/'refinements.json'
    assert not output.exists(), 'Refinements already applied'
    documents={};operations=[]
    def load(article):
        if article not in documents:documents[article]=a.read(a.ARTICLES/(article+'.json'))
        return documents[article]
    def edit(article,branch,start,count,replacement,reason):
        seq=a.branch_data(load(article),branch)
        operations.append(dict(article=article,branch=branch,start=start,before=copy.deepcopy(seq[start:start+count]),after=copy.deepcopy(replacement),reason=reason))
        seq[start:start+count]=replacement
    # These are narrative references, not new section headings. Join their sentence fragments.
    for number,start in [(160,1),(412,7)]:
        article=f'Article{number}';seq=load(article)['sections'];parts=seq[start:start+3]
        assert [x['type'] for x in parts]==['paragraph','subHeading','paragraph']
        text=''.join(x['content']['en'] for x in parts)
        edit(article,'sections',start,3,[{'type':'paragraph','content':{'en':text}}],
             'Join a sentence split by an incorrectly promoted title reference; preserve every word')
    # Session/gallery labels remain, but need not repeat the entire article title.
    for number in [498,499,500]:
        article=f'Article{number}';data=load(article)
        for i in reversed(range(len(data['sections']))):
            node=data['sections'][i];text=node.get('content',{});text=text.get('en','') if isinstance(text,dict) else ''
            if isinstance(text,str) and text.startswith('Glimpses from Session ') and ':' in text:
                updated=copy.deepcopy(node);updated['content']['en']=text.split(':',1)[0]
                edit(article,'sections',i,1,[updated],'Keep gallery label and remove repeated article title')
        seq=data['sectionsByLanguage']['hi']
        indices={498:[41,42],499:[45,78,117],500:[32,81]}[number]
        for i in reversed(indices):
            assert 'स्वायत्त' in seq[i]['content']['hi']
            edit(article,'sectionsByLanguage.hi',i,1,[],'Remove repeated running title beside the retained session/gallery label')
    data=load('Article299');seq=data['sectionsByLanguage']['hi']
    assert seq[123]['content']['hi']=='1. सीएए-एनआरसी-एनपीआर के ख़िलाफ़ आंदोलन'
    edit('Article299','sectionsByLanguage.hi',123,1,[],'Remove repeated article title before the image-caption appendix')
    # Dates retained from composite title blocks should read as dates, not as section headings.
    for number in [13,72,74,462,468]:
        article=f'Article{number}';data=load(article)
        for branch in ['sections']+(['sectionsByLanguage.hi'] if number==468 else []):
            node=a.branch_data(data,branch)[0]
            assert node['type']=='subHeading'
            replacement=copy.deepcopy(node);replacement['type']='paragraph'
            edit(article,branch,0,1,[replacement],'Render the retained date as a paragraph')
    report=a.read(a.OUT/'report.json');rows={x['article']:x for x in report['articles']}
    pending=[]
    for article,data in documents.items():
        path=a.ARTICLES/(article+'.json');before=a.read(path)
        assert a.protected(before)==a.protected(data),article
        if article not in rows:
            raw=path.read_bytes()
            backup=a.OUT/'backups'/path.name
            assert not backup.exists()
            backup.write_bytes(raw)
            row=dict(article=article,languages=['hi'],edits=0,beforeSha256=hashlib.sha256(raw).hexdigest())
            rows[article]=row;report['articles'].append(row)
        content=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode('utf8')
        rows[article]['afterSha256']=hashlib.sha256(content).hexdigest()
        rows[article]['refinements']=sum(x['article']==article for x in operations)
        pending.append((path,content))
    for path,content in pending:path.write_bytes(content)
    output.write_text(json.dumps(operations,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    report['layoutRefinements']=len(operations)
    report['articlesChanged']=len(report['articles'])
    (a.OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Layout refinements:',len(operations))

if __name__=='__main__':main()
