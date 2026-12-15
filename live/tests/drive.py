import json, time, sys, urllib.request, http.cookiejar
cj=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
B="http://127.0.0.1:8090"
def get(p): return json.loads(op.open(B+p).read())
def post(p,b): return json.loads(op.open(urllib.request.Request(B+p,data=json.dumps(b).encode(),headers={"Content-Type":"application/json"})).read())
op.open(B+"/?invite=t1").read()
print(post("/api/ws",{"name":"Alex Kim"}))
def wait(cond,lim=240):
    t=time.time()
    while time.time()-t<lim:
        s=get("/api/sync?since=0")
        if cond(s): return s
        time.sleep(2)
    print("TIMEOUT");return s
def show(s,n=6):
    ms=[m for m in s["msgs"] if not m["sys"] or True][-n:]
    for m in ms: print(" ",m["uid"],"|",(m["text"] or "")[:400].replace("\n"," / "),"|",m.get("rich"))
    print("  spend",s["spend"],"busy",s["busy"])
mode=sys.argv[1]
asks={"ci":"@Claude get CI under 10 minutes with zero flaky tests","funnel":"@Claude find where people drop off in the quote funnel and lift purchase conversion 15%","cloud":"@Claude cut our AWS bill 20% this quarter without hurting quote-api's availability"}
post("/api/post",{"text":asks[mode]})
s=wait(lambda s:s["goals"] and s["goals"][0]["stage"]!="defining" or (s["goals"] and not s["busy"] and s["queue"]==0 and len(s["msgs"])>3))
show(s); g=s["goals"][0]; print(json.dumps(g["spec"],indent=1)[:1500])
if g["stage"]!="awaiting_freeze": sys.exit()
post("/api/action",{"op":"freeze","gid":g["id"]})
s=wait(lambda s:s["goals"][0]["stage"]=="awaiting_access" or (not s["busy"] and s["queue"]==0 and s["goals"][0]["stage"]=="planning" and time.sleep(3) is None and not get("/api/sync?since=0")["busy"]))
show(s,3); g=s["goals"][0]; print(g["plan_summary"]); [print(" P",p) for p in g["projects"]]; [print(" A",x) for x in g["grants"]]
for i,_ in enumerate(g["grants"]): post("/api/action",{"op":"access","gid":g["id"],"idx":i,"ok":True})
for wk in range(int(sys.argv[2]) if len(sys.argv)>2 else 2):
    post("/api/action",{"op":"week"})
    s=wait(lambda s,wk=wk:s["week"]>=wk+1 and not s["busy"] and s["queue"]==0,600)
    show(s,8)
    for a in s["approvals"].values():
        if a["state"]=="pending": print("  APPROVE?",a["desc"],"|",a["reason"],"|",a["why"]); post("/api/action",{"op":"approval","aid":a["id"],"ok":True})
