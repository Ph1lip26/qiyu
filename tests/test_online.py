import unittest
from unittest.mock import patch
import online

class OnlineTest(unittest.TestCase):
 def call(self,kind,text,approve=False,reply='LOCAL'):
  return online.online(dict(kind=kind,job=text,memory='do not send',skill='private'),lambda *a,**k:None,lambda *a:reply,lambda e,t,s:approve)
 def test_cancel(self):
  with patch('online.fetch') as f:
   self.assertIn('没有发送',self.call('web','example'))
   f.assert_not_called()
 def test_local(self):
  with patch('online.dispatch') as f:
   self.assertIn('未外发',self.call('route','hello'))
   f.assert_not_called()
 def test_cloud_cancel(self):
  with patch('online.bridge',return_value='dispatch'),patch('online.dispatch') as f:
   self.assertIn('没有发送',self.call('route','task',False,'CLOUD'))
   f.assert_not_called()
 def test_only_job(self):
  with patch('online.bridge',return_value='dispatch'),patch('online.dispatch',return_value='answer') as f:
   self.assertEqual(self.call('route','task',True,'CLOUD'),'answer')
   f.assert_called_once_with('dispatch','task')
 def test_url(self):
  for u in ['http://example.org','file:///etc','https://localhost','https://127.0.0.1','https://a@b.org','https://a.org:81','https://a.local']:
   with self.assertRaises(ValueError):online.endpoint(u)
 def test_local_dns(self):
  with patch('socket.getaddrinfo',return_value=[(0,0,0,0,('127.0.0.1',443))]),patch('subprocess.run') as f:
   with self.assertRaises(ValueError):online.fetch('https://example.org/')
   f.assert_not_called()
 def test_wiki(self):
  with patch('online.fetch',side_effect=['bad','{"query":{"search":[{"title":"ABC","snippet":"sample"}]}}']):
   self.assertIn('zh.wikipedia.org',self.call('web','ABC',True))
 def test_invalid_config(self):
  with patch('online.CONFIG',{}):
   with self.assertRaises(ValueError):online.bridge()
