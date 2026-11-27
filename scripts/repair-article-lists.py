"""Repair source-backed article lists, with guarded backups and per-article evidence."""
import collections, copy, csv, functools, hashlib, html, importlib.util, json, re, sys, zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'article-completion'; DEST=ROOT/'src/assets/content/article-content'
OUT=BASE/'list-audit'; OUT.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('headings',ROOT/'scripts/repair-article-subheadings.py')
h=importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
read=h.read; W=h.W
MARK=re.compile(r'^\s*(?:(?P<bullet>[•●▪◦‣·\uf0b7])\s*|(?P<number>[0-9०-९]{1,3})[.)]\s+|\((?P<paren>[0-9०-९]{1,3})\)\s*|(?P<roman>xii|xi|ix|viii|vii|vi|iv|iii|ii|x|v|i)[.)]\s+|\((?P<romanparen>xii|xi|ix|viii|vii|vi|iv|iii|ii|x|v|i)\)\s*|(?P<letter>[a-zA-Z])[.)]\s+|\((?P<letterparen>[a-zA-Z])\)\s*)',re.I)

def norm(t): return ''.join(c.lower() for c in t if c.isalnum())
def marker(t):
    m=MARK.match(t)
    if not m:return None
    if m['bullet']:return {'style':'bullet','markerType':'disc','value':None,'end':m.end()}
    if m['number'] or m['paren']:
        return {'style':'number','markerType':'decimal','value':int(m['number'] or m['paren']),'end':m.end()}
    token=m['roman'] or m['romanparen'] or m['letter'] or m['letterparen']
    if m['roman'] or m['romanparen']:
        value={'i':1,'ii':2,'iii':3,'iv':4,'v':5,'vi':6,'vii':7,'viii':8,'ix':9,'x':10,'xi':11,'xii':12}[token.lower()]
        typ='upper-roman' if token.isupper() else 'lower-roman'
    else:value=ord(token.lower())-96;typ='upper-alpha' if token.isupper() else 'lower-alpha'
    return {'style':'number','markerType':typ,'value':value,'end':m.end()}

def consecutive(a,b):
    return a and b and a['style']==b['style'] and a['markerType']==b['markerType'] and (a['style']=='bullet' or b['value']==a['value']+1)

@functools.lru_cache(None)
def doc(path):
    entries,_=h.fmt.source_doc(Path(path))
    starts={}
    with zipfile.ZipFile(path) as z:
        if 'word/numbering.xml' in z.namelist():
            root=h.E.fromstring(z.read('word/numbering.xml'))
            abstracts={n.get(W+'abstractNumId'):n for n in root.findall(W+'abstractNum')}
            for n in root.findall(W+'num'):
                nid=n.get(W+'numId'); ref=n.find(W+'abstractNumId')
                abstract=abstracts.get(ref.get(W+'val')) if ref is not None else None
                if abstract is not None:
                    for level in abstract.findall(W+'lvl'):
                        start=level.find(W+'start')
                        starts[(nid,int(level.get(W+'ilvl')))]=int(start.get(W+'val')) if start is not None else 1
                for override in n.findall(W+'lvlOverride'):
                    start=override.find(W+'startOverride')
                    if start is not None:starts[(nid,int(override.get(W+'ilvl')))]=int(start.get(W+'val'))
    # source_doc resolves the explicit OOXML numPr/numFmt; retain list identity and level.
    output=[]; counters={}
    type_map={'decimal':'decimal','lowerLetter':'lower-alpha','upperLetter':'upper-alpha','lowerRoman':'lower-roman','upperRoman':'upper-roman','bullet':'disc'}
    for p in entries:
        e={k:v for k,v in p.items() if k!='element'}; e['source']=path; e['kind']='newsletter DOCX'
        e['mark']=marker(e['text']); e['auto']=False
        if p['list'] in type_map:
            num=p['element'].find(W+'pPr/'+W+'numPr'); nid=num.find(W+'numId'); il=num.find(W+'ilvl')
            level=int(il.get(W+'val')) if il is not None else 0
            key=(nid.get(W+'val'),level); counters[key]=counters.get(key,starts.get(key,1)-1)+1
            for deeper in list(counters):
                if deeper[0]==key[0] and deeper[1]>level:del counters[deeper]
            e['mark']=e['mark'] or {'style':'bullet' if p['list']=='bullet' else 'number','markerType':type_map[p['list']], 'value':None if p['list']=='bullet' else counters[key], 'end':0}
            e['auto']=True;e['level']=level;e['numId']=key[0]
        output.append(e)
    return output

