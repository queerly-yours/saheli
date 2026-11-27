"""Targeted, reviewed box boundaries. Indices refer to the saved pre-fix files."""
import copy, importlib.util, json, re, collections
from pathlib import Path

spec = importlib.util.spec_from_file_location('audit', Path(__file__).with_name('audit-article-boxes.py'))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
OUT = a.OUT / 'range-6-100'
OUT.mkdir(exist_ok=True)
(OUT / 'backups').mkdir(exist_ok=True)
# (first section, exclusive end, placement labels to omit). Bounds were reviewed
# against cached source paragraphs and the counterpart language, not inferred
# from the next marker (Hindi boxes frequently interrupt running prose).
RANGES = {
 6: {'hi': [(12,31,[12])]},
 13: {'en': [(31,34,[31]),(111,115,[111])], 'hi': [(29,31,[]),(102,105,[])]},
 19: {'hi': [(5,7,[5])]},
 27: {'en': [(26,42,[26])], 'hi': [(23,39,[23])]},
 29: {'en': [(47,50,[]),(50,59,[]),(59,64,[]),(64,67,[])],
      'hi': [(20,24,[20]),(32,38,[32]),(43,52,[43]),(52,55,[]),(65,68,[])]},
 32: {'en': [(27,31,[27])], 'hi': [(4,8,[4])]},
 43: {'en': [(39,45,[39])]},
 45: {'en': [(43,50,[43]),(50,61,[50])], 'hi': [(16,21,[16]),(43,55,[43])]},
 56: {'en': [(57,66,[57]),(66,73,[66]),(73,79,[73])], 'hi': [(13,22,[13]),(43,49,[43])]},
 60: {'en': [(12,31,[12])], 'hi': [(7,18,[])]},
 67: {'en': [(12,15,[12]),(15,31,[15])], 'hi': [(11,16,[11]),(16,19,[]),(19,32,[])]},
 83: {'en': [(20,23,[20])], 'hi': [(8,10,[])]},
 98: {'en': [(24,34,[24]),(34,47,[34]),(47,55,[])], 'hi': [(11,19,[11]),(22,29,[22]),(36,43,[])]},
 100: {'en': [(3,4,[])]},
}
IDS = [6,7,8,13,19,27,29,32,43,45,52,56,60,67,69,78,83,98,100]
statuses = {x['id']:x for x in a.read(a.BASE/'article-status.json')}
report = []

def safe_item(item):
    item=copy.deepcopy(item)
    if item['type']=='pullQuote':
        item['type']='paragraph'
        item['class']=(item.get('class','')+' fs-italic').strip()
    assert item['type'] in {'paragraph','paragraphCombo','subHeading','imageCombo','bannerImage','list'}, item['type']
    if item['type']=='list': assert item['style']=='bullet'
    return item

for aid in IDS:
    p=a.DEST/f'Article{aid}.json'
    backup=OUT/'backups'/p.name
    if backup.exists():
        raise RuntimeError('Already applied: use the saved report rather than applying original indices twice')
    original=a.read(p); d=copy.deepcopy(original)
    changes=[]; removed={'en':[],'hi':[]}
    for lang in ['en','hi']:
        ss=d['sections'] if lang=='en' else d['sectionsByLanguage']['hi']
        # Article6's OCR merged the boxed conference report with following body text.
        if aid==6 and lang=='en':
            value=ss[2]['content']['en']; end=value.index('http://vww.10iwhmindia.org)')+len('http://vww.10iwhmindia.org)')
            boxed=copy.deepcopy(ss[2]); boxed['content']['en']=value[:end]
            body=copy.deepcopy(ss[2]); body['content']['en']=value[end:]
            ss[2:3]=[{'type':'customYellowBox','items':[boxed]},body]
            changes.append({'language':lang,'evidence':'Conference heading through full-declaration reference; following UNMET EXPECTATIONS body excluded'})
        for start,end,markers in reversed(RANGES.get(aid,{}).get(lang,[])):
            chosen=[ss[i] for i in range(start,end) if i not in markers]
            removed[lang].extend(a.text(ss[i],lang) for i in markers)
            if len(chosen)==1 and chosen[0]['type']=='customYellowBox': box=chosen[0]
            else: box={'type':'customYellowBox','items':[safe_item(x) for x in chosen]}
            ss[start:end]=[box]
            changes.append({'language':lang,'originalSectionRange':[start,end], 'evidence':'Reviewed source marker/heading and corresponding language passage'})
        # Recover exact bounded source boxes previously blocked by pullQuote type.
        if lang=='hi':
            status=statuses[aid]; mid=re.search(r'/d/([^/]+)',status['hindiSource'])[1]
            doc=a.BASE/'hindi'/(mid+'.docx'); ps,groups=a.document(doc)
            span=status['hindiParagraphRange']
            for g in groups:
                if g['start']<span[0] or g['end']>span[1]:continue
                source=[a.ptext(ps[i]) for i in range(g['start'],g['end']) if a.ptext(ps[i])]
                target=a.norm(''.join(source)); matches=[]
                for start in range(len(ss)):
                    t=''
                    for end in range(start,len(ss)):
                        t+=a.norm(a.text(ss[end],lang))
                        if t==target: matches.append((start,end+1));break
                        if len(t)>len(target):break
                if len(matches)!=1:continue
                start,end=matches[0]
                if any(x['type']=='customYellowBox' for x in ss[start:end]):continue
                ss[start:end]=[{'type':'customYellowBox','items':[safe_item(x) for x in ss[start:end]]}]
                changes.append({'language':lang,'source':str(doc),'paragraphs':[g['start'],g['end']], 'evidence':g['reason']})
        if aid==29 and lang=='hi':
            index=next(i for i,x in enumerate(ss) if a.text(x,lang).startswith('लगभग 40 प्रतिनिधियों'))
            continuation=ss.pop(index)
            box=next(x for x in ss if x['type']=='customYellowBox' and a.text(x,lang).startswith('न्याय की मांग'))
            box['items'].append(continuation)
            changes.append({'language':lang,'evidence':'Restored displaced Delhi protest continuation using the complete English passage'})
        old=original['sections'] if lang=='en' else original['sectionsByLanguage']['hi']
        # Exact character accounting allows only recorded editorial labels to disappear.
        before=collections.Counter(a.norm(''.join(a.text(x,lang) for x in old)))
        after=collections.Counter(a.norm(''.join(a.text(x,lang) for x in ss)))
        assert before==after+collections.Counter(a.norm(''.join(removed[lang]))),(aid,lang,'text changed')
    assert d!=original, ('No change',aid)
    backup.write_bytes(p.read_bytes())
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    report.append({'article':aid,'changes':changes,'removedPlacementLabels':removed,
      'boxesEn':sum(x['type']=='customYellowBox' for x in d['sections']),
      'boxesHi':sum(x['type']=='customYellowBox' for x in d['sectionsByLanguage']['hi'])})
(OUT/'fixes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({'articlesFixed':len(report),'boxOperations':sum(len(x['changes']) for x in report)},indent=2))
