#!/usr/bin/env python3
import hashlib, hmac, os
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
USER=os.environ.get("BROWSER_USER","browser")
PASSWORD=os.environ.get("BROWSER_PASSWORD","")
COOKIE_NAME="cloud_chrome_session"
COOKIE_TTL=7*24*60*60
def session_token():
 return hmac.new(PASSWORD.encode(),("cloud-chrome-session:"+USER).encode(),hashlib.sha256).hexdigest()
class Handler(BaseHTTPRequestHandler):
 server_version="CloudChromeAuth/2.0"
 def log_message(self,fmt,*args): print("%s - %s"%(self.address_string(),fmt%args),flush=True)
 def valid_session(self):
  jar=SimpleCookie()
  try: jar.load(self.headers.get("Cookie",""))
  except Exception: return False
  morsel=jar.get(COOKIE_NAME)
  return bool(morsel and PASSWORD and hmac.compare_digest(morsel.value,session_token()))
 def do_GET(self):
  if self.path.startswith(("/auth","/session")):
   self.send_response(204 if self.valid_session() and self.path.startswith("/auth") else (200 if self.valid_session() else 401))
   self.send_header("Cache-Control","no-store"); self.end_headers(); return
  if self.path.startswith("/browser"):
   self.send_response(302); self.send_header("Location","/viewer" if self.valid_session() else "/"); self.end_headers(); return
  self.send_error(404)
 def do_POST(self):
  if not self.path.startswith("/login"): self.send_error(404); return
  try: n=int(self.headers.get("Content-Length","0"))
  except ValueError: n=0
  if n<1 or n>8192: self.send_error(400); return
  f=parse_qs(self.rfile.read(n).decode("utf-8","replace"),keep_blank_values=True)
  u=f.get("username",[""])[0]; p=f.get("password",[""])[0]
  ok=bool(PASSWORD) and hmac.compare_digest(u.encode(),USER.encode()) and hmac.compare_digest(p.encode(),PASSWORD.encode())
  self.send_response(303); self.send_header("Location","/viewer" if ok else "/?error=1"); self.send_header("Cache-Control","no-store")
  if ok: self.send_header("Set-Cookie",f"{COOKIE_NAME}={session_token()}; Path=/; Max-Age={COOKIE_TTL}; HttpOnly; Secure; SameSite=Lax")
  self.end_headers()
if __name__=="__main__":
 if not PASSWORD: raise SystemExit("BROWSER_PASSWORD is required")
 ThreadingHTTPServer(("127.0.0.1",9000),Handler).serve_forever()