def eligible_entries(entries):
    """Explicit typed markers need a consecutive neighbouring marker in the source."""
    result=[]
    # Resolve single-letter i/v/x as alphabetic when surrounded by that alphabetic sequence.
    for i,p in enumerate(entries):
        m=p.get('mark');match=MARK.match(p['text'])
        if not m or not match:continue
        token=match['roman'] or match['romanparen']
        if token and len(token)==1:
            alpha=ord(token.lower())-96
            neighbours=entries[max(0,i-1):i]+entries[i+1:i+2]
            if any(q.get('mark') and q['mark']['markerType'].endswith('alpha') and abs(q['mark']['value']-alpha)==1 for q in neighbours):
                m['markerType']='upper-alpha' if token.isupper() else 'lower-alpha';m['value']=alpha
    for i,p in enumerate(entries):
        m=p.get('mark')
        neighbours=(i>0 and consecutive(entries[i-1].get('mark'),m)) or (i+1<len(entries) and consecutive(m,entries[i+1].get('mark')))
        if m and (p.get('auto') or neighbours):result.append(p)
    return result

def entries_for(aid,lang,manifest,statuses,local):
    entries=[]; sources=[]; issues=[]; seen=set()
    if lang=='hi':
        st=statuses.get(aid,{}); match=re.search(r'/d/([^/]+)',st.get('hindiSource',''))
        if match:
            p=BASE/'hindi'/(match[1]+'.docx')
            if p.exists():
                lo,hi=st.get('hindiParagraphRange',[0,999999]); entries+=copy.deepcopy(doc(str(p))[lo:hi]);sources.append(str(p))
    else:
        for cell in manifest.get(aid,{}).get('sources',[]):
            title=str(cell.get('value',''));url=cell.get('url') or ''; match=re.search(r'/d/([^/]+)',url)
            if not match or match[1] in seen:continue
            p=BASE/'english-documents'/(match[1]+'.docx')
            english_pdf=bool(re.search(r'\.pdf',title,re.I)) and not re.search(r'Hindi|[\u0900-\u097f]',title,re.I)
            if not(p.exists() or english_pdf or re.search(r'English|^SEPTEMBER DECEMBER 2005',title,re.I)):continue
            seen.add(match[1])
            if p.exists():entries+=copy.deepcopy(doc(str(p)));sources.append(str(p))
            else:
                for path in local.get(match[1],[]):
                    if path.lower().endswith('.pdf'):
                        # PDF text layout is not sufficient evidence for automatic list conversion.
                        sources.append(path+' (visual source; not automatically inferred)')
                issues.append('Newsletter source needs visual list verification: '+url)
        fallback=BASE/'refinement/english-sources'/f'Article{aid}.json'
        if fallback.exists():
            data=read(fallback); paths={urlsplit(s.get('url') or '').path.rstrip('/') for s in manifest.get(aid,{}).get('sources',[])}
            if urlsplit(data['url']).path.rstrip('/') in paths:
                for e in data['paragraphs']:
                    p=copy.deepcopy(e);p['source']=data['url'];p['kind']='linked article HTML';p['mark']=marker(p['text']);p['auto']=False
                    if p.get('list')=='bullet':p['mark']={'style':'bullet','markerType':'disc','value':None,'end':0};p['auto']=True
                    entries.append(p)
                sources.append(data['url'])
            else:issues.append('Stale linked article cache excluded (URL mismatch)')
    newsletter_doc=any(p['kind']=='newsletter DOCX' for p in entries)
    if newsletter_doc or (aid==6 and lang=='en'):
        issues=[i for i in issues if not i.startswith('Newsletter source needs visual list verification:')]
    if not entries:issues.append('No readable '+lang+' list-formatting source')
    elif lang=='en' and not newsletter_doc and aid!=6:issues.append('English list matching uses linked article fallback; newsletter not fully verified')
    return entries,sources,issues

