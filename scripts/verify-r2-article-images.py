"""Verify public image responses against the staged byte sizes (no credentials)."""
import concurrent.futures
import json
import sys
import urllib.request
from pathlib import Path

audit = Path(__file__).resolve().parents[1] / 'article-completion/r2-image-audit'
manifest = json.loads((audit / 'upload-manifest.json').read_text(encoding='utf-8'))
start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
end = int(sys.argv[2]) if len(sys.argv) > 2 else len(manifest['files'])

def check(item):
    url = 'https://pub-06b120e976004f06aaeb30d37dd32595.r2.dev/' + item['key']
    try:
        request = urllib.request.Request(url, method='HEAD')
        with urllib.request.urlopen(request, timeout=45) as response:
            size = int(response.headers.get('Content-Length', '-1'))
            mime = response.headers.get('Content-Type', '')
            return {'key': item['key'], 'status': response.status, 'bytes': size,
                    'contentType': mime, 'ok': response.status == 200 and size == item['bytes'] and mime.startswith('image/')}
    except Exception as error:
        return {'key': item['key'], 'ok': False, 'error': str(error)}

with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    results = list(pool.map(check, manifest['files'][start:end]))
(audit / f'public-check-{start}-{end}.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
print(json.dumps({'checked':len(results), 'passed':sum(r['ok'] for r in results), 'failed':[r for r in results if not r['ok']]}))
