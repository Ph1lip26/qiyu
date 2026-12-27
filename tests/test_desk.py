import unittest,tempfile,os
from pathlib import Path
from unittest.mock import patch
import desk
class Desk(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
  self.file=self.root/'记录.txt';self.file.write_text('车速 48')
  self.a=dict(scope='folder',kind='agent',query=str(self.root),job='速度',target='记录.txt',memory='X17',skill='按月')
  self.req={'project':str(self.root),'agent':self.a}
  self.prompts=[]
 def go(self,k,*answers):
  self.a['kind']=k
  it=iter(answers)
  def gen(s,u):self.prompts.append((s,u));return next(it)
  return desk.execute(self.req,lambda *a,**kw:None,gen)
 def test_scope(self):
  self.req.pop('project')
  with self.assertRaises(ValueError):self.go('find')
 def test_agent(self):
  self.assertIn('48',self.go('agent','先搜再读','SEARCH 车速','READ 记录.txt','DONE','48'))
  self.assertEqual(len(self.prompts),5)
  self.assertTrue(all('X17' in s and '按月' in s for s,_ in self.prompts[1:]))
 def test_semantic(self):self.assertIn('48',self.go('meaning','车速,速率','1'))
 def test_write(self):
  with patch('desk.BACKUP',self.root/'b'/'notes'),patch('desk.decision',return_value=True):
   self.go('write','新值');self.assertEqual(self.file.read_text(),'新值\n')
   self.assertEqual(next((self.root/'b').rglob('记录.txt')).read_text(),'车速 48')
 def test_create(self):
  with patch('desk.decision',return_value=True):
   self.a['target']='新.md';self.go('write','新');self.assertTrue((self.root/'新.md').exists())
 def test_no_overwrite(self):
  with self.assertRaises(FileExistsError):desk.Project(self.root,self.root).create('记录.txt','new')
 def test_cancel(self):
  with patch('desk.decision',return_value=False):self.go('write','abc')
  self.assertEqual(self.file.read_text(),'车速 48')
 def test_race(self):
  def race(*_):self.file.write_text('other');return True
  with patch('desk.decision',race),self.assertRaises(ValueError):self.go('write','abc')
  self.assertEqual(self.file.read_text(),'other')
 def test_escape(self):
  for x in ('../a.txt','.git/x.py','a/../../xx.md','secret.txt','/etc/passwd'):
   self.a['target']=x
   with self.assertRaises(ValueError):self.go('write')
 def test_terminal(self):self.assertIn('42',desk.isolated('print(6*7)'))
 def test_unittest(self):self.assertIn('Ran 1 test',desk.isolated('import unittest\nclass T(unittest.TestCase):\n def test_sum(self):self.assertEqual(2+3,5)\nunittest.main()'))
 def test_deny(self):
  for x in [f'open({str(self.file)!r})',f'open({str(self.file)!r},"w")','import socket;socket.socket().connect(("127.0.0.1",1))','import subprocess;subprocess.run(["/bin/echo"])']:
   self.assertIn('PermissionError',desk.isolated(x))
