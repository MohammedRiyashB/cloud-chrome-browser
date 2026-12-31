"""Short-lived in-memory registry with independent role credentials."""
from __future__ import annotations
import hashlib,secrets,time
from dataclasses import dataclass,field
from typing import Any
def token_hash(token:str)->str:return hashlib.sha256(token.encode()).hexdigest()
@dataclass
class SessionState:
    session_id:str
    expires_at:int
    token_hashes:dict[str,str]
    host:Any=None
    clients:dict[str,Any]=field(default_factory=dict)
    client_roles:dict[str,str]=field(default_factory=dict)
    metrics:dict[str,Any]=field(default_factory=dict)
    last_seen:int=field(default_factory=lambda:int(time.time()))
class SessionRegistry:
    MAX_SESSIONS=100
    def __init__(self):self.sessions:dict[str,SessionState]={}
    def create(self,ttl_seconds:int=43200):
        now=int(time.time())
        for sid,s in list(self.sessions.items()):
            if s.expires_at<=now:self.remove(sid)
        if len(self.sessions)>=self.MAX_SESSIONS:raise RuntimeError("active session limit reached")
        sid=secrets.token_urlsafe(18)
        tokens={r:secrets.token_urlsafe(32) for r in ("host","tv","phone")}
        state=SessionState(sid,now+max(300,min(ttl_seconds,86400)),{r:token_hash(v) for r,v in tokens.items()})
        self.sessions[sid]=state
        return state,tokens
    def get(self,sid):
        state=self.sessions.get(sid)
        if state and state.expires_at<=int(time.time()):self.remove(sid);return None
        return state
    def authenticate(self,state,role,token):
        stored=state.token_hashes.get(role)
        return bool(stored and secrets.compare_digest(stored,token_hash(token)))
    def remove(self,sid):self.sessions.pop(sid,None)
    def update_metrics(self,state,metrics):state.metrics=metrics;state.last_seen=int(time.time())
