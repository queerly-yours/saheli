"""Download the two large anthology PDFs previously explicitly authorized by the user."""
import concurrent.futures
import json
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'article-completion/pullquote-audit/sources'
IDS=['1QEDjIjVYCPMnOfMfgRVOn8ti6v6KqLiy','18QZphZii3wBcoyrGDCpoq7fkNVkGk7al']

class Form(HTMLParser):
    def __init__(self):super().__init__();self.fields={};self.action=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form' and a.get('id')=='download-form':self.action=a.get('action')
        if tag=='input' and a.get('type')=='hidden':self.fields[a['name']]=a.get('value','')

def download(sid):
    dest=DEST/(sid+'.pdf')
    if dest.exists():return {'id':sid,'status':'cached'}
    try:
        with urllib.request.urlopen('https://drive.google.com/uc?export=download&id='+sid,timeout=30) as r:
            form=Form();form.feed(r.read().decode())
        assert form.action=='https://drive.usercontent.google.com/download' and form.fields.get('id')==sid
        url=form.action+'?'+urllib.parse.urlencode(form.fields)
        with urllib.request.urlopen(url,timeout=60) as r:
            first=r.read(1024)
            assert first.startswith(b'%PDF'), 'Download did not return PDF'
            part=dest.with_suffix('.pdf.part');total=len(first);last=0
            with part.open('wb') as f:
                f.write(first)
                while chunk:=r.read(1024*1024):
                    f.write(chunk);total+=len(chunk)
                    if total-last>100*1024*1024:
                        print(sid,round(total/1024/1024),'MB',flush=True);last=total
            part.rename(dest)
        return {'id':sid,'status':'downloaded','bytes':total}
    except Exception as e:return {'id':sid,'status':str(e)}

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(download,IDS))
(ROOT/'article-completion/editorial-review/full-proofreading/anthology-downloads.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results),flush=True)
