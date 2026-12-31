import unittest
from unittest.mock import Mock
from cloudpc.vm_host.input import InputController
class InputTests(unittest.TestCase):
 def setUp(self):self.c=InputController("/unused");self.c.qmp=Mock()
 def test_pointer_scaling(self):
  self.c.handle({"type":"pointer","x":.5,"y":1.0})
  self.c.qmp.execute.assert_called_once_with("input-send-event",{"events":[
   {"type":"abs","data":{"axis":"x","value":16384}},
   {"type":"abs","data":{"axis":"y","value":32767}}]})
 def test_wheel_pulse(self):
  self.c.handle({"type":"wheel","dx":0,"dy":120})
  self.c.qmp.execute.assert_called_once_with("input-send-event",{"events":[
   {"type":"btn","data":{"down":True,"button":"wheel-down"}},
   {"type":"btn","data":{"down":False,"button":"wheel-down"}}]})
if __name__=="__main__":unittest.main()
