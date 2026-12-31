"""Create a Cloud PC session without echoing the Render API key."""
from __future__ import annotations
import argparse,getpass,json,urllib.request


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--control-plane",required=True)
    parser.add_argument("--ttl",type=int,default=43200)
    args=parser.parse_args()
    key=getpass.getpass("Render CLOUDPC_API_KEY: ")
    request=urllib.request.Request(
        args.control_plane.rstrip("/")+"/api/sessions",
        data=json.dumps({"ttl_seconds":args.ttl}).encode(),
        headers={"Content-Type":"application/json","X-API-Key":key},
        method="POST",
    )
    with urllib.request.urlopen(request,timeout=25) as response:
        data=json.loads(response.read())
    base=args.control_plane.rstrip("/")
    print("CLOUD CHROME SESSION READY")
    print("SESSION ID: "+data["session_id"])
    print("TV ACCESS PASSWORD: "+data["tokens"]["tv"])
    print("HOST TOKEN: "+data["tokens"]["host"])
    print("TV LOGIN: "+base+"/tv")
    print("PHONE CONTROLLER: "+base+data["clients"]["phone"])
    print("The TV generates a fresh six-digit phone PIN automatically after login.")


if __name__=="__main__":
    main()
