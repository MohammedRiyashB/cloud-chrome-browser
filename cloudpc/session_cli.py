"""Create a Cloud PC session without echoing the Render API key."""
from __future__ import annotations
import argparse,getpass,json,urllib.request
def main():
 p=argparse.ArgumentParser();p.add_argument("--control-plane",required=True);p.add_argument("--ttl",type=int,default=43200);a=p.parse_args()
 key=getpass.getpass("Render CLOUDPC_API_KEY: ")
 req=urllib.request.Request(a.control_plane.rstrip("/")+"/api/sessions",data=json.dumps({"ttl_seconds":a.ttl}).encode(),
  headers={"Content-Type":"application/json","X-API-Key":key},method="POST")
 with urllib.request.urlopen(req,timeout=25) as r:data=json.loads(r.read())
 print(json.dumps(data,indent=2))
if __name__=="__main__":main()
