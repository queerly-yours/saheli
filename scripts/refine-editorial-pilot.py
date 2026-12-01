"""Apply the reviewed pilot only; keep an immutable pre-edit copy for comparison."""
import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'article-completion/editorial-review'
BACKUP = OUT / 'backups'
BACKUP.mkdir(parents=True, exist_ok=True)

def write(p, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def replace(node, pairs):
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str):
                for old, new in pairs.items():
                    v = v.replace(old, new)
                node[k] = v
            else:
                replace(v, pairs)
    elif isinstance(node, list):
        for v in node:
            replace(v, pairs)

def figure(item, width, en, hi):
    item = copy.deepcopy(item)
    item.update(displayWidth=width, alt={'en': en, 'hi': hi})
    return {'type': 'imageCombo', 'class': 'newsletter-images newsletter-single editorial-figure', 'content': [item]}

for number in (6, 12, 42, 471):
    path = ROOT / f'src/assets/content/article-content/Article{number}.json'
    backup = BACKUP / path.name
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
    d = json.loads(backup.read_text(encoding='utf-8'))
    en, hi = d['sections'], d['sectionsByLanguage']['hi']
    if number == 6:
        replace(en, {'.easons': 'reasons', 'technoloøes': 'technologies', 'pesdcides': 'pesticides',
                     'nuclearisadon': 'nuclearisation', 'recognition must be to': 'recognition must be given to',
                     'http://vww.10iwhmindia.org': 'http://www.10iwhmindia.org', '*Ihe broad': 'The broad',
                     'mi_litarism': 'militarism', '\"Guy?\"': '\"Guy\"', 'others. five-day': 'others. The five-day'})
        en[5]['content']['en'] = re.sub(r'\s*sep-dec 2WS\s*$', '', en[5]['content']['en']).strip() + ' ' + en[7]['content']['en'].strip()
        del en[7]
        for s, title in zip([s for s in en if s['type'] == 'subHeading'],
                            ['Early beginnings of the IWHM', 'The 10th IWHM comes to Delhi', 'Unmet expectations of the IWHM—an opportunity lost']):
            s['content']['en'] = title
        for ss in (en, hi):
            ss[-1] = figure(ss[-1]['content'][0], 180, 'Decorative illustration from the newsletter', 'समाचार पत्रिका का सजावटी चित्र')
    elif number == 12:
        replace(en, {'and ‘en have ensured': 'and men have ensured', 'womens lives': 'women’s lives'})
        en[10]['content']['en'] = 'Decision-making in political parties: Do women have a voice?'
        headers = ['Party', 'Committee', 'No. of women', 'Total members', '% of women']
        rows = [re.split(r'\s{2,}', s['content']['en'].strip()) for s in en[13:25]]
        for row in rows:
            if len(row) == 4:
                row.insert(0, '')
            assert len(row) == 5, row
        table = {'type': 'table', 'rows': {'en': [headers] + rows}}
        hrows = [[s['content']['hi'] for s in hi[12:17]]]
        for start, end in [(17,22),(22,26),(26,31),(31,35),(35,39),(39,44),(44,48),(48,52),(52,57),(57,62),(62,66),(66,71)]:
            row = [s['content']['hi'] for s in hi[start:end]]
            if len(row) == 4:
                row.insert(0, '')
            hrows.append(row)
        hi[72]['content']['hi'] += ' ' + hi[73]['content']['hi']
        for lang, ss, start, end, tab in [('en', en, 11, 25, table), ('hi', hi, 12, 71, {'type': 'table', 'rows': {'hi': hrows}})]:
            img = figure(ss[-1]['content'][0], 440, 'Cartoon about seats reserved for women on a bus', 'बस में महिलाओं के लिए आरक्षित सीटों पर व्यंग्यचित्र')
            ss.pop()
            if lang == 'hi':
                del ss[73]
            ss[start:end] = [tab]
            ss.insert(6, img)
    elif number == 42:
        # The page break split one sentence; preserve its words.
        en[6]['content']['en'] = en[6]['content']['en'].rstrip() + ' ' + en[7]['content']['en'].lstrip()
        en[12]['type'] = 'subHeading'
        en[5]['type'] = 'subHeading'
        replace(en, {'others.~ conferences': 'others.'})
        del en[7]
        songs = ['उठ जाग मेरी बहना', 'हिंदू मंदिर मंदिर बोल', 'मुस्लिम मस्जिद मस्जिद बोल', 'कैसी नीति ये',
                 'इसलिए राह संघर्ष की हम चुनें', 'संगठित हो', 'समझे ये ज़माना', 'डाउन डाउन', 'मशालें ले कर चलना', 'नारीवाद बहना धीरे धीरे आई']
        pattern = '(' + '|'.join(map(re.escape, songs)) + ')'
        for i in range(6, 10):
            text = hi[i]['content']['hi']
            runs = [{'type': 'paragraph', 'class': 'fs-italic' if part in songs else '', 'content': {'hi': part}}
                    for part in re.split(pattern, text) if part]
            assert ''.join(r['content']['hi'] for r in runs) == text
            hi[i] = {'type': 'paragraphCombo', 'content': {'hi': runs}}
        captions = [
            ('Cartoon of a woman singing out', 'खुलकर गाती हुई महिला का व्यंग्यचित्र'),
            ('Illustration of three women singing together', 'साथ गाती हुई तीन महिलाओं का चित्र'),
            ('Cartoon captioned “monologue… is my dialogue”', '“मेरा एकालाप ही मेरा संवाद है” शीर्षक वाला व्यंग्यचित्र')]
        for lang, ss, positions in [('en', en, [6, 10, 20]), ('hi', hi, [5, 9, 17])]:
            images = [im for s in ss if s['type'] == 'imageCombo' for im in s['content']]
            ss[:] = [s for s in ss if s['type'] != 'imageCombo']
            for i in reversed(range(3)):
                ss.insert(positions[i] + 1, figure(images[i], [230, 340, 280][i], *captions[i]))
    else:
        for lang, ss in [('en', en), ('hi', hi)]:
            assert len(ss) == 20 and all(s['type'] == 'paragraph' for s in ss)
            lines = [s['content'][lang] for s in ss]
            ss[:] = [{'type': 'poetry', 'class': 'editorial-verse', 'content': {lang: lines}}]
    write(path, d)
print('Applied pilot: Articles 6, 12, 42, 471. Backups retained.')
