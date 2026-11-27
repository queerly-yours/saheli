"""Reviewed box repairs; original indices are guarded by pre-edit snapshots."""
import collections, copy, importlib.util, json, re
from pathlib import Path

spec=importlib.util.spec_from_file_location('audit',Path(__file__).with_name('audit-article-boxes.py'))
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
OUT=a.OUT/'range-101-200'
RANGES={
110:{'en':[(56,61,[56]),(61,68,[61]),(68,77,[68]),(77,97,[77]),(97,113,[97])], 'hi':[(27,35,[])]},
150:{'en':[(35,51,[35])], 'hi':[(33,48,[])]},
154:{'hi':[(11,13,[11])]},
162:{'en':[(25,35,[25])], 'hi':[(21,32,[21])]},
164:{'hi':[(29,36,[29])]},
174:{'en':[(18,23,[18])]},
176:{'en':[(39,47,[39])], 'hi':[(38,46,[])]},
182:{'en':[(9,14,[])]},
185:{'en':[(14,23,[14])], 'hi':[(11,13,[])]},
187:{'hi':[(11,22,[11])]},
199:{'en':[(5,10,[]),(10,11,[]),(11,12,[]),(12,13,[]),(13,14,[]),(14,15,[])],
     'hi':[(3,9,[3]),(9,11,[9]),(11,13,[11]),(13,15,[13]),(15,17,[15]),(17,19,[17])]},
}
SUPPORTED={'paragraph','paragraphCombo','subHeading','imageCombo','bannerImage','list'}
def safe_item(x):
    x=copy.deepcopy(x)
    if x['type']=='pullQuote':
        x['type']='paragraph';x['class']=(x.get('class','')+' fs-italic').strip()
    assert x['type'] in SUPPORTED,x['type']
    if x['type']=='list':assert x['style']=='bullet'
    return x

def sections(d,lang):return d['sections'] if lang=='en' else d['sectionsByLanguage']['hi']

def main():
    if (OUT/'fixes.json').exists():raise RuntimeError('Already applied; refusing to reuse original section indices')
    OUT.mkdir(exist_ok=True);(OUT/'backups').mkdir(exist_ok=True)
    statuses={x['id']:x for x in a.read(a.BASE/'article-status.json')}
    changes_to_write=[];report=[];checks=[]
    for aid in range(101,201):
        p=a.DEST/f'Article{aid}.json';original=a.read(p);d=copy.deepcopy(original)
        changes=[];removed={'en':[],'hi':[]};unmatched=[]
        for lang in ['en','hi']:
            ss=sections(d,lang)
            for start,end,markers in reversed(RANGES.get(aid,{}).get(lang,[])):
                chosen=[ss[i] for i in range(start,end) if i not in markers]
                removed[lang].extend(a.text(ss[i],lang) for i in markers)
                if len(chosen)==1 and chosen[0]['type']=='customYellowBox':box=chosen[0]
                else:box={'type':'customYellowBox','items':[safe_item(x) for x in chosen]}
                ss[start:end]=[box]
                changes.append({'language':lang,'originalSectionRange':[start,end],
                    'evidence':'Reviewed heading/placement marker and bounded passage in cached source or corresponding language'})
            if lang=='hi':
                st=statuses[aid];m=re.search(r'/d/([^/]+)',st.get('hindiSource',''))
                doc=a.BASE/'hindi'/(m[1]+'.docx') if m else None
                if doc and doc.exists():
                    ps,groups=a.document(doc);span=st.get('hindiParagraphRange',[0,len(ps)])
                    for g in groups:
                        if g['start']<span[0] or g['end']>span[1]:continue
                        source=[a.ptext(ps[i]) for i in range(g['start'],g['end']) if a.ptext(ps[i])]
                        target=a.norm(''.join(source));matches=[]
                        for start in range(len(ss)):
                            t=''
                            for end in range(start,len(ss)):
                                t+=a.norm(a.text(ss[end],lang))
                                if t==target:matches.append((start,end+1));break
                                if len(t)>len(target):break
                        if len(matches)!=1:
                            # A source group can already be contained in a reviewed larger box.
                            if not any(x['type']=='customYellowBox' and target in a.norm(a.text(x,lang)) for x in ss):
                                unmatched.append({'language':lang,'paragraphs':[g['start'],g['end']],'source':str(doc)})
                            continue
                        start,end=matches[0]
                        if any(x['type']=='customYellowBox' for x in ss[start:end]):continue
                        ss[start:end]=[{'type':'customYellowBox','items':[safe_item(x) for x in ss[start:end]]}]
                        changes.append({'language':lang,'source':str(doc),'paragraphs':[g['start'],g['end']],'evidence':g['reason']})
            # Exact order and wording preserved, apart from recorded placement labels.
            deleted={i for _,_,markers in RANGES.get(aid,{}).get(lang,[]) for i in markers}
            expected=''.join(a.text(x,lang) for i,x in enumerate(sections(original,lang)) if i not in deleted)
            actual=''.join(a.text(x,lang) for x in ss)
            assert actual==expected,(aid,lang,'Content/order changed')
            for x in ss:
                if x['type']=='customYellowBox':
                    for child in x['items']:safe_item(child)
        markers=[lang for lang in ['en','hi'] for x in sections(d,lang)
                 if x['type']!='customYellowBox' and re.match(r'^(?:BOX(?:\s|:|$)|बॉक्स|बाक्स)',a.text(x,lang).strip(),re.I)]
        checks.append({'article':aid,'unboxedMarkers':markers,'unmatchedSourceBoxes':unmatched})
        if d!=original:
            changes_to_write.append((p,d))
            report.append({'article':aid,'changes':changes,'removedPlacementLabels':removed,
                'boxesEn':sum(x['type']=='customYellowBox' for x in d['sections']),
                'boxesHi':sum(x['type']=='customYellowBox' for x in d['sectionsByLanguage']['hi'])})
    assert not any(x['unboxedMarkers'] for x in checks),checks
    for p,d in changes_to_write:
        (OUT/'backups'/p.name).write_bytes(p.read_bytes())
        p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (OUT/'fixes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (OUT/'validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'articlesChecked':len(checks),'articlesChanged':[x['article'] for x in report],
        'boxOperations':sum(len(x['changes']) for x in report),'unmatchedSourceBoxes':[x for x in checks if x['unmatchedSourceBoxes']]},indent=2))

if __name__=='__main__':main()