def evidence(p): return {k:p[k] for k in ('source','kind','index')}
def plain(x,lang):
    if x.get('type')=='paragraph':
        c=x.get('content',{});return c.get(lang) if isinstance(c,dict) and isinstance(c.get(lang),str) else None
    if x.get('type')=='paragraphCombo':
        parts=x.get('content',{}).get(lang,[])
        if isinstance(parts,list) and parts and all(p.get('type')=='paragraph' for p in parts):return ''.join(p.get('content',{}).get(lang,'') for p in parts)
    return None

def list_node(items,lang,m,cls=''):
    result={'type':'list','style':m['style'],'class':cls,'items':{lang:items}}
    if m['style']=='number':result['start']=m['value'] or 1;result['markerType']=m['markerType']
    return result

def item_for(x,t,m,lang):
    item={'type':'text','class':x.get('class',''),'text':t,'_markerRemoved':True}
    if x.get('type')=='paragraphCombo':
        original=plain(x,lang);offset=original.find(t)
        if offset>=0:
            parts=[];cursor=0
            for p in x['content'][lang]:
                text=p.get('content',{}).get(lang,'');start=max(0,offset-cursor);end=min(len(text),offset+len(t)-cursor)
                if end>start:parts.append({'text':text[start:end],'class':p.get('class','')})
                cursor+=len(text)
            if ''.join(p['text'] for p in parts)==t:item['runs']=parts
    if m['style']=='number':item['value']=m['value']
    return item

def lookup_entry(value,lookup):
    m=marker(value); key=norm(value[m['end']:] if m else value)
    matches=lookup.get(key,[])
    if not matches:return None
    formats={(p['mark']['style'],p['mark']['markerType']) for p in matches}
    if len(formats)>1:return None
    return matches[0]

