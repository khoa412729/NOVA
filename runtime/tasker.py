import json, http.client, pathlib, re, sys
ROOT=pathlib.Path(__file__).resolve().parent
def call(action, token, port=1821):
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token): raise ValueError("invalid token")
    if action=="ping": method,path,body="GET","/ping",None
    elif action=="open-messenger": method,path,body="POST","/run",json.dumps({"task":"Poco.OpenMessenger","timeoutSec":10})
    else: raise ValueError("action not permitted")
    c=http.client.HTTPConnection("127.0.0.1",port,timeout=15)
    try:
        c.request(method,path,body,{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        res=c.getresponse()
        if res.status != 200: raise RuntimeError("HTTP "+str(res.status))
        data=json.loads(res.read(65537))
        if data.get("ok") is not True: raise RuntimeError("Tasker reported failure")
        return {"ok":True,"action":action}
    finally: c.close()
if __name__=="__main__":
    if len(sys.argv)!=2 or sys.argv[1] not in ("ping","open-messenger"): sys.exit("usage: tasker.py ping|open-messenger")
    try: print(json.dumps(call(sys.argv[1],(ROOT/"tasker.token").read_text().strip())))
    except Exception as e: sys.exit(type(e).__name__+": Tasker local request failed")
