import unittest
from cloudpc.protocol.events import parse_event

class EventTests(unittest.TestCase):
    def test_valid_key(self): self.assertEqual(parse_event('{"type":"key","action":"down","code":"KeyA"}')['code'], 'KeyA')
    def test_rejects_unknown(self):
        with self.assertRaises(ValueError): parse_event('{"type":"exec"}')
    def test_rejects_oversize(self):
        with self.assertRaises(ValueError): parse_event(' ' * 2049)
    def test_pointer_bounds(self):
        with self.assertRaises(ValueError): parse_event('{"type":"pointer","x":2,"y":0.5}')

if __name__ == '__main__': unittest.main()