def transform(seq,lang,lookup,groups,changes,issues,location='sections'):
    output=[]
    # Existing explicit sequences remain useful evidence when a linked source is unreadable.
    local_markers=[marker(plain(x,lang) or '') for x in seq]
    for index,original in enumerate(seq):
        x=copy.deepcopy(original); loc=f'{location}[{index}]'
        if x.get('type')=='customYellowBox':
            if x.get('variant')!='poem':x['items']=transform(x.get('items',[]),lang,lookup,groups,changes,issues,loc+'.items')
            output.append(x);continue
        if x.get('type')=='list':
            its=x.get('items',{}).get(lang,[])
            for child_index,it in enumerate(its):
                if it.get('children'):it['children']=transform(it['children'],lang,lookup,groups,changes,issues,loc+f'.items.{lang}[{child_index}].children')
            marked=[marker(i.get('text','')) for i in its]
            matched=[lookup_entry(i.get('text',''),lookup) for i in its]
            explicit=bool(its) and all(marked) and len({(m['style'],m['markerType']) for m in marked})==1 and all(a['style']=='bullet' or b['value']>a['value'] for a,b in zip(marked,marked[1:]))
            confirmed=bool(its) and all(matched) and len({(p['mark']['style'],p['mark']['markerType']) for p in matched})==1
            if explicit or confirmed:
                m=marked[0] if explicit else matched[0]['mark']; updated=copy.deepcopy(x)
                updated['style']=m['style']
                if m['style']=='number':updated['start']=m['value'] or 1;updated['markerType']=m['markerType']
                else:updated.pop('start',None);updated.pop('markerType',None)
                for i,it in enumerate(updated['items'][lang]):
                    current=marked[i]
                    if current:it['text']=it['text'][current['end']:];it['_markerRemoved']=True
                    if m['style']=='number':it['value']=(current['value'] if current else matched[i]['mark']['value'])
                if updated!=x:
                    changes.append({'language':lang,'location':loc,'action':'corrected list markers','items':len(its),'evidence':evidence(matched[0]) if confirmed else {'kind':'existing consecutive explicit markers; source correspondence unverified'}})
                    if not confirmed:issues.add(lang+': existing list markers repaired without matching source text')
                x=updated
            output.append(x);continue
        value=plain(x,lang)
        if value is None:output.append(x);continue
        lines=[line for line in value.splitlines() if line.strip()]
        marks=[marker(line) for line in lines]
        if x.get('type')=='paragraph' and len(lines)>1 and all(marks) and all(consecutive(a,b) for a,b in zip(marks,marks[1:])):
            matches=[lookup_entry(line,lookup) for line in lines]
            items=[item_for(x,line[m['end']:],m,lang) for line,m in zip(lines,marks)]
            output.append(list_node(items,lang,marks[0]))
            confirmed=all(matches)
            changes.append({'language':lang,'location':loc,'action':'separated newline-delimited list','items':len(items),'evidence':evidence(matches[0]) if confirmed else {'kind':'existing consecutive explicit markers; source correspondence unverified'}})
            if not confirmed:issues.add(lang+': explicit newline list repaired without matching source text')
            continue
        p=lookup_entry(value,lookup)
        if not p:
            m=local_markers[index]
            adjacent=(index>0 and consecutive(local_markers[index-1],m)) or (index+1<len(seq) and consecutive(m,local_markers[index+1]))
            if m and adjacent:
                p={'text':value,'mark':m,'source':'current article JSON','kind':'existing consecutive explicit markers; source correspondence unverified','index':index}
                issues.add(lang+': explicit paragraph markers repaired without matching source text')
        if p:
            m=p['mark'];prefix=marker(value);t=value[prefix['end']:] if prefix else value
            node=list_node([item_for(x,t,m,lang)],lang,m)
            if p.get('level',0):node['sourceLevel']=p['level']
            node['_group']=(p['source'],p.get('numId','typed'))
            output.append(node)
            changes.append({'language':lang,'location':loc,'action':'paragraph to list item','items':1,'evidence':evidence(p)})
            continue
        # Split a collapsed sequence only when every source item matches, in order.
        # No text is replaced by source text: slices of the current paragraph are retained.
        normalized=norm(value); positions=[i for i,c in enumerate(value) if c.isalnum()]
        candidates=[]
        if x.get('type')!='paragraph':groups_to_match=[]
        else:groups_to_match=groups
        for group in groups_to_match:
            if len(group)<2:continue
            cursor=0; spans=[]
            for p in group:
                t=p['text'][p['mark']['end']:]; key=norm(t)
                if len(key)<15:break
                start=normalized.find(key,cursor)
                if start<0:break
                end=start+len(key)
                if spans and start-cursor>5:break
                spans.append((positions[start],positions[end-1]+1,p));cursor=end
            if len(spans)==len(group):candidates.append(spans)
        if candidates:
            spans=max(candidates,key=lambda a:sum(e-s for s,e,p in a)); a=spans[0][0];b=spans[-1][1]
            # Include terminal punctuation, keeping trailing prose separate.
            while b<len(value) and value[b] in '.।!?;,:':b+=1
            prefix=value[:a];tail=value[b:]
            # Remove only a source-style marker directly before the first item.
            pm=re.search(r'(?:^|\n)\s*(?:[0-9०-९]{1,3}[.)]|[•●▪])\s*$',prefix)
            if pm:prefix=prefix[:pm.start()]
            if prefix.strip():part={'type':'paragraph','class':x.get('class',''),'content':{lang:prefix}};output.append(part)
            items=[]
            for i,(start,matched_end,p) in enumerate(spans):
                end=spans[i+1][0] if i+1<len(spans) else b
                gap=value[matched_end:end]
                # Only remove markers outside the source-matched item's text.
                if i+1<len(spans):gap=re.sub(r'\s*(?:[0-9०-९]{1,3}[.)]|[•●▪])\s*$','',gap)
                text=value[start:matched_end]+gap
                items.append(item_for(x,text,p['mark'],lang))
            output.append(list_node(items,lang,spans[0][2]['mark']))
            if tail.strip():part={'type':'paragraph','class':x.get('class',''),'content':{lang:tail}};output.append(part)
            changes.append({'language':lang,'location':loc,'action':'separated collapsed source list','items':len(items),'evidence':evidence(spans[0][2])})
        else:output.append(x)
    # Consecutive source items share a real list, retaining explicit numbers / restarts.
    merged=[]
    for x in output:
        if merged and x.get('type')=='list' and merged[-1].get('type')=='list':
            prev=merged[-1]
            same=all(prev.get(k)==x.get(k) for k in ('style','markerType','class','sourceLevel'))
            same=same and prev.get('_group')==x.get('_group') and '_group' in x
            if same and x['style']=='number':
                old=prev['items'][lang][-1].get('value');new=x['items'][lang][0].get('value');same=old is not None and new==old+1
            if same:prev['items'][lang]+=x['items'][lang];continue
        merged.append(x)
    # Fold source levels into semantic nested lists, instead of flattening indentation.
    nested=[]; stack=[]
    for x in merged:
        level=x.pop('sourceLevel',0);x.pop('_group',None)
        if x.get('type')!='list':nested.append(x);stack=[];continue
        while stack and stack[-1][0]>=level:stack.pop()
        if level and stack:
            stack[-1][1]['items'][lang][-1].setdefault('children',[]).append(x)
        else:nested.append(x)
        stack.append((level,x))
    return nested

