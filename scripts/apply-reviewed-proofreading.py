"""Apply individually reviewed source corrections and conservative typography fixes."""
import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'article-completion/editorial-review/full-proofreading'
BACK = OUT/'backups'
BACK.mkdir(exist_ok=True)
comparison = json.loads((OUT/'comparison.json').read_text(encoding='utf-8'))
lookup = {(r['article'],r['language']):r for r in comparison}

# These replacements were reviewed in context against Word text or the rendered PDF.
RULES = {
 3: [('dedicated to creating story','dedicated to creating a story'),('Kaun Jaat was surely was','Kaun Jaat surely was')],
 29: [('ill-reated','ill-treated')],
 43: [('(lCMR)','(ICMR)'),('Depa Provera','Depo Provera'),('carried on nearly 20 years','carried out nearly 20 years'),
      ('caught unaware,','caught unawares,'),('government had to tackle first','government had to be tackled first'),
      ('had no ease for defending','had no case for defending'),('Delhi hut also','Delhi but also'),
      ('whether be had','whether he had'),('governments"','government\'s"'),('locus standing','locus standi'),
      ('Indian package is the same','Indian package insert is the same'),('invasive contraceptions','invasive contraceptives'),
      ('going to be smooth, It','going to be smooth. It'),('This is-most unacceptable','This is most unacceptable')],
 46: [('other women organizations','other women’s organizations'),('local needs, a word of caution','local needs. A word of caution'),
      ('The new sets of disincentives','The new set of disincentives'),('town or city which','town or city… which'),
      ('all the funds available will','all the funds available ... will'),('by their employees. Promotion','by their employees... Promotion')],
 62: [('also coming also to the fore','also coming to the fore')],
 101: [('intemal planning','internal planning')],
 119: [('link ttp://www.isna.org','link http://www.isna.org')],
 130: [('stnut or repress','stunt or repress')],
 144: [('to till existing gaps','to fill existing gaps')],
 162: [('on the 3 of March 2010','on the 3rd and 4th of March 2010')],
 178: [('their presents needs','their present needs')],
 209: [('Presidents assent','President’s assent')],
 237: [('what the films is really','what the film is really'),('a cigarette company an advertising brand','a cigarette company and advertised a brand'),
       ('rules were framed implementing','rules were framed for implementing'),('arrange to take part','arrange or take part'),
       ('her form of body','her form or body'),('Whatever our objects to','Whatever our objections to'),
       ('For greater debate','Far greater debate'),('Patnaik’ sexual','Patnaik’s sexual'),('SO we shall','So we shall'),
       ('magazines, televisions and radio','magazines, television and radio')],
 245: [('a fare share','a fair share'),('Lata Mittal Shehnaaz','Lata Mittal, Shehnaaz'),('Shah Banu to mention','Shah Banu, to mention'),
       ('have been occasion to','have been occasions to'),('Travencore','Travancore'),('under no circumstance would','under no circumstances would'),
       ('Blangladeshi','Bangladeshis'),('Hence we do need','Hence, we do need')],
 284: [('to jeopardies the future','to jeopardise the future')],
 288: [('a Universal Civil Code','a Uniform Civil Code'),('service condition;,','service conditions;'),('Sayoginis','Sahyoginis'),
       ('wind out of our sales','wind out of our sails'),('who tayed away','who stayed away'),('this is was','this was'),
       ('strengthened expanded','strengthened, expanded'),('Of course some activities','Of course, some activities')],
 309: [('‘Paridhi’asought','‘Paridhi’ sought'),('Somehow I was convinced','Somehow, I was convinced')],
 425: [('campaigns broadbased','campaigns broad-based')],
}

