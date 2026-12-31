"""Persistent serialized QMP client for input and VM power management."""
from __future__ import annotations
import json,socket,threading
from pathlib import Path
from typing import Any
class QMPError(RuntimeError):pass
class QMPClient:
    def __init__(self,path:str|Path,timeout:float=2):
        self.path=str(path);self.timeout=timeout;self.sock=None;self.stream=None;self.lock=threading.RLock()
    def close(self):
        try:
            if self.stream:self.stream.close()
        except OSError:pass
        try:
            if self.sock:self.sock.close()
        except OSError:pass
        self.stream=self.sock=None
    def _read(self):
        line=self.stream.readline() if self.stream else b""
        if not line:raise QMPError("QMP socket closed")
        try:return json.loads(line)
        except json.JSONDecodeError as exc:raise QMPError("invalid QMP response") from exc
    def _reply(self):
        while True:
            result=self._read()
            if "event" in result:continue
            if "error" in result:raise QMPError(str(result["error"]))
            if "return" in result:return result["return"]
    def _connect(self):
        self.close();sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);sock.settimeout(self.timeout)
        sock.connect(self.path);self.sock=sock;self.stream=sock.makefile("rwb",buffering=0)
        if "QMP" not in self._read():raise QMPError("QMP greeting missing")
        self.stream.write(b'{"execute":"qmp_capabilities"}\r\n');self._reply()
    def execute(self,command:str,args:dict[str,Any]|None=None):
        msg={"execute":command}
        if args:msg["arguments"]=args
        with self.lock:
            for attempt in range(2):
                try:
                    if self.stream is None:self._connect()
                    self.stream.write((json.dumps(msg,separators=(",",":"))+"\r\n").encode())
                    return self._reply()
                except (OSError,QMPError):
                    self.close()
                    if attempt:raise
        raise QMPError("QMP command failed")
