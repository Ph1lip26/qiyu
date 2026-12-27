import tempfile,unittest
from pathlib import Path
from agent import task

class Group(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.root=Path(tmp.name)
  for area in ('处理文件','输出文件'):(self.root/area).mkdir()
  self.f=self.root/'处理文件/甲.md';self.f.write_text('计划 A17')
  (self.root/'输出文件/乙.md').write_text('完成 K83')
 def ask(self,names,*answers):
  replies=iter(answers)
  self.events=[]
  return task(dict(agent=dict(mode='research',query=names,job='对照进度，追加结果')),lambda e,**k:self.events.append(e),lambda *_:next(replies),self.root,self.root/'backup',lambda *_:self.fail())
 def test_readonly(self):
  result=self.ask('甲\n乙','计划 [1] 完成 [2]')
  self.assertIn('输出文件/乙.md · 第 1 行',result)
  self.assertNotIn('proposal',self.events)
  self.assertEqual(self.f.read_text(),'计划 A17')
 def test_limit(self):
  with self.assertRaisesRegex(ValueError,'1–5'):self.ask('甲\n乙\n丙\n丁\n戊\n己')
 def test_ambiguous(self):
  (self.root/'输出文件/甲.md').write_text('x')
  with self.assertRaisesRegex(ValueError,'未唯一'):self.ask('甲')
 def test_partial(self):
  with self.assertRaisesRegex(ValueError,'未唯一'):self.ask('处理')
 def test_bad_ref(self):
  result=self.ask('甲','虚构 [99]','虚构 [0]')
  self.assertNotIn('虚构',result);self.assertIn('已隐藏',result)
 def test_retry(self):
  self.assertIn('成功 [1]',self.ask('甲','缺失','成功 [1]'))
 def test_no_hit(self):
  self.assertIn('未找到依据',self.ask('甲','未找到依据'))
 def test_lookup(self):
  self.f.write_text(''.join(f'记录{i}\n' for i in range(300))+'特殊样件')
  self.assertIn('第 301 行',self.ask('甲','特殊样件','特殊样件 [19]'))
 def test_untrusted(self):
  self.f.write_text('记录\n'*800)
  self.assertNotIn('K83',self.ask('甲','../输出文件/乙.md','只有记录 [1]'))