def article6(data,changes):
    starts=['The right to health and health care','We must have universal and timely access','We must have access to rational','We demand women\'s right to choose','We demand continued global efforts','We say NO to patents','We say NO to war','We say NO to violence','We say NO to corporate','And we say a clear and firm NO']
    for box in data['sections']:
        if box.get('type')!='customYellowBox':continue
        for idx,p in enumerate(box['items']):
            t=plain(p,'en')
            if not t or '1. 2. 3. 4. 5. 6. 7. 8. 9. IO.' not in t:continue
            offsets=[t.index(s) for s in starts];end=t.index('(For the full declaration',offsets[-1]);bounds=offsets+[end]
            before=copy.deepcopy(p);before['content']['en']=t[:offsets[0]].replace('1. 2. 3. 4. 5. 6. 7. 8. 9. IO. ','')
            after=copy.deepcopy(p);after['content']['en']=t[end:]
            items=[{'type':'text','text':t[a:b].strip(),'value':i+1,'_markerRemoved':True} for i,(a,b) in enumerate(zip(bounds,bounds[1:]))]
            box['items'][idx:idx+1]=[before,list_node(items,'en',{'style':'number','value':1,'markerType':'decimal'}),after]
            changes.append({'language':'en','location':'customYellowBox declaration','action':'rebuilt ten numbered declaration points; removed detached OCR number column','items':10,'evidence':{'kind':'newsletter PDF visually verified','source':'C:/Users/User/Downloads/SEPTEMBER DECEMBER 2005.pdf','page':3}})
            return

def visible(x,lang,strip_markers=False):
    if isinstance(x,list):return ''.join(visible(v,lang,strip_markers) for v in x)
    if not isinstance(x,dict):return ''
    if x.get('type') in ('imageCombo','image','bannerImage'):return ''
    def strip(t):
        if strip_markers and '\n' in t:
            lines=t.splitlines(keepends=True)
            return ''.join(line[(marker(line) or {}).get('end',0):] for line in lines)
        m=marker(t) if strip_markers else None
        return t[m['end']:] if m else t
    if x.get('type')=='list':return ''.join((i.get('text','') if i.get('_markerRemoved') else strip(i.get('text','')))+visible(i.get('children',[]),lang,strip_markers) for i in x.get('items',{}).get(lang,[]))
    if plain(x,lang) is not None:return strip(plain(x,lang))
    c=x.get('content',{})
    if isinstance(c,dict) and lang in c:return c[lang] if isinstance(c[lang],str) else visible(c[lang],lang,strip_markers)
    if isinstance(x.get('items'),list):return visible(x['items'],lang,strip_markers)
    return ''

def wordcheck(value):
    # List markers migrate into HTML semantics; all actual words must remain, in order.
    return ''.join(c.lower() for c in value if c.isalnum())

def clear_internal(x):
    if isinstance(x,dict):
        x.pop('_markerRemoved',None)
        for v in x.values():clear_internal(v)
    elif isinstance(x,list):
        for v in x:clear_internal(v)

def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from walk(v)
    elif isinstance(x,list):
        for v in x:yield from walk(v)

def protected(data):
    images=[x for x in walk(data) if x.get('type') in ('imageCombo','bannerImage','image')]
    boxes=[{k:v for k,v in x.items() if k!='items'} for x in walk(data) if x.get('type')=='customYellowBox']
    links=[(x.get('type'),x.get('url')) for x in walk(data) if x.get('type')=='link']
    return images,boxes,links

