"""Source-matched subheading repair. Preview by default; --apply writes guarded backups."""
import collections, copy, csv, hashlib, importlib.util, json, re, sys, zipfile
from pathlib import Path
from urllib.parse import urlsplit
from lxml import etree as E

ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'article-completion'
OUT=BASE/'subheading-audit';DEST=ROOT/'src/assets/content/article-content'
OUT.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('formatting',ROOT/'scripts/refine-article-content.py')
fmt=importlib.util.module_from_spec(spec);spec.loader.exec_module(fmt)
W=fmt.W
read=fmt.read
BOOK=Path('C:/Users/User/Downloads/HINDI-ENGLISH LINKED CONTENT (1).xlsx')

def norm(t):return ''.join(c.lower() for c in t if c.isalnum())
def text(x,lang):return fmt.visible([x],lang)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def workbook_links():
    ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    rn='{http://schemas.openxmlformats.org/package/2006/relationships}'
    an='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    with zipfile.ZipFile(BOOK) as z:
        rels={r.get('Id'):r.get('Target') for r in E.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        output={}
        for sheet in E.fromstring(z.read('xl/workbook.xml')).findall('s:sheets/s:sheet',ns):
            target=rels[sheet.get(an+'id')];target=target.lstrip('/') if target.startswith('/') else 'xl/'+target
            path=Path(target);relpath=str(path.parent/'_rels'/(path.name+'.rels')).replace('\\','/')
            sr={r.get('Id'):r.get('Target') for r in E.fromstring(z.read(relpath))} if relpath in z.namelist() else {}
            links={}
            for h in E.fromstring(z.read(target)).findall('s:hyperlinks/s:hyperlink',ns):
                links[h.get('ref')]=sr.get(h.get(an+'id'),h.get('location'))
            output[sheet.get('name')]=links
    return output

def eligible(t):
    t=t.strip()
    if not 5<=len(t)<=180 or len(t.split())>25:return False
    if re.match(r'^(?:[•●*~]|\d+[.)]\s|BOX\b|बॉक्स|Newsletter\b|Souvenir\b|PAGE\b|PG\b|IMAGE\b|PHOTO\b|https?://)',t,re.I):return False
    if t[-1:] in '.।,;':return False
    if re.fullmatch(r'[\W\d_]+',t):return False
    if 'http://' in t or 'https://' in t:return False
    if re.search('[\u0900-\u097f]',t) and (len(t)>100 or len(t.split())>16):return False
    return True

doccache={}
def doc_entries(path):
    if str(path) in doccache:return doccache[str(path)]
    entries,_=fmt.source_doc(path);out=[]
    for p in entries:
        t=p['text'];pp=p['element'].find(W+'pPr');st=pp.find(W+'pStyle') if pp is not None else None
        style=st.get(W+'val','') if st is not None else ''
        runs=p['runs'];total=sum(len(r['text'].strip()) for r in runs)
        bold=sum(len(r['text'].strip()) for r in runs if 'fw-bold' in r['class'])/max(total,1)
        tables=[e for e in p['element'].iterancestors() if e.tag==W+'tbl']
        box_title=True
        if tables:
            nonempty=[e for e in tables[0].iter(W+'p') if fmt.text_of(e)]
            # Bold pull quotes and poem lines are not subheadings. A boxed heading
            # must introduce other content, not merely be the box's entire text.
            box_title=len(nonempty)>1 and nonempty[0] is p['element']
        out.append({'text':t,'index':p['index'],'heading':eligible(t) and box_title and not p['list'] and (bold>=.95 or bool(re.match(r'Heading[1-6]$',style,re.I))),
                    'body':bold<.1 and not re.match(r'Heading',style,re.I),'style':style,'bold':round(bold,2),'source':str(path),'kind':'newsletter DOCX'})
    counts=collections.Counter(norm(e['text']) for e in out if e['text'])
    for e in out:
        if counts[norm(e['text'])]>2:e['heading']=False
    doccache[str(path)]=out;return out

def html_entries(path):
    d=read(path);out=[]
    for p in d['paragraphs']:
        t=p['text'];runs=p.get('runs',[]);total=sum(len(r['text'].strip()) for r in runs)
        bold=sum(len(r['text'].strip()) for r in runs if 'fw-bold' in r.get('class',''))/max(total,1)
        out.append({'text':t,'index':p['index'],'heading':eligible(t) and not p.get('list') and (bold>=.95 or p.get('tag') in ['h2','h3','h4','h5','h6']),
                    'body':bold<.1 and p.get('tag')=='p','source':d['url'],'kind':'linked Saheli article (newsletter fallback)'})
    return out

def pdf_entries(path):
    import pymupdf
    out=[]
    with pymupdf.open(path) as pdf:
        for i,page in enumerate(pdf):
            for b in page.get_text('dict')['blocks']:
                if 'lines' not in b:continue
                t=' '.join(''.join(s['text'] for s in l['spans']) for l in b['lines']).strip()
                spans=[s for l in b['lines'] for s in l['spans']];total=sum(len(s['text'].strip()) for s in spans)
                bold=sum(len(s['text'].strip()) for s in spans if (s['flags']&16) or 'bold' in s['font'].lower())/max(total,1)
                if eligible(t) and bold>=.95:out.append({'text':t,'index':i+1,'heading':True,'body':False,'source':str(path),'kind':'newsletter PDF text/font'})
    return out

def norm_positions(t):
    chars=[];positions=[]
    for i,c in enumerate(t):
        if c.isalnum():
            chars.append(c.lower());positions.append(i)
    return ''.join(chars),positions

def repair(ss,lang,candidates,bodies,changes,location='sections'):
    out=[]
    for i,item in enumerate(ss):
        x=copy.deepcopy(item);loc=f'{location}[{i}]'
        if x['type']=='customYellowBox':
            if x.get('variant')=='poem':out.append(x);continue
            x['items']=repair(x['items'],lang,candidates,bodies,changes,loc+'.items');out.append(x);continue
        value=text(x,lang);key=norm(value)
        simple=(x['type']=='paragraph' or (x['type']=='paragraphCombo' and all(c.get('type')=='paragraph' for c in x.get('content',{}).get(lang,[])))) and 'fs-italic' not in x.get('class','')
        if simple and key in candidates:
            evidence=candidates[key]
            out.append({'type':'subHeading','content':{lang:value}})
            changes.append({'language':lang,'location':loc,'action':'paragraph to subHeading','text':value,'evidence':evidence});continue
        # Long OCR paragraphs can contain complete, capitalized subheadings.
        if x['type']=='paragraph' and isinstance(x.get('content',{}).get(lang),str):
            compact,pos=norm_positions(value);hits=[]
            for k,evidence in candidates.items():
                if len(k)<12 or len(evidence['text'].split())<2:continue
                start=compact.find(k)
                if start<0 or compact.find(k,start+1)>=0:continue
                a=pos[start];b=pos[start+len(k)-1]+1;segment=value[a:b]
                before=value[:a];after=value[b:]
                boundary=(a==0 or not value[a-1].isalnum()) and (b==len(value) or not value[b].isalnum())
                if not boundary:continue
                # Require actual uppercase typography or an isolated source-matching line.
                if not (segment.isupper() or ((not before or before.endswith('\n')) and (not after or after.startswith('\n')))):continue
                hits.append((a,b,evidence))
            hits.sort(key=lambda h:(h[0],-(h[1]-h[0])));selected=[];end=-1
            for hit in hits:
                if hit[0]>=end:selected.append(hit);end=hit[1]
            if selected:
                cursor=0
                for start,end,evidence in selected:
                    if value[cursor:start]:
                        piece=copy.deepcopy(x);piece['content'][lang]=value[cursor:start];out.append(piece)
                    out.append({'type':'subHeading','content':{lang:value[start:end]}})
                    changes.append({'language':lang,'location':loc,'action':'separated embedded subheading','text':value[start:end],'evidence':evidence});cursor=end
                if value[cursor:]:
                    piece=copy.deepcopy(x);piece['content'][lang]=value[cursor:];out.append(piece)
                continue
        if x['type']=='subHeading' and len(value)>220 and key in bodies:
            x['type']='paragraph';changes.append({'language':lang,'location':loc,'action':'source body restored to paragraph','text':value,'evidence':bodies[key]})
        out.append(x)
    return out

def main():
    apply='--apply' in sys.argv
    manifest=read(BASE/'manifest.json');byid={r['id']:r for r in manifest};xl=workbook_links()
    statuses={r['id']:r for r in read(BASE/'article-status.json')}
    inventory=read(BASE/'box-audit/source-access.json');local={s['id']:s['localFiles'] for s in inventory}
    pdfcache={};records=[];pending=[];mismatches=[]
    for path in sorted(DEST.glob('Article*.json'),key=lambda p:int(re.search(r'\d+',p.name)[0])):
        if not re.fullmatch(r'Article\d+\.json',path.name):continue
        aid=int(re.search(r'\d+',path.name)[0]);data=read(path);original=copy.deepcopy(data);changes=[];sources={};mapping=[];issues=[]
        for cell in byid.get(aid,{}).get('sources',[]):
            if not cell.get('url'):continue
            actual=xl.get(cell['sheet'],{}).get(cell['cell'])
            mapping.append({'sheet':cell['sheet'],'cell':cell['cell'],'url':cell['url'],'matchesWorkbook':actual==cell['url']})
            if actual!=cell['url']:mismatches.append({'article':aid,**mapping[-1]})
        if aid<=5:
            records.append({'article':aid,'status':'reference preserved','changes':[],'mapping':mapping});continue
        for lang in ['en','hi']:
            entries=[];linked=[]
            if lang=='en':
                seen=set()
                for cell in byid.get(aid,{}).get('sources',[]):
                    title=str(cell.get('value',''));url=cell.get('url') or ''
                    match=re.search(r'/d/([^/]+)',url)
                    if not match or match[1] in seen:continue
                    cached_doc=BASE/'english-documents'/(match[1]+'.docx')
                    english_pdf=bool(re.search(r'\.pdf',title,re.I)) and not re.search(r'Hindi|[\u0900-\u097f]',title,re.I)
                    if not (cached_doc.exists() or english_pdf or re.search(r'English|^SEPTEMBER DECEMBER 2005',title,re.I)):continue
                    seen.add(match[1]);mid=match[1]
                    paths=[Path(p) for p in local.get(mid,[])];candidate=BASE/'english-documents'/(mid+'.docx')
                    if candidate.exists() and candidate not in paths:paths.append(candidate)
                    usable=False
                    for p in paths[:1]:
                        if p.suffix.lower()=='.docx':entries+=doc_entries(p);usable=True
                        elif p.suffix.lower()=='.pdf':
                            if str(p) not in pdfcache:pdfcache[str(p)]=pdf_entries(p)
                            entries+=pdfcache[str(p)];usable=True
                    linked.append({'url':url,'title':title,'local':bool(paths),'headingTextAvailable':usable and bool(entries)})
                fallback=BASE/'refinement/english-sources'/path.name
                if fallback.exists():
                    fallback_url=read(fallback)['url']
                    expected_paths={urlsplit(c.get('url') or '').path.rstrip('/') for c in byid.get(aid,{}).get('sources',[])}
                    if urlsplit(fallback_url).path.rstrip('/') in expected_paths:entries+=html_entries(fallback)
                    else:issues.append('Ignored stale linked-article cache: URL does not match this workbook article')
                # Some later records directly identify a DOCX without a filename label.
                st=statuses.get(aid,{});m=re.search(r'/d/([^/]+)',st.get('englishSource',''))
                if m:
                    p=BASE/'english-documents'/(m[1]+'.docx')
                    if p.exists() and str(p) not in {e['source'] for e in entries}:entries+=doc_entries(p)
                if aid==6:
                    for title,page in [('EARLY BEGINNINGS OF THE IWHM',2),('THE 10TH IWHM COMES TO DELHI',2),("HEALTH RIGHTS, WOMEN'S LIVES: CHALLENGES AND STRATEGIES FOR MOVEMENT BUILDING",3),('UNMET EXPECTATIONS OF THE IWHM-AN OPPORTUNITY LOST',3)]:
                        entries.insert(0,{'text':title,'index':page,'heading':True,'body':False,'source':'C:/Users/User/Downloads/SEPTEMBER DECEMBER 2005.pdf','kind':'newsletter PDF visually confirmed'})
            else:
                st=statuses.get(aid,{});m=re.search(r'/d/([^/]+)',st.get('hindiSource',''))
                if m:
                    p=BASE/'hindi'/(m[1]+'.docx')
                    if p.exists():
                        lo,hi=st.get('hindiParagraphRange',[0,999999]);entries=doc_entries(p)[lo:hi]
            source_kinds=sorted({e['kind'] for e in entries});sources[lang]={'kinds':source_kinds,'newsletterLinks':linked,'sourceParagraphs':len(entries)}
            if not entries:issues.append(lang+': no readable formatting source')
            if lang=='en' and not any(k.startswith('newsletter') for k in source_kinds):issues.append('English newsletter layout unavailable; only linked article formatting can be checked')
            candidates={};bodies={}
            for e in entries:
                record={k:v for k,v in e.items() if k in ['text','source','index','kind']}
                if e['heading']:candidates.setdefault(norm(e['text']),record)
                elif e['body']:bodies.setdefault(norm(e['text']),record)
            # Reviewed bold text that is a quotation, attribution, or prose lead-in,
            # rather than a section heading. Keep its original paragraph styling.
            exclusions={
                (32,'hi'):['क्या एक व्यसक औरत को प्रतिनियुक्ति माँ बनने के लिए पति की सहमति ज़रूरी है?'],
                (39,'hi'):['बैटी फ्रीडन एक जानी मानी लेखिका, ऐकटिविस्ट और महिला मुक्ति आंदोलन की अगुआ थीं'],
                (77,'hi'):['छत्तीसगढ़ विशेष जनसुरक्षा अधिनियम जैसे निष्ठुर कानून देश के मौलिक अधिकारों का हनन कर रहे हैं'],
                (91,'hi'):['नेट-एन आजमाने के लिए, शोधक उन्हीं औरतों के साथ प्रयोग कर सकते हैं जो'],
                (98,'hi'):['बेला भाटिया, लेखिका तथा मानवाधिकारों की कार्यकर्ता / वाणी सुब्रमणियन, फिल्म निर्माता तथा कार्यकर्ता'],
                (146,'hi'):['नन्दीग्राम में निजी पूँजी के हित में जनतांत्रिक अधिकारों का हनन हुआ है'],
                (202,'hi'):['हमने खुद को देखा ताकि समझ सकें कि हमारे अपने धार्मिक-सामाजिक-सांस्कृतिक दायरे कैसे परिभाषित होते हैं'],
                (244,'hi'):['भारत में 1,00,000 से ज़्यादा बर्मी शरणार्थी हैं, जो खासतौर से सीमांत राज्यों में रहते हैं'],
                (254,'hi'):['किसी ने कहा : पोर्न बनाम कामोद्दीपन = लेस्बियन सेक्स बनाम रीअल सेक्स'],
                (86,'en'):['O Gaadi-wale panga na le… O police-wale panga na le… aurtein hain action mein, lightly tu mat le re… down down!'],
                (223,'en'):['WE REITERATE OUR COMMITMENT to the values of peace and communal amity even as we continue our struggle'],
                (233,'en'):['Stop yourself, your friends and neighbours from being victims to this illegal method of sterilisation!'],
            }
            for excluded in exclusions.get((aid,lang),[]):candidates.pop(norm(excluded),None)
            ss=data['sections'] if lang=='en' else data.get('sectionsByLanguage',{}).get('hi',[])
            updated=repair(ss,lang,candidates,bodies,changes)
            assert fmt.visible(ss,lang)==fmt.visible(updated,lang),(aid,lang,'wording changed')
            if lang=='en':data['sections']=updated
            elif 'sectionsByLanguage' in data:data['sectionsByLanguage']['hi']=updated
        changed=data!=original
        records.append({'article':aid,'status':'changed' if changed else 'unchanged','changes':changes,'sources':sources,'mapping':mapping,'issues':issues,'beforeHash':digest(path)})
        if changed:pending.append((path,data,digest(path)))
    if mismatches:
        (OUT/'mapping-mismatches.json').write_text(json.dumps(mismatches,indent=2),encoding='utf8')
        raise RuntimeError(f'{len(mismatches)} workbook link mismatches; no files written')
    if apply:
        (OUT/'backups').mkdir(exist_ok=True)
        for p,d,h in pending:
            assert digest(p)==h,'File changed during review: '+str(p)
            backup=OUT/'backups'/p.name
            if backup.exists():raise RuntimeError('Backup exists; refusing to overwrite an earlier run')
            backup.write_bytes(p.read_bytes());p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    report={'applied':apply,'workbook':str(BOOK),'workbookHash':digest(BOOK),'articles':records,
            'summary':{'articlesChecked':len(records),'referencesPreserved':5,'articlesChanged':len(pending),'headingOperations':sum(len(r['changes']) for r in records),'sourceIssues':sum(bool(r.get('issues')) for r in records)}}
    (OUT/('report.json' if apply else 'preview.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report['summary'],indent=2))

if __name__=='__main__':main()
