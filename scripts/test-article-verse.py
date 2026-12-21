"""Check verse, image and credit boundaries in the rendered language branches."""
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/assets/content/article-content"


def articles():
    for path in ROOT.glob("Article*.json"):
        if not re.fullmatch(r"Article\d+", path.stem):
            continue
        article = json.loads(path.read_bytes())
        for lang in ("en", "hi"):
            sections = article.get("sectionsByLanguage", {}).get(lang, article["sections"])
            yield path.stem, lang, sections


class VerseTests(unittest.TestCase):
    def test_verse_and_credits(self):
        for name, lang, sections in articles():
            for index, section in enumerate(sections):
                with self.subTest(article=name, lang=lang, section=index):
                    if section["type"] == "poetry":
                        lines = section["content"][lang]
                        self.assertIsInstance(lines, list)
                        self.assertTrue(lines and lines[0] and lines[-1])
                        self.assertTrue(all(isinstance(line, str) for line in lines))
                    if section["type"] == "poetryAuthor":
                        self.assertGreater(index, 0)
                        self.assertNotIn(sections[index - 1]["type"], ("imageCombo", "bannerImage"))
                        self.assertRegex(section["content"][lang], r"^- [^\s–—-]")
                    if section.get("variant") == "poem":
                        # Side images stack after the entire poem on small screens.
                        for item in section["items"][:-1]:
                            self.assertNotIn(item["type"], ("imageCombo", "bannerImage"))
                        for item in section["items"]:
                            if item.get("class") == "poem-credit":
                                self.assertRegex(item["content"][lang], r"^- [^\s–—-]")

    def test_article9(self):
        for name, lang, sections in articles():
            if name != "Article9":
                continue
            with self.subTest(lang=lang):
                excerpt, song = [s["content"][lang] for s in sections if s["type"] == "poetry"]
                self.assertEqual(len(excerpt), 4)
                stanzas = "\n".join(song).split("\n\n")
                self.assertEqual([len(s.splitlines()) for s in stanzas], [5, 3, 3, 3, 3, 3])
                photos = [i for i, s in enumerate(sections) if s["type"] == "imageCombo"]
                self.assertEqual(len(photos), 2)
                self.assertEqual(sections[photos[0] - 1]["type"], "poetryAuthor")
                self.assertEqual(sections[photos[1] - 1]["content"][lang], song)


if __name__ == "__main__":
    unittest.main()
