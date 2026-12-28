import unittest
from unittest.mock import Mock
from evidence import audit, crosscheck

class EvidenceTest(unittest.TestCase):
 def ask(self,docs,job='核对“工时”合计',partial=False):
  v=Mock()
  v.read.side_effect=docs.__getitem__
  return audit(v,list(docs),partial,dict(job=job),Mock(),lambda *_:'{}')

 def test_changed(self):
  v=Mock()
  v.read.side_effect=['工时：3 h','工时：7 h']
  with self.assertRaisesRegex(ValueError,'变化'):
   audit(v,['a.md'],False,dict(job='核对“工时”'),Mock(),lambda *_:'{}')

 def test_ambiguous_sum(self):
  for extra in ['工时尚未确认','工时：不明','工时：计划 3 h','工时：3 天']:
   self.assertIn('无法可靠合计',self.ask({'a.md':'工时：1 h','b.md':'工时：2 h','c.md':extra}))

 def test_partial_sum(self):
  self.assertIn('无法可靠合计',self.ask({'a.md':'工时：1 h','b.md':'工时：2 h'},partial=True))

 def test_scope(self):
  docs={'a.md':'工时：1 h','b.md':'工时：2 h'}
  self.assertNotIn('2 h',self.ask(docs,'核对a.md中的“工时”'))
  self.assertIn('证据不足',self.ask(docs,'核对c.md中的“工时”'))

 def test_changed_supplement(self):
  v=Mock()
  v.read.side_effect=['车速20','车速30']
  with self.assertRaisesRegex(ValueError,'变化'):
   crosscheck(v,['a.md'],'车速',Mock())
