import unittest
from assist import patch,calculate,structured,direct
from unittest.mock import Mock
class Safety(unittest.TestCase):
 def test_calc(self):
  self.assertEqual(calculate('3*(2+5)'), '21')
  self.assertIsNone(calculate('open(1)'))
 def test_retry(self):
  gen=Mock(side_effect=['{}','{"old":"one","new":"two"}'])
  self.assertEqual(patch('one\r\nnext','替换',gen,''),'two\r\nnext')
 def test_ambiguous(self):
  with self.assertRaises(ValueError):patch('X X','“X”改成“Y”',None,'')
 def test_scope(self):
  for folder,word in [(False,'尚未授权'),(True,'已选择')]:
   self.assertIn(word,direct(dict(messages=[dict(content='你能读写本地文件吗？')],hasFolder=folder),Mock()))
 def test_sep(self):
  self.assertEqual(patch('状态,未知\r\n保留,空格  ','把状态字段改为已完成。',None,''),'状态,已完成\r\n保留,空格  ')
 def test_reject(self):
  with self.assertRaises(ValueError):structured('','',lambda *_:'not json',lambda x:True)
 def test_hundred(self):
  old=''.join(f'{i:03d},N\n' for i in range(100))
  self.assertEqual(patch(old,'把第 058 号记录的 N 改成 Y',None,''),old.replace('058,N','058,Y'))
