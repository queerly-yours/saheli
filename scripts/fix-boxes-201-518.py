"""Reviewed box repairs; original indices are guarded by pre-edit snapshots."""
import collections, copy, importlib.util, json, re
from pathlib import Path

spec=importlib.util.spec_from_file_location('audit',Path(__file__).with_name('audit-article-boxes.py'))
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
OUT=a.OUT/'range-201-518'
RANGES={202: {'en': [(61, 70, [61])], 'hi': [(12, 19, [])]}, 206: {'en': [(14, 30, [])], 'hi': [(12, 15, [12])]}, 211: {'hi': [(12, 29, [])]}, 214: {'en': [(33, 35, [33]), (35, 38, [35]), (38, 46, [38])], 'hi': [(16, 18, [16])]}, 229: {'en': [(16, 19, []), (19, 27, []), (32, 38, [])], 'hi': [(14, 16, [14])]}, 235: {'en': [(16, 24, [16])], 'hi': [(17, 25, [17])]}, 239: {'en': [(8, 13, [8]), (13, 17, [13])], 'hi': [(6, 10, []), (10, 13, [])]}, 243: {'en': [(23, 28, [23]), (28, 32, [28]), (32, 37, [32])], 'hi': [(10, 12, []), (12, 14, []), (21, 24, [21])]}, 253: {'en': [(90, 96, [90])]}, 254: {'en': [(9, 13, [])], 'hi': [(5, 9, [])]}, 256: {'en': [(18, 23, [18]), (69, 76, [69]), (76, 84, [76]), (84, 90, [84]), (90, 100, [90]), (100, 105, [100])], 'hi': [(18, 19, []), (19, 22, [])]}, 257: {'hi': [(12, 29, [])]}, 258: {'hi': [(49, 54, [49])]}, 259: {'hi': [(9, 12, [9, 11])]}, 262: {'en': [(43, 50, [43]), (50, 61, [50])], 'hi': [(16, 21, [16]), (43, 55, [43])]}, 263: {'en': [(33, 49, [33])], 'hi': [(20, 51, [20])]}, 265: {'en': [(27, 41, [27]), (45, 51, [45])], 'hi': [(27, 40, [27]), (43, 49, [43])]}, 285: {'en': [(14, 18, [14])], 'hi': [(9, 12, [])]}, 289: {'hi': [(14, 70, [14, 15])]}, 298: {'en': [(14, 21, [14]), (21, 26, [21])], 'hi': [(13, 15, [13])]}, 317: {'en': [(38, 49, [38]), (49, 61, [49]), (61, 103, [61])], 'hi': [(29, 39, [29]), (39, 53, [39]), (53, 55, [53])]}, 318: {'hi': [(27, 31, [27])]}, 334: {'en': [(9, 11, [])], 'hi': [(10, 12, [10])]}, 337: {'en': [(10, 28, [10, 27]), (30, 32, [30])], 'hi': [(12, 13, [])]}, 350: {'hi': [(19, 22, [19])]}, 352: {'en': [(0, 2, [])], 'hi': [(0, 3, [0])]}, 353: {'en': [(0, 2, [])], 'hi': [(0, 3, [0])]}, 354: {'en': [(0, 5, [])], 'hi': [(0, 5, [0])]}, 355: {'hi': [(15, 17, [15])]}, 362: {'en': [(5, 62, []), (62, 64, [])], 'hi': [(6, 60, [6, 59]), (62, 65, [62])]}, 363: {'en': [(19, 26, [19])], 'hi': [(22, 24, [22])]}, 366: {'en': [(53, 59, []), (59, 88, [59])], 'hi': [(21, 35, [21]), (42, 83, [42]), (91, 97, [91])]}, 378: {'en': [(23, 25, [])], 'hi': [(10, 13, [10]), (13, 15, []), (31, 35, [31]), (37, 40, [37])]}, 384: {'en': [(6, 8, []), (16, 20, [])], 'hi': [(26, 29, [26]), (29, 34, [29])]}, 385: {'hi': [(20, 51, [20])]}, 413: {'en': [(11, 15, [11])]}, 414: {'en': [(6, 10, [6])]}, 421: {'hi': [(13, 21, []), (21, 30, [])]}, 423: {'hi': [(20, 29, [20])]}, 460: {'en': [(0, 9, [])], 'hi': [(0, 9, [])]}, 478: {'hi': [(17, 25, [17])]}, 479: {'en': [(7, 14, [7])], 'hi': [(8, 16, [8]), (16, 24, [16])]}, 484: {'en': [(11, 17, [11])], 'hi': [(14, 19, [])]}, 518: {'en': [(41, 50, [41]), (50, 59, [])], 'hi': [(12, 20, []), (20, 29, [])]}}
RANGES.update({246:{'en':[(9,15,[])],'hi':[(8,16,[8]),(16,24,[16])]},475:{'hi':[(5,7,[5])]}})
SUPPORTED={'paragraph','paragraphCombo','subHeading','imageCombo','bannerImage','list'}
def safe_item(x):
    x=copy.deepcopy(x)
    if x['type']=='pullQuote':
        x['type']='paragraph';x['class']=(x.get('class','')+' fs-italic').strip()
    assert x['type'] in SUPPORTED,x['type']
    if x['type']=='list':assert x['style']=='bullet'
    return x

