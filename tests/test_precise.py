import unittest,tempfile
from pathlib import Path
from precise import transform
from runtime23 import summary
import desk

class Precision(unittest.TestCase):
 def test_mixed(self):
  self.assertEqual(transform('按升序排列 0.3、1/3、四分之一、-3%，用空格分隔'),'-3% 四分之一 0.3 1/3')
 def test_stable(self):
  self.assertEqual(transform('将1米、100厘米、1200毫米从大到小排，顿号分隔'),'1200毫米、1米、100厘米')
 def test_reverse(self):
  self.assertEqual(transform('把“车速A52”按字符逆序重排'),'25A速车')
  self.assertEqual(transform('把“坡道”按字倒序重排，用空格隔开，不要改字。'),'道 坡')
 def test_fallback(self):
  for text in ['0、2/0 按升序用空格分隔','不要把“时间”按字倒序重排','3米、12 按升序用空格分隔','1、3、5按绝对值升序，用空格','用空格把4、2、1按升序排，解释过程','把1、2、3按升序用空格排，转为JSON']:
   self.assertIsNone(transform(text),text)
 def test_memory(self):
  history=[dict(role='user',content='约束：只改车轮，原始代号 K81。')]
  history += [dict(role='user',content='收到。') for i in range(22)]
  history += [dict(role='user',content='最新代号改为 K98。')]
  result=summary(history,'最新代号')
  self.assertLess(result.index('K81'),result.index('K98'))
  self.assertEqual(result.count('收到'),0)
 def test_two(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d).resolve()
   for name,body in [('a.txt','甲材料'),('ba.txt','不应读取'),('b.txt','乙材料')]:
    (root/name).write_text(body)
   def task(names):
    a=dict(scope='folder',kind='agent',job='比较 a.txt 和 b.txt',query=str(root),named=names,plan='比对')
    calls=[]
    def generate(s,u):
     calls.append(u)
     return '{"tool":"DONE","arg":""}'
    desk.execute(dict(agent=a,project=str(root)),lambda *a,**kw:None,generate)
    return calls[-1]
   text=task(['a.txt','b.txt'])
   self.assertIn('甲材料',text);self.assertIn('乙材料',text);self.assertNotIn('不应读取',text)
   with self.assertRaises(ValueError):task(['a.txt','missing.txt'])
