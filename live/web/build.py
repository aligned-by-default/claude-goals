"""Build web/app.html: the Not Slack scripted demo (src/notslack.html) + live mode (src/live.js, src/live.css)."""
import os
D = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(D, "src/notslack.html")).read()
live = open(os.path.join(D, "src/live.js")).read()
css = open(os.path.join(D, "src/live.css")).read()
def R(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80])
    s = s.replace(a, b)
R('const KEY="hashline:v1";', 'const KEY="goalslive:v1";')
R('/* ================= boot ================= */', live + '\n/* ================= boot ================= */')
R('{const h=location.hash.slice(1);if(!routeHash(h)){if(S.me){enter();}else showArrive();}}', 'liveBoot().then(()=>{$("#helpBtn").onclick=()=>toast("Start a goal in #goals: mention @Claude with an outcome.");});')
R('<button class="gp-open" data-gact="openproj" data-name="${esc(p.name)}">', '<button class="gp-open" data-gact="openproj" data-pid="${esc(p.id)}" data-name="${esc(p.name)}">')
R(':(p.status==="planned"?"Not started yet":"");', ':(p.lvUpd||(p.status==="planned"?"Not started yet":""));')
R('</style>', css + '\n</style>')
R('const ppl=[...new Set(m.replies.map(r=>r.uid))].slice(0,4);', 'const ppl=[...new Set(m.replies.filter(r=>!r.sys&&r.uid!=="hashline").map(r=>r.uid))].slice(0,4);')
s = s.replace("<title>Not Slack</title>", "<title>Not Slack · Claude Goals</title>")
head = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><style>:root{color-scheme:light dark}body{margin:0;font:14px system-ui}img{max-width:100%}[hidden]{display:none!important}</style></head><body>'
open(os.path.join(D, "app.html"), "w").write(head + s + "</body></html>")
print("built", len(s))
