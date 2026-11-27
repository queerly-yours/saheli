"""Regression checks for marker repair, source matching and yellow-box lists."""
import importlib.util, unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location('lists',Path(__file__).with_name('repair-article-lists.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def paragraph(text):return {'type':'paragraph','content':{'en':text}}
def repair(seq,lookup=None,groups=None):
    return m.transform(seq,'en',lookup or {},groups or [],[],set())

class ListRepairTests(unittest.TestCase):
    def test_yellow_box_ten_points(self):
        seq=[{'type':'customYellowBox','class':'keep-me','items':[paragraph(f'{i}. Point {i} has 2026 as a date.') for i in range(1,11)]}]
        result=repair(seq)[0]
        self.assertEqual(result['class'],'keep-me')
        self.assertEqual(len(result['items']),1)
        self.assertEqual([i['value'] for i in result['items'][0]['items']['en']],list(range(1,11)))
        self.assertIn('2026',result['items'][0]['items']['en'][0]['text'])

    def test_roman_sequence(self):
        result=repair([paragraph(f'{i}. Text for item') for i in ['i','ii','iii','iv','v','vi']])
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['markerType'],'lower-roman')
        self.assertEqual([i['value'] for i in result[0]['items']['en']],list(range(1,7)))

    def test_numbered_link_and_name_initial_preserved(self):
        original={'type':'list','style':'bullet','items':{'en':[{'type':'link','text':'3. S. Raman','url':'https://example.com/'}]}}
        result=repair([original])[0]
        self.assertEqual(result['start'],3)
        self.assertEqual(result['items']['en'][0]['text'],'S. Raman')
        self.assertEqual(result['items']['en'][0]['url'],'https://example.com/')
        self.assertEqual(m.wordcheck(m.visible(original,'en',True)),m.wordcheck(m.visible(result,'en',True)))

    def test_non_list_dates_and_prose_untouched(self):
        seq=[paragraph('2026. This is a year.'),paragraph('There are 1.5 million people.'),paragraph('1. A lone ambiguous paragraph.')]
        self.assertEqual(repair(seq),seq)

    def test_restart_and_intervening_prose(self):
        result=repair([paragraph('1. First'),paragraph('2. Second'),paragraph('Commentary'),paragraph('1. New first'),paragraph('2. New second')])
        self.assertEqual([x['type'] for x in result],['list','paragraph','list'])
        self.assertEqual(result[2]['start'],1)

    def test_inline_emphasis_preserved(self):
        combo={'type':'paragraphCombo','content':{'en':[{'type':'paragraph','class':'fw-bold','content':{'en':'1. Important '}},{'type':'paragraph','content':{'en':'text'}}]}}
        result=repair([combo,paragraph('2. Next point')])[0]
        item=result['items']['en'][0]
        self.assertEqual(item['text'],'Important text')
        self.assertEqual(item['runs'][0]['class'],'fw-bold')
        self.assertEqual(''.join(r['text'] for r in item['runs']),item['text'])

    def test_poem_box_untouched(self):
        seq=[{'type':'customYellowBox','variant':'poem','items':[paragraph('1. Verse'),paragraph('2. Verse')]}]
        self.assertEqual(repair(seq),seq)

    def test_source_nested_list(self):
        lookup={}
        for i,(text,level,value) in enumerate([('Parent one',0,1),('Child one',1,1),('Child two',1,2)]):
            lookup[m.norm(text)]=[{'text':text,'mark':{'style':'number','markerType':'decimal','value':value,'end':0},'source':'test.docx','kind':'newsletter DOCX','index':i,'level':level,'numId':'1'}]
        result=repair([paragraph(t) for t in ['Parent one','Child one','Child two']],lookup)
        children=result[0]['items']['en'][0]['children']
        self.assertEqual(len(children[0]['items']['en']),2)

if __name__=='__main__':unittest.main()