CLUSTERS = {
 (4,'en'): [('asmisconceptions','as misconceptions')],
 (9,'en'): [('aazadhaintere','aazad hain tere'),('takterihai','tak teri hai'),('Terasutwanjismhaitera','Tera sutwan jism hai tera'),
   ('kijaan','ki jaan'),('karchalna','kar chalna'),('takraatbaakihai','tak raat baaki hai'),
   ('Garajkarharkadamrakhna','Garaj kar har kadam rakhna'),('kibhedbhavbaakihai','ki bhedbhav baaki hai'),
   ('kinafrat-hinsabaakihai','ki nafrat-hinsa baaki hai'),('kidashatbaakihai','ki dashat baaki hai'),
   ('kipitrasattabaakihai','ki pitrasatta baaki hai'),('homophobia baakihai','homophobia baaki hai'),
   ('oneyear-old-question','one-year-old-question'),('kyakuchbadlahai','kya kuch badla hai'),('JantarMantar','Jantar Mantar'),
   ('Dr. Siras(see','Dr. Siras (see'),('The Persecution of Late Dr. Siras).','The Persecution of Late Dr. Siras’).')],
 (24,'hi'): [('चाइल्डराइट्स','चाइल्ड राइट्स'),('वूमेन्ससेन्टर','वूमेन्स सेन्टर')],
 (41,'hi'): [('एण्डडेवलपमेंट','एण्ड डेवलपमेंट')],
 (67,'en'): [('NitishKataria','Nitish Kataria'),('Prof.PremChowdhry','Prof. Prem Chowdhry')],
 (84,'en'): [('emphasison','emphasis on'),('hasbeen','has been')],
 (98,'en'): [('BamangTago','Bamang Tago'),('HechinHaokip','Hechin Haokip'),('MhonKikon','Mhon Kikon')],
 (104,'en'): [('trulyembrace','truly embrace'),('ourperceptions','our perceptions')],
 (150,'en'): [('mattersaffecting','matters affecting'),('womenagainst','women against')],
 (162,'en'): [('Sirashas','Siras has'),('Chairof','Chair of'),('inwhat','in what'),('GautamBhan','Gautam Bhan'),
              ('SaleemKidwai','Saleem Kidwai'),('PratibhaDevisinghPatil','Pratibha Devisingh Patil')],
 (168,'hi'): [('डायग्नोस्टिकतकनीकनियमन','डायग्नोस्टिक तकनीक नियमन'),('आईसीएमआरद्वारा','आईसीएमआर द्वारा'),
             ('फिरउन','फिर उन'),('औरचर्चाऐं','और चर्चाऐं')],
 (175,'hi'): [('एहलरिचविचारकों','एहलरिच विचारकों')],
 (178,'hi'): [('चाइल्डराइट्स','चाइल्ड राइट्स'),('वूमेन्ससेन्टर','वूमेन्स सेन्टर')],
 (213,'en'): [('theStanding','the Standing'),('thetitle','the title'),('Hencethe','Hence the')],
 (263,'en'): [('andalso','and also')],
 (265,'en'): [('DrugsController','Drugs Controller'),('Bhadrachalammandal','Bhadrachalam mandal'),('SwasthyaAbhiyan','Swasthya Abhiyan')],
 (297,'en'): [('that ofa strong','that of a strong'),('variety ofarm','variety of arm')],
 (442,'en'): [('out toSAHELI','out to SAHELI')],
 (513,'hi'): [('मेंपोस्ट','में पोस्ट'),('मार्टमकिए','मार्टम किए'),('मार्टमनहीं','मार्टम नहीं'),('कियागया','किया गया')],
}


def get(d,path):
    for k in path:d=d[k]
    return d


def set_value(d,path,value):
    parent=get(d,path[:-1]);parent[path[-1]]=value


changes=[]
missing=[]
for p in sorted((ROOT/'src/assets/content/article-content').glob('Article*.json')):
    if not re.fullmatch(r'Article\d+',p.stem):continue
    before=(BACK/p.name).read_bytes() if (BACK/p.name).exists() else p.read_bytes();data=json.loads(before)
    aid=p.stem;n=int(aid[7:]);notes=[]
    for lang in ('en','hi'):
        record=lookup[(aid,lang)]
        for u in record['units']:
            for path in u['paths']:
                old=get(data,path)
                if not isinstance(old,str):continue
                new=old
                if '<' not in old and '>' not in old:
                    # Typography only: do not alter line breaks, punctuation choices, or word order.
                    new=new.translate(str.maketrans({'ﬀ':'ff','ﬁ':'fi','ﬂ':'fl','ﬃ':'ffi','ﬄ':'ffl'}))
                    new=re.sub(r'(?<=\S)[ \t\u00a0]+(?=[,;!?])','',new)
                if lang=='en':
                    for a,b in RULES.get(n,[]):
                        if a in new:new=new.replace(a,b)
                for a,b in CLUSTERS.get((n,lang),[]):
                    if a in new:new=new.replace(a,b)
                if new!=old:
                    set_value(data,path,new)
                    notes.append({'language':lang,'path':path,'before':old,'after':new,
                                  'source':u.get('source'),'locator':u.get('locator'),
                                  'basis':'Reviewed source correction and/or typographic spacing/ligature normalization'})
    if n==237:
        sections=data['sections']
        damaged=next((s for s in sections if s.get('type')=='paragraph' and 'public moralitdefines' in s.get('content',{}).get('en','')),None)
        if damaged:
            old=damaged['content']['en']
            start=old.index('defines indecent representation')
            end=old.index('defines indecent representation',start+1)
            damaged['content']['en']=old[:start]+old[end:]
            notes.append({'language':'en','before':old,'after':damaged['content']['en'],
                          'basis':'Removed duplicated passage; compared with Word master.'})
        duplicate=next((s for s in sections if s.get('type')=='paragraph' and s.get('content',{}).get('en','').endswith('namelity? ')),None)
        if duplicate:
            sections.remove(duplicate)
            notes.append({'language':'en','before':duplicate['content']['en'],'after':'',
                          'basis':'Removed damaged duplicate; complete source-backed paragraph retained immediately after it.'})
    if notes:
        if not (BACK/p.name).exists():(BACK/p.name).write_bytes(before)
        p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        changes.append({'article':aid,'changes':notes})

(OUT/'applied-corrections.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'Updated {len(changes)} articles; {sum(len(r["changes"]) for r in changes)} text corrections.')
