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
    public_data={key:value for key,value in data.items() if key != "phone_pin"}
    print(json.dumps(public_data,indent=2))
    print("\nPHONE SETUP")
    print("Open: "+args.control_plane.rstrip("/")+data["clients"]["phone"])
    print("Enter this six-digit PIN on the phone: "+data["phone_pin"])
    print("PIN: "+data["phone_pin"])
    print("The phone PIN is displayed once. Keep it private.")


if __name__=="__main__":
    main()