def main():
    apply='--apply' in sys.argv
    manifest={a['id']:a for a in read(BASE/'manifest.json')};statuses={a['id']:a for a in read(BASE/'article-status.json')}
    local={s['id']:s['localFiles'] for s in read(BASE/'box-audit/source-access.json')};xl=h.workbook_links()
    records=[];pending=[]
    for path in sorted(DEST.glob('Article*.json'),key=lambda p:int(re.search(r'\d+',p.name)[0])):
        if not re.fullmatch(r'Article\d+\.json',path.name):continue
        aid=int(re.search(r'\d+',path.name)[0]); data=read(path); before=copy.deepcopy(data);changes=[];issues=set();sourceinfo={}
        mapping=manifest.get(aid,{}).get('sources',[])
        for m in mapping:
            if m.get('url'):assert xl[m['sheet']][m['cell']]==m['url'],(aid,'workbook link mismatch')
        if aid==6:article6(data,changes)
        for lang in ('en','hi'):
            entries,sources,problems=entries_for(aid,lang,manifest,statuses,local);issues.update(problems)
            selected=eligible_entries(entries);lookup=collections.defaultdict(list)
            for e in selected:
                lookup[norm(e['text'][e['mark']['end']:])].append(e)
            groups=[]
            for e in selected:
                if groups and e['source']==groups[-1][-1]['source'] and e['index']==groups[-1][-1]['index']+1 and consecutive(groups[-1][-1]['mark'],e['mark']):groups[-1].append(e)
                else:groups.append([e])
            seq=data['sections'] if lang=='en' else data.get('sectionsByLanguage',{}).get(lang,[])
            updated=transform(seq,lang,lookup,groups,changes,issues)
            if lang=='en':data['sections']=updated
            elif 'sectionsByLanguage' in data:data['sectionsByLanguage'][lang]=updated
            original=before['sections'] if lang=='en' else before.get('sectionsByLanguage',{}).get(lang,[])
            old=visible(original,lang,True);new=visible(updated,lang,True)
            if aid==6 and lang=='en':old=old.replace('1. 2. 3. 4. 5. 6. 7. 8. 9. IO. ','')
            if wordcheck(old)!=wordcheck(new):
                a=wordcheck(old);b=wordcheck(new);pos=next((i for i,(u,v) in enumerate(zip(a,b)) if u!=v),min(len(a),len(b)))
                issues.add(lang+': rejected difference near '+a[max(0,pos-30):pos+80]+' / '+b[max(0,pos-30):pos+80])
                # Alpha/roman markers may have been removed only at known list boundaries.
                issues.add(lang+': proposed change rejected because wording preservation could not be established')
                if lang=='en':data['sections']=copy.deepcopy(before['sections'])
                else:data['sectionsByLanguage'][lang]=copy.deepcopy(original)
                changes=[c for c in changes if c['language']!=lang]
            sourceinfo[lang]={'sources':sources,'sourceListItems':len(selected)}
        clear_internal(data)
        assert protected(before)==protected(data),(aid,'images, boxes, or links changed')
        changed=data!=before
        if changed:
            pending.append((path,data,h.digest(path)))
            if not apply:
                (OUT/'proposed').mkdir(exist_ok=True)
                (OUT/'proposed'/path.name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        records.append({'article':aid,'status':'changed' if changed else 'unchanged','changes':changes,'issues':sorted(issues),'sources':sourceinfo,'workbookLinks':mapping})
    if apply:
        (OUT/'backups').mkdir(exist_ok=True)
        for path,data,digest in pending:
            assert h.digest(path)==digest
            backup=OUT/'backups'/path.name
            assert not backup.exists(),str(backup)+' already exists'
            backup.write_bytes(path.read_bytes());path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    summary={'articlesChecked':len(records),'articlesChanged':len(pending),'changes':sum(len(a['changes']) for a in records),'articlesWithSourceOrReviewIssues':sum(bool(a['issues']) for a in records)}
    report={'applied':apply,'summary':summary,'articles':records}
    (OUT/('report.json' if apply else 'preview.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
