#!/usr/bin/env python3
"""Extract and syntax-check inline browser scripts using Python's HTML parser."""
from html.parser import HTMLParser
import subprocess,tempfile
from pathlib import Path
class Scripts(HTMLParser):
 def __init__(self):super().__init__();self.inside=False;self.current=[];self.items=[]
 def handle_starttag(self,tag,attrs):
  if tag.lower()=="script":self.inside=True;self.current=[]
 def handle_data(self,data):
  if self.inside:self.current.append(data)
 def handle_endtag(self,tag):
  if tag.lower()=="script" and self.inside:self.items.append("".join(self.current));self.inside=False
root=Path(__file__).resolve().parents[1]
for page in (root/"cloudpc/web/tv/index.html",root/"cloudpc/web/phone/index.html"):
 parser=Scripts();parser.feed(page.read_text(encoding="utf-8"))
 if not parser.items:raise SystemExit(f"No inline script in {page}")
 for script in parser.items:
  with tempfile.NamedTemporaryFile("w",suffix=".js",encoding="utf-8") as f:
   f.write(script);f.flush();subprocess.run(["node","--check",f.name],check=True)
 print(page.name,"passed")
