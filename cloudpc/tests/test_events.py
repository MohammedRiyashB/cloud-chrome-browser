import unittest
from cloudpc.protocol.events import parse_event
class EventTests(unittest.TestCase):
 def test_valid_key(self):
  self.assertEqual(parse_event('{"type":"key","action":"down","code":"KeyA"}')["code"],"KeyA")
 def test_valid_clipboard_text(self):
  self.assertEqual(parse_event('{"type":"text","text":"hello"}')["text"],"hello")
 def test_rejects_unknown(self):
  with self.assertRaises(ValueError):parse_event('{"type":"shell"}')
 def test_rejects_oversize(self):
  with self.assertRaises(ValueError):parse_event(" "*9000)
 def test_rejects_bool_coordinate(self):
  with self.assertRaises(ValueError):parse_event('{"type":"pointer","x":true,"y":0.4}')
 def test_rejects_large_text(self):
  with self.assertRaises(ValueError):parse_event('{"type":"text","text":"'+"x"*4097+'"}')
if __name__=="__main__":unittest.main()
