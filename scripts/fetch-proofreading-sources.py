"""Fetch missing workbook-linked Word masters; never use website article text."""
import concurrent.futures
import io
import json
import re
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'article-completion/editorial-review/full-proofreading'
OUT.mkdir(parents=True, exist_ok=True)
queue = json.loads((ROOT / 'article-completion/editorial-review/december-feedback/proofreading-queue.json').read_text())
jobs = {}
for row in queue:
    for url in row['wordSources']:
        match = re.search(r'(?:/d/|[?&]id=)([^/&?]+)', url)
        if not match:
            continue
        sid = match.group(1)
        local = next((p for folder in ('english-documents', 'hindi')
                      if (p := ROOT / 'article-completion' / folder / (sid+'.docx')).exists()), None)
        if not local:
            jobs[sid] = url


def fetch(pair):
    sid, original = pair
    result = {'id': sid, 'url': original, 'attempts': []}
    dest = OUT / 'sources' / (sid+'.docx')
    if dest.exists():
        return {**result, 'status': 'cached', 'path': str(dest.relative_to(ROOT))}
    for url in (f'https://docs.google.com/document/d/{sid}/export?format=docx',
                f'https://drive.google.com/uc?export=download&id={sid}'):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as response:
                data = response.read(30000000)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                assert 'word/document.xml' in z.namelist()
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(data)
            return {**result, 'status': 'downloaded', 'path': str(dest.relative_to(ROOT))}
        except Exception as exc:
            result['attempts'].append(str(exc))
    return {**result, 'status': 'unavailable without authenticated access'}


with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    results = list(pool.map(fetch, jobs.items()))
(OUT/'source-downloads.json').write_text(json.dumps(results, indent=2)+'\n')
print(json.dumps({'requested': len(results), 'downloaded': sum(r['status']=='downloaded' for r in results)}))
