"""Apply structural corrections and a reversible image-layout pass, not proofreading."""
import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'article-completion/editorial-review/december-feedback'
BACK = OUT / 'backups'
BACK.mkdir(parents=True, exist_ok=True)
records = []

def plain(node, lang):
    if isinstance(node, str): return node
    if isinstance(node, list): return ''.join(plain(x, lang) for x in node)
    if isinstance(node, dict): return plain(node.get(lang, node.get('content', '')), lang)
    return ''

def paragraph(t, lang): return {'type': 'paragraph', 'content': {lang: t}}

def italicize(section, lang, titles):
    if section['type'] != 'paragraph': return
    t = section.get('content', {}).get(lang)
    if section['type'] != 'paragraph' or not isinstance(t, str): return
    parts = re.split('(' + '|'.join(re.escape(x) for x in titles) + ')', t)
    if len(parts) == 1: return
    section.update(type='paragraphCombo', content={lang: [dict(paragraph(p, lang), **{'class': 'fs-italic' if p in titles else ''}) for p in parts if p]})

for path in sorted((ROOT / 'src/assets/content/article-content').glob('Article*.json')):
    if not re.fullmatch(r'Article\d+', path.stem): continue
    before = (BACK / path.name).read_bytes() if (BACK / path.name).exists() else path.read_bytes()
    d = json.loads(before)
    notes = []
    n = int(path.stem[7:])
    en = d['sections']
    hi = d.get('sectionsByLanguage', {}).get('hi')
    if n == 1:
        listing = next(s for s in en if s['type'] == 'list')
        if listing['items']['en'][-1]['text'].startswith('...and not'):
            idx = en.index(listing)
            last = listing['items']['en'].pop()
            en.insert(idx + 1, paragraph(last['text'], 'en'))
            if listing['items'].get('hi'): listing['items']['hi'].pop()
            notes.append('English final point restored as closing prose per feedback; Hindi closing prose retained.')
        if hi and hi[5]['type'] == 'paragraph':
            hi[5:10] = [{'type': 'list', 'style': 'bullet', 'items': {'hi': [{'type': 'text', 'text': s['content']['hi']} for s in hi[5:10]]}}]
    if n == 3:
        for lang, ss in [('en', en), ('hi', hi)]:
            if not ss: continue
            ss[:] = [s for s in ss if not (s['type'] == 'bannerImage' and s['image']['url'] == '/1.png')]
            image = next((s for s in ss if s['type'] == 'imageCombo' and s['content'][0]['url'] == '/2.png'), None)
            if image:
                ss.remove(image)
                heading = next(s for s in ss if s['type'] == 'subHeading' or (s['type'] == 'paragraph' and s.get('class') == 'fw-bold'))
                heading['type'] = 'subHeading'
                ss.insert(ss.index(heading), image)
        notes.append('Removed /1.png from article references; moved /2.png before actors’ experiences subheading in both languages. Storage files retained.')
    if n == 5:
        listing = next(s for s in en if s['type'] == 'list' and s['style'] == 'bullet')
        raw = listing['items']['en'][0]['text']
        if 'Because like the women' in raw:
            demands, closing = raw.split('Because like the women', 1)
            items = [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*(?=We )', demands) if p.strip()]
            assert len(items) == 8
            listing['items']['en'] = [{'type': 'text', 'text': p} for p in items]
            prose, quote = ('Because like the women' + closing).split('For as Rev.', 1)
            quote = re.sub(r'[\s.…]+$', '', 'For as Rev.' + quote)
            en[en.index(listing)+1:en.index(listing)+1] = [paragraph(re.sub(r'\s+', ' ', prose).strip(), 'en'), paragraph(re.sub(r'\s+', ' ', quote).strip(), 'en')]
            notes.append('Restored eight unique demands and two closing paragraphs; verified against Word master exported through Saheli Chrome and PDF pages 2–3. Hindi already has eight separate demands.')
    if n == 7:
        for lang, ss, start, end in [('en', en, 24, 41), ('hi', hi, 20, 44)]:
            if not ss or ss[start]['type'] != 'paragraph': continue
            lines = [s['content'][lang] for s in ss[start:end]]
            assert all(s['type'] == 'paragraph' for s in ss[start:end])
            ss[start:end] = [{'type': 'poetry', 'class': 'editorial-verse', 'content': {lang: lines}}]
            for s in ss:
                italicize(s, lang, ['Hejje Maatadu'] if lang == 'en' else ['हे जे मातादु', 'हमारी खामोशियों को बोलने दो', 'संगठित हो'])
        for s in en:
            if s['type'] == 'paragraphCombo':
                runs = s['content'].get('en', [])
                for i, run in enumerate(runs[:-1]):
                    if run.get('content', {}).get('en') == 'Sanghathith' and runs[i+1].get('content', {}).get('en', '').startswith(' Ho,'):
                        run['content']['en'] += ' Ho'
                        runs[i+1]['content']['en'] = runs[i+1]['content']['en'][3:]
        notes.append('Song lines grouped as italic verse, preserving all existing English/Hindi words and line boundaries; song-name italics completed.')
    # Redistribute only trailing galleries. Existing contextual placements and boxes stay intact.
    for lang, ss in [('en', en), ('hi', hi)]:
        if not ss or n == 3: continue
        start = len(ss)
        while start and ss[start-1]['type'] == 'imageCombo': start -= 1
        trailing = ss[start:]
        if not trailing: continue
        slots = [(i, len(plain(s, lang))) for i,s in enumerate(ss[:start]) if s['type'] in ['paragraph', 'paragraphCombo'] and len(plain(s, lang)) > 100]
        if len(slots) < 4: continue
        images = [copy.deepcopy(im) for group in trailing for im in group['content']]
        if not images or (len(images) == 1 and sum(w for _,w in slots) < 1800) or n == 6: continue
        total = sum(w for _, w in slots)
        targets = []
        for j in range(len(images)):
            target = total * (j + 1) / (len(images) + 1)
            cumulative = 0
            for i, w in slots:
                cumulative += w
                if cumulative >= target:
                    targets.append(i); break
        ss[start:] = []
        grouped = {}
        for target, im in zip(targets, images): grouped.setdefault(target, []).append(im)
        for target, ims in reversed(list(grouped.items())):
            ss.insert(target+1, {'type': 'imageCombo', 'class': 'newsletter-images ' + ('newsletter-single ' if len(ims)==1 else '') + 'editorial-figure', 'content': ims})
        notes.append(f'{lang}: redistributed {len(images)} trailing images at paragraph boundaries. Layout pass only; contextual source review pending.')
    after = (json.dumps(d, ensure_ascii=False, indent=2)+'\n').encode()
    if json.loads(before) != d:
        backup = BACK / path.name
        if not backup.exists(): backup.write_bytes(before)
        path.write_bytes(after)
        records.append({'article':path.stem,'changes':notes})

report = {'date':'2026-12-04','changedArticles':len(records),'records':records,
          'proofreadingPolicy':'Word first; PDF fallback; website not authoritative for spelling or punctuation. Preserve uncertain readings for human review.',
          'limits':'Image redistribution uses paragraph lengths and boundaries, not source-verified semantic anchors. It is not full visual sign-off or completed proofreading.'}
(OUT/'changes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('Changed articles:',len(records))
