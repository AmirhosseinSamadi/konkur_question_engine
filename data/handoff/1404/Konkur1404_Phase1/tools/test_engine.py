import copy
import tempfile
import unittest
from pathlib import Path
from engine import validate, mathjax, safe_path, load


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.q = dict(field='ce', level='msc', year=1404, number=1, chapter=None,
                      text=r'Test \(x^2\)', options=['a','b','c','d'], answer=1,
                      key_status='official', images=[])

    def tearDown(self): self.temp.cleanup()
    def check(self, q): return validate([q], self.root, 1)['errors']
    def test_valid(self): self.assertFalse(self.check(self.q))
    def test_missing_options(self):
        for opts in ([None]*4, ['a']*3, ['', 'a','b','c']):
            q=copy.deepcopy(self.q); q['options']=opts; self.assertTrue(self.check(q))
    def test_answer(self):
        for answer in (0, 5, True, [], [1,1], [2,5]):
            q=copy.deepcopy(self.q); q['answer']=answer; self.assertTrue(self.check(q))
        q=copy.deepcopy(self.q); q['answer']=[1,3]; self.assertFalse(self.check(q))
    def test_unavailable_key(self):
        q=copy.deepcopy(self.q); q.update(answer=None,key_status='unresolved'); self.assertFalse(self.check(q))
        q['key_status']='official'; self.assertTrue(self.check(q))
    def test_conflict(self):
        q=copy.deepcopy(self.q); q['key_status']='conflict'; self.assertTrue(self.check(q))
        q['note']='Official key retained; independent result differs'; self.assertFalse(self.check(q))
    def test_duplicate(self): self.assertTrue(validate([self.q,self.q],self.root,2)['errors'])
    def test_count(self): self.assertTrue(validate([self.q],self.root,115)['errors'])
    def test_math(self):
        self.assertEqual(mathjax(r'$x$ and $$y$$'),r'\(x\) and \[y\]')
        q=copy.deepcopy(self.q); q['text']=r'\(x\]'; self.assertTrue(self.check(q))
    def test_image(self):
        q=copy.deepcopy(self.q); q.update(text='<img src="books/1404/a.png">',images=['books/1404/a.png'])
        self.assertTrue(self.check(q))
        (self.root/'books/1404').mkdir(parents=True); (self.root/'books/1404/a.png').write_bytes(b'test')
        self.assertFalse(self.check(q))
        q['images']=[]; self.assertTrue(self.check(q))
    def test_traversal(self):
        for name in ('../bad','/bad','C:/bad','a\\bad'):
            with self.assertRaises(ValueError): safe_path(self.root,name)
    def test_real_115(self):
        root=Path(__file__).resolve().parents[1]/'export'
        rows=load(root/'exchange.all.json')
        self.assertEqual(len(rows),115)
        self.assertFalse(validate(rows,root)['errors'])
        self.assertEqual({q['number'] for q in rows},set(range(1,116)))
        self.assertEqual(rows[30]['key_status'],'conflict')
        self.assertEqual(rows[30]['answer'],3)
        self.assertTrue(all(q['chapter'] is None for q in rows))
        self.assertTrue(rows[7]['ctx'])
        self.assertIn('<img',rows[10]['ctx'])


if __name__=='__main__': unittest.main()
