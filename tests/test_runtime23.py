import unittest,io,zipfile,tempfile
from pathlib import Path
from runtime23 import exact_quantity,summary,verify_text,choose,enrich,contradictions
from sheet import rows
class RuntimeTests(unittest.TestCase):
 def test_hours(self):
  self.assertEqual(exact_quantity('三天有多少小时？'),'72')
  self.assertEqual(exact_quantity('一周等于多少分钟'),'10080')
 def test_age(self):
  self.assertEqual(exact_quantity('小王比小张小5岁，小张比小李大7岁，小李20岁。小王几岁？'),'22')
  self.assertIsNone(exact_quantity('甲比乙大5岁，乙比甲大3岁，乙20岁。甲几岁？'))
  self.assertIsNone(exact_quantity('甲比乙小5岁，乙3岁。甲几岁？'))
 def test_alias_link(self):
  docs={'甲.md':'aliases: [青龙]\n# 说明\n地名：松江\n[[乙]]','乙.md':'# 变更\n地名：黄浦'}
  hits=enrich('青龙',docs,[])
  self.assertEqual({x['path'] for x in hits},set(docs))
  self.assertIn('地名',contradictions(hits))
  docs['乙.md']='# 新版\n地名：松江'
  self.assertFalse(contradictions(enrich('青龙',docs,[])))
 def test_proof(self):
  self.assertNotEqual(verify_text('我已经帮你写入文件'),'我已经帮你写入文件')
 def test_recall(self):
  m=[dict(role='user',content='目标：车载系统编号 X78，禁止外发。')]+[dict(role='assistant',content='收到')]*50
  self.assertIn('X78',summary(m,'车载编号'))
 def test_sheet(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   z.writestr('xl/worksheets/sheet1.xml','<worksheet><sheetData><row><c r="A1"><v>42</v></c><c r="B1" t="inlineStr"><is><t>车速</t></is></c></row></sheetData></worksheet>')
  self.assertIn('B1=车速',rows(b.getvalue()))
 def test_auto(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   for name in ('Qwen3.5-9B-Uncensored-4bit','Qwen3.5-4B-4bit'):
    folder=root/'models'/name;folder.mkdir(parents=True);(folder/'verified.local').touch()
   def pick(q):return choose({'messages':[dict(content=q)]},None,root)
   self.assertIn('4B',pick('你好'))
   self.assertIn('9B',pick('分析两段代码'))

from unittest.mock import patch
import desk
class ProjectTests(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.f=Path(tmp.name).resolve()
  self.target=self.f/'车辆试题.txt'
  self.target.write_text('状态：待办。')
  (self.f/'常用词.md').write_text('英语词汇')
  self.log=[]
 def call(self,k,job,approve,**extras):
  form=dict(mode='desk',kind=k,job=job,query=str(self.f),scope='folder',target=self.target.name,**extras)
  with patch('desk.decision',return_value=approve):
   return desk.execute(dict(agent=form,project=str(self.f)),lambda ev,**data:self.log.append((ev,data)),None)
 def test_index(self):
  import urllib.parse,re
  self.call('index','索引.md',False)
  self.assertFalse((self.f/'索引.md').exists())
  self.call('index','索引.md',True)
  body=(self.f/'索引.md').read_text()
  self.assertIn('## 车辆工程',body);self.assertIn('## 英语',body)
  links=re.findall(r'\]\(\./([^)]*)\)',body)
  self.assertEqual(len(links),2)
  for link in links:self.assertTrue((self.f/urllib.parse.unquote(link)).exists())
  with self.assertRaises(ValueError):self.call('index','索引.md',True)
 def test_restore(self):
  self.call('write','把“待办”改为“完成”',True)
  undo=self.log[-1][1]
  self.target.write_text('其他修改')
  with self.assertRaises(ValueError):self.call('write','回滚',True,restore=undo['restore'],version=undo['version'])
  self.assertEqual(self.target.read_text(),'其他修改')
 def test_list(self):
  self.assertIn(self.target.name,self.call('list','目录',False))
