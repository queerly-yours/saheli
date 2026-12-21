"""Move lone trailing images to a body break without changing text or images."""
import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'article-completion/editorial-review/single-image-placement.json'


def image_count(node):
    if isinstance(node, list):
        return sum(image_count(v) for v in node)
    if not isinstance(node, dict):
        return 0
    if node.get('type') == 'bannerImage':
        return 1
    return int(node.get('type') == 'image') + sum(image_count(v) for v in node.values())


def text(node, lang):
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return ' '.join(text(v, lang) for v in node)
    if isinstance(node, dict):
        if lang in node:
            return text(node[lang], lang)
        return ' '.join(text(node[k], lang) for k in ('content', 'items', 'text') if k in node)
    return ''


changes = []
for path in sorted((ROOT / 'src/assets/content/article-content').glob('Article*.json')):
    if not re.fullmatch(r'Article\d+', path.stem):
        continue
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    changed = False
    for lang, sections in [('en', data['sections']), *data.get('sectionsByLanguage', {}).items()]:
        if not sections or image_count(sections) != 1 or sections[-1]['type'] not in ('imageCombo', 'bannerImage'):
            continue
        before = copy.deepcopy(sections)
        image = sections.pop()
        weights = [len(text(s, lang)) for s in sections]
        total = sum(weights)
        # Never separate a heading from its following paragraph or split a list/box.
        breaks = [i for i in range(1, len(sections))
                  if sections[i-1]['type'] in ('paragraph', 'paragraphCombo', 'list', 'customYellowBox', 'poetry', 'poetryAuthor')
                  and sections[i]['type'] != 'poetryAuthor'
                  and 'editorial-signatory' not in sections[i].get('class', '')]
        target = min(breaks, key=lambda i: abs(sum(weights[:i]) - total * .45)) if breaks else 0
        sections.insert(target, image)
        assert [s for i, s in enumerate(sections) if i != target] == before[:-1]
        assert sections[target] == before[-1]
        assert image_count(sections) == 1
        changes.append({'article': path.stem, 'language': lang, 'oldIndex': len(before)-1,
                        'newIndex': target, 'placement': 'body break' if target else 'lead image'})
        changed = True
    if changed:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

REPORT.parent.mkdir(parents=True, exist_ok=True)
REPORT.write_text(json.dumps({'changedArticles': len({r['article'] for r in changes}),
    'changedLanguageVersions': len(changes), 'changes': changes,
    'validation': 'Text, image objects, and non-image section order preserved.'}, indent=2)+'\n', encoding='utf-8')
print(f'Moved images in {len(changes)} language versions across {len({r["article"] for r in changes})} articles.')
