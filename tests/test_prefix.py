import unittest,time
from unittest.mock import patch
from types import SimpleNamespace
from prefix import Prefix

class Memory(unittest.TestCase):
 def setUp(self):
  self.cache=Prefix()
  self.cache.select('one')
  self.layers=[SimpleNamespace(nbytes=64,state=[1])]
  with patch('prefix.pressure',return_value=1):
   self.cache.save([1,2],2,self.layers)
 def test_snapshot(self):
  self.layers[0].state.append(2)
  self.assertEqual(self.cache.layers[0].state,[1])
 def test_owner(self):
  self.cache.select('two')
  self.assertIsNone(self.cache.layers)
  self.assertFalse(self.cache.ids)
 def test_no_session(self):
  self.cache.select(None)
  self.assertIsNone(self.cache.layers)
 def test_budget(self):
  self.cache.clear()
  with patch('prefix.pressure',return_value=1):
   self.cache.save([1],1,[SimpleNamespace(nbytes=769*1024**2)])
  self.assertIsNone(self.cache.layers)
 @patch('prefix.pressure',return_value=2)
 def test_warning(self,_):
  self.assertTrue(self.cache.expire(120))
  self.cache.save([1],1,self.layers)
  self.assertIsNone(self.cache.layers)
 @patch('prefix.pressure',return_value=1)
 def test_expiry(self,_):
  self.assertFalse(self.cache.expire(120))
  self.cache.saved=time.monotonic()-121
  self.assertTrue(self.cache.expire(120))
