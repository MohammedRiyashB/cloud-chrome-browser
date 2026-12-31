import unittest
from cloudpc.security.sessions import SessionRegistry
class SessionTests(unittest.TestCase):
 def test_separate_role_tokens(self):
  r=SessionRegistry();s,t=r.create()
  self.assertTrue(r.authenticate(s,"host",t["host"]))
  self.assertFalse(r.authenticate(s,"tv",t["host"]))
  self.assertTrue(r.authenticate(s,"tv",t["tv"]))
 def test_expired_session_removed(self):
  r=SessionRegistry();s,_=r.create();s.expires_at=0
  self.assertIsNone(r.get(s.session_id));self.assertNotIn(s.session_id,r.sessions)
 def test_session_limit(self):
  r=SessionRegistry()
  for _ in range(r.MAX_SESSIONS):r.create()
  with self.assertRaises(RuntimeError):r.create()
  next(iter(r.sessions.values())).expires_at=0
  r.create();self.assertEqual(len(r.sessions),r.MAX_SESSIONS)
if __name__=="__main__":unittest.main()