def sections(d,lang):return d['sections'] if lang=='en' else d['sectionsByLanguage']['hi']

def clean_inline_labels(value, lang, removed):
    if isinstance(value,list):
        for child in value:clean_inline_labels(child,lang,removed)
    elif isinstance(value,dict):
        content=value.get('content')
        if isinstance(content,dict) and isinstance(content.get(lang),str):
            text=content[lang]
            match=re.match(r'^(?:BOX - VISUAL LIKE 2 POSTCARDS\s*|Box item:\s*|BOX:\s*|BOX\s*\n\s*)',text,re.I)
            if match:
                removed.append(match[0]);content[lang]=text[len(match[0]):]
        for child in value.values():
            if isinstance(child,(dict,list)):clean_inline_labels(child,lang,removed)

def main():
    if (OUT/'fixes.json').exists():raise RuntimeError('Already applied; refusing to reuse original section indices')
    OUT.mkdir(exist_ok=True);(OUT/'backups').mkdir(exist_ok=True)
    statuses={x['id']:x for x in a.read(a.BASE/'article-status.json')}
    changes_to_write=[];report=[];checks=[]
    for aid in range(201,519):
        p=a.DEST/f'Article{aid}.json'
        if not p.exists():
            checks.append({'article':aid,'missing':True,'unboxedMarkers':[],'unmatchedSourceBoxes':[]});continue
        original=a.read(p);d=copy.deepcopy(original)
        if aid in (413,414):
            start,end=(11,15) if aid==413 else (6,10)
            assert a.norm(a.text(original['sections'][start],'en'))==a.norm(''.join(a.text(x,'en') for x in original['sections'][start+1:end])), 'Duplicate is not exact'
        changes=[];removed={'en':[],'hi':[]};unmatched=[]
        for lang in ['en','hi']:
            ss=sections(d,lang)
            inline_removed=[]
            for start,end,markers in reversed(RANGES.get(aid,{}).get(lang,[])):
                chosen=[ss[i] for i in range(start,end) if i not in markers]
                removed[lang].extend(a.text(ss[i],lang) for i in markers)
                if len(chosen)==1 and chosen[0]['type']=='customYellowBox':box=chosen[0]
                else:box={'type':'customYellowBox','items':[safe_item(x) for x in chosen]}
                ss[start:end]=[box]
                changes.append({'language':lang,'originalSectionRange':[start,end],
                    'evidence':'Reviewed heading/placement marker and bounded passage in cached source or corresponding language'})
            clean_inline_labels(ss,lang,inline_removed)
            if lang=='hi':
                st=statuses.get(aid,{});m=re.search(r'/d/([^/]+)',st.get('hindiSource',''))
                doc=a.BASE/'hindi'/(m[1]+'.docx') if m else None
                if doc and doc.exists():
                    ps,groups=a.document(doc);span=st.get('hindiParagraphRange',[0,len(ps)])
                    for g in groups:
                        if g['start']<span[0] or g['end']>span[1]:continue
                        source=[a.ptext(ps[i]) for i in range(g['start'],g['end']) if a.ptext(ps[i])]
                        source=[t for t in source if not re.fullmatch(r'Box (?:start|end)',t,re.I)]
                        target=a.norm(''.join(source).replace('●',''));matches=[]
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
            for label in inline_removed:expected=expected.replace(label,'',1)
            removed[lang].extend(inline_removed)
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
    # Any remaining source ambiguities are recorded instead of hidden.
    for p,d in changes_to_write:
        (OUT/'backups'/p.name).write_bytes(p.read_bytes())
        p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (OUT/'fixes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (OUT/'validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'articlesChecked':len(checks),'articlesChanged':[x['article'] for x in report],
        'boxOperations':sum(len(x['changes']) for x in report),'unmatchedSourceBoxes':[x for x in checks if x['unmatchedSourceBoxes']]},indent=2))

if __name__=='__main__':main()
