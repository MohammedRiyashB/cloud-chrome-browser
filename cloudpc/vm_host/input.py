"""QMP keyboard/mouse injection and Unicode text delivery to the isolated VM display."""
from __future__ import annotations
import os, subprocess
from typing import Any
from .qmp import QMPClient

# Browser KeyboardEvent.code -> QEMU QKeyCode. Unknown codes are ignored.
KEYCODES = {
    **{f"Key{chr(65+i)}": chr(97+i) for i in range(26)},
    **{f"Digit{i}": str(i) for i in range(10)},
    "Backquote":"grave", "Minus":"minus", "Equal":"equal",
    "BracketLeft":"bracket_left", "BracketRight":"bracket_right",
    "Backslash":"backslash", "Semicolon":"semicolon", "Quote":"apostrophe",
    "Comma":"comma", "Period":"dot", "Slash":"slash", "IntlBackslash":"less",
    "Space":"spc", "Enter":"ret", "NumpadEnter":"kp_enter", "Escape":"esc",
    "Backspace":"backspace", "Tab":"tab", "ArrowUp":"up", "ArrowDown":"down",
    "ArrowLeft":"left", "ArrowRight":"right", "Home":"home", "End":"end",
    "PageUp":"pgup", "PageDown":"pgdn", "Delete":"delete", "Insert":"insert",
    "ShiftLeft":"shift", "ShiftRight":"shift", "ControlLeft":"ctrl", "ControlRight":"ctrl",
    "AltLeft":"alt", "AltRight":"alt", "MetaLeft":"meta_l", "MetaRight":"meta_r",
    "CapsLock":"caps_lock", "ContextMenu":"menu", "PrintScreen":"print",
    "ScrollLock":"scroll_lock", "Pause":"pause", "NumLock":"num_lock",
    "Numpad0":"kp_0", "Numpad1":"kp_1", "Numpad2":"kp_2", "Numpad3":"kp_3",
    "Numpad4":"kp_4", "Numpad5":"kp_5", "Numpad6":"kp_6", "Numpad7":"kp_7",
    "Numpad8":"kp_8", "Numpad9":"kp_9", "NumpadAdd":"kp_add",
    "NumpadSubtract":"kp_subtract", "NumpadMultiply":"kp_multiply",
    "NumpadDivide":"kp_divide", "NumpadDecimal":"kp_decimal", "NumpadEqual":"kp_equals",
    **{f"F{i}":f"f{i}" for i in range(1,25)},
}
WHEEL={"up":"wheel-up","down":"wheel-down","left":"wheel-left","right":"wheel-right"}

class InputController:
    def __init__(self,qmp_socket:str,display:str=":99"):
        self.qmp=QMPClient(qmp_socket);self.display=display

    def _key(self,code:str,down:bool)->None:
        qcode=KEYCODES.get(code)
        if qcode:
            self.qmp.execute("input-send-event",{"events":[{"type":"key","data":{
                "down":down,"key":{"type":"qcode","data":qcode}}}]})

    def handle(self,event:dict[str,Any])->None:
        kind=event.get("type")
        if kind=="key":
            self._key(event.get("code",""),event.get("action")=="down")
        elif kind=="pointer":
            x,y=round(event["x"]*32767),round(event["y"]*32767)
            self.qmp.execute("input-send-event",{"events":[
                {"type":"abs","data":{"axis":"x","value":x}},
                {"type":"abs","data":{"axis":"y","value":y}}]})
        elif kind=="button":
            self.qmp.execute("input-send-event",{"events":[{"type":"btn","data":{
                "down":event["action"]=="down","button":event["button"]}}]})
        elif kind=="wheel":
            moves=[]
            if event["dy"]:
                moves.append(("down" if event["dy"]>0 else "up",min(12,max(1,round(abs(event["dy"])/100)))))
            if event["dx"]:
                moves.append(("right" if event["dx"]>0 else "left",min(12,max(1,round(abs(event["dx"])/100)))))
            for direction,count in moves:
                button=WHEEL[direction]
                for _ in range(count):
                    self.qmp.execute("input-send-event",{"events":[
                        {"type":"btn","data":{"down":True,"button":button}},
                        {"type":"btn","data":{"down":False,"button":button}}]})
        elif kind=="text":
            text=event.get("text","")
            if not isinstance(text,str) or len(text)>4096 or not text:return
            env=os.environ.copy();env["DISPLAY"]=self.display
            try:
                ids=subprocess.run(["xdotool","search","--onlyvisible","--class","qemu"],
                    env=env,capture_output=True,text=True,timeout=2,check=False).stdout.split()
                if ids:
                    subprocess.run(["xdotool","windowactivate","--sync",ids[-1]],env=env,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2,check=False)
                subprocess.run(["xdotool","type","--clearmodifiers","--delay","0","--",text],
                    env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,check=False)
            except (OSError,subprocess.SubprocessError):
                return
