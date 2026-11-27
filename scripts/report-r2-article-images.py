"""Render the upload and rendering audit from recorded verification evidence."""
import html
import json
from pathlib import Path

p = Path(__file__).resolve().parents[1] / 'article-completion/r2-image-audit'
read = lambda name: json.loads((p / name).read_text(encoding='utf-8'))
manifest = read('upload-manifest.json')
progress = read('upload-progress.json')
changes = read('json-image-report.json')
without = read('articles-without-prepared-images.json')
checked = {}
for f in p.glob('browser-check-*.json'):
    for item in json.loads(f.read_text(encoding='utf-8')):
        checked[item['key']] = item
verified = sum(x['loaded'] for x in checked.values())
rows = ''.join(f"<tr><td>{r['article']}</td><td>{r['images']}</td><td>{len(r['added']['sections'])}</td><td>{len(r['added'].get('hi', []))}</td></tr>" for r in sorted(changes, key=lambda r:int(r['article'][7:])))
conversions = ''.join(f"<li>{html.escape(f['key'])}: {f['format']} → PNG</li>" for f in manifest['files'] if f['converted'])
report = f'''<!doctype html><meta charset="utf-8"><title>Article image repair report</title>
<style>body{{font:16px/1.6 system-ui;max-width:1050px;margin:36px auto;padding:0 24px;color:#222}}h1,h2{{color:#54298a}}table{{border-collapse:collapse;width:100%}}td,th{{padding:8px;border-bottom:1px solid #ddd;text-align:left}}.stats{{background:#f1eafa;padding:20px}}img{{max-width:100%}}code{{overflow-wrap:anywhere}}</style>
<h1>Article image repair report</h1>
<div class="stats"><b>{progress['uploadedFiles']:,} / {manifest['images']:,} images uploaded</b> across {manifest['articleFolders']} article IDs.<br>
<b>{verified:,} images verified loading and decoding in Chrome.</b><br>313 article JSON files updated; 200 have no prepared image files.</div>
<h2>What was fixed</h2><ul>
<li>Uploaded numbered image files under <code>saheli-images/articles/ArticleID/number.ext</code>. R2 creates article folders from these object prefixes.</li>
<li>Connected all 1,108 prepared images to the English and Hindi article content. Retained existing inline positions; placed previously unreferenced images in galleries at the end of the article.</li>
<li>Corrected filenames in Articles 3, 14, 225 and 299.</li>
<li>Fixed standalone image blocks to resolve article-relative paths through the R2 image base URL.</li>
<li>Converted 10 unsupported or mislabelled files into real PNGs. Excluded two 1×1 spacer images (Articles 465 and 468).</li></ul>
<h2>Verification</h2><ul>
<li>All 513 canonical article JSONs parse. Every relative article image reference has a matching prepared object key.</li>
<li>Compared all 313 updated files with backups: original text and existing image positions remain intact, apart from the intended filename corrections.</li>
<li>Angular production build passed. Existing stylesheet budget warning remains (11.27 kB versus 10 kB).</li>
<li>Browser checks inspect actual loaded image dimensions. The separate command-line HEAD check was rejected with HTTP 403 and is not used as evidence of missing objects.</li>
<li>Article113 verified in English and Hindi; see screenshot below.</li></ul>
<p><strong>Deployment:</strong> R2 uploads are live. The JSON and renderer edits are in the local workspace and need the project's normal deployment to appear on the hosted site.</p>
<p><strong>Placement scope:</strong> New galleries use the existing responsive newsletter styling. Their exact inline positions have not been matched to every source newsletter.</p>
<img src="hindi-gallery-verified.jpg" alt="Hindi Article113 with both uploaded images displayed">
<h2>Converted files</h2><ul>{conversions}</ul>
<h2>Updated articles</h2><p>“Added” counts are image references added to the relevant language branch; existing references were retained.</p>
<table><thead><tr><th>Article</th><th>Images</th><th>Added English</th><th>Added Hindi</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Articles without prepared source images ({len(without)})</h2><p>No images were invented or borrowed from other articles. These article files were untouched by this image repair.</p><p>{', '.join(without)}</p>
<h2>Evidence files</h2><p><a href="upload-manifest.json">Image and source manifest</a> · <a href="upload-progress.json">Completed upload batches</a> · <a href="json-image-report.json">JSON changes</a> · <a href="reference-validation.json">Reference validation</a></p>
'''
(p / 'report.html').write_text(report, encoding='utf-8')
print(json.dumps({'uploaded':progress['uploadedFiles'],'browserVerified':verified,'articleFolders':manifest['articleFolders']}))
