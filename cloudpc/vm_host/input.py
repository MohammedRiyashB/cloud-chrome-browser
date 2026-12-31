"""QMP mouse/keyboard injection and clipboard text into the isolated VM display."""
from __future__ import annotations
import os,subprocess
from typing import Any
from .qmp import QMPClient
KEYCODES={"KeyA":"a","KeyB":"b","KeyC":"c","KeyD":"d","KeyE":"e","KeyF":"f","KeyG":"g","KeyH":"h","KeyI":"i",
"KeyJ":"j","KeyK":"k","KeyL":"l","KeyM":"m","KeyN":"n","KeyO":"o","KeyP":"p","KeyQ":"q","KeyR":"r","KeyS":"s",
"KeyT":"t","KeyU":"u","KeyV":"v","KeyW":"w","KeyX":"x","KeyY":"y","KeyZ":"z",
"Digit0":"0","Digit1":"1","Digit2":"2","Digit3":"3","Digit4":"4","Digit5":"5","Digit6":"6","Digit7":"7","Digit8":"8","Digit9":"9",
"Enter":"ret","NumpadEnter":"kp_enter","Escape":"esc","Backspace":"backspace","Tab":"tab","Space":"spc",
"ArrowUp":"up","ArrowDown":"down","ArrowLeft":"left","ArrowRight":"right","Home":"home","End":"end","PageUp":"pgup","PageDown":"pgdn",
"Delete":"delete","Insert":"insert","ShiftLeft":"shift","ShiftRight":"shift","ControlLeft":"ctrl","ControlRight":"ctrl",
"AltLeft":"alt","AltRight":"alt","MetaLeft":"meta_l","MetaRight":"meta_r","CapsLock":"caps_lock",
**{f"F{i}":f"f{i}" for i in range(1,13)}}
WHEEL={"up":"wheel-up","down":"wheel-down","left":"wheel-left","right":"wheel-right"}
class InputController:
    def __init__(self,qmp_socket:str,display=":99"):self.qmp=QMPClient(qmp_socket);self.display=display
    def handle(self,event:dict[str,Any]):
        kind=event.get("type")
        if kind=="key":
            q=KEYCODES.get(event.get("code",""))
            if q:self.qmp.execute("input-send-event",{"events":[{"type":"key","data":{"down":event["action"]=="down","key":{"type":"qcode","data":q}}}]})
        elif kind=="pointer":
            x,y=round(event["x"]*32767),round(event["y"]*32767)
            self.qmp.execute("input-send-event",{"events":[{"type":"abs","data":{"axis":"x","value":x}},{"type":"abs","data":{"axis":"y","value":y}}]})
        elif kind=="button":
            self.qmp.execute("input-send-event",{"events":[{"type":"btn","data":{"down":event["action"]=="down","button":event["button"]}}]})
        elif kind=="wheel":
            moves=[]
            if event["dy"]:moves.append(("down" if event["dy"]>0 else "up",min(12,max(1,round(abs(event["dy"])/100)))))
            if event["dx"]:moves.append(("right" if event["dx"]>0 else "left",min(12,max(1,round(abs(event["dx"])/100)))))
            for direction,count in moves:
                for _ in range(count):
                    b=WHEEL[direction]
                    self.qmp.execute("input-send-event",{"events":[{"type":"btn","data":{"down":True,"button":b}},{"type":"btn","data":{"down":False,"button":b}}]})
        elif kind=="text":
            text=event.get("text","")
            if not isinstance(text,str) or len(text)>4096:return
            env=os.environ.copy();env["DISPLAY"]=self.display
            try:
                ids=subprocess.run(["xdotool","search","--onlyvisible","--class","qemu"],env=env,capture_output=True,text=True,timeout=2).stdout.split()
                if ids:subprocess.run(["xdotool","windowactivate","--sync",ids[-1]],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=2)
                subprocess.run(["xdotool","type","--clearmodifiers","--delay","0","--",text],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            except (OSError,subprocess.SubprocessError):pass
