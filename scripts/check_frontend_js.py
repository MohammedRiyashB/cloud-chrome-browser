#!/usr/bin/env python3
"""Extract and syntax-check inline browser scripts using Node.js."""
import re,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
for page in (root/"cloudpc/web/tv/index.html",root/"cloudpc/web/phone/index.html"):
 scripts=re.findall(r"<script\\b[^>]*>([\\s\\S]*?)</script\\s*>",page.read_text(encoding="utf-8"),re.I)
 if not scripts:raise SystemExit(f"No inline script in {page}")
 for script in scripts:
  with tempfile.NamedTemporaryFile("w",suffix=".js",encoding="utf-8") as f:
   f.write(script);f.flush();subprocess.run(["node","--check",f.name],check=True)
 print(page.name,"passed")
