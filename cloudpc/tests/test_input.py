import unittest
from unittest.mock import Mock
from cloudpc.vm_host.input import InputController, KEYCODES

class InputTests(unittest.TestCase):
    def setUp(self):
        self.c=InputController("/unused");self.c.qmp=Mock()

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

    def test_modifier_key_down_and_up(self):
        self.c.handle({"type":"key","action":"down","code":"ControlLeft"})
        self.c.handle({"type":"key","action":"up","code":"ControlLeft"})
        self.assertEqual(self.c.qmp.execute.call_count,2)
        self.assertTrue(self.c.qmp.execute.call_args_list[0].args[1]["events"][0]["data"]["down"])
        self.assertFalse(self.c.qmp.execute.call_args_list[1].args[1]["events"][0]["data"]["down"])

    def test_punctuation_and_numpad_codes(self):
        self.assertEqual(KEYCODES["Semicolon"],"semicolon")
        self.assertEqual(KEYCODES["NumpadAdd"],"kp_add")
        self.assertEqual(KEYCODES["F12"],"f12")

    def test_unknown_key_is_ignored(self):
        self.c.handle({"type":"key","action":"down","code":"UnknownKey"})
        self.c.qmp.execute.assert_not_called()

if __name__=="__main__":unittest.main()
