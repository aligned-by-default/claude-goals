"""Write the GitHub Pages copy of the front end (landing + app) into ../../claude-goals/live/, pointed at the VM API."""
import os
D = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(D, "..", "..", "claude-goals", "live")
API = os.environ.get("GL_API", "https://136-107-220-6.sslip.io")
inj = f'<script>window.GL_API="{API}"</script>'
for name in ("index.html", "app.html"):
    s = open(os.path.join(D, name)).read()
    if name == "index.html": s = s.replace("<head>", "<head>\n" + inj, 1)
    else: s = s.replace("<body>", "<body>" + inj, 1)
    assert inj in s
    open(os.path.join(OUT, name), "w").write(s)
print("published to", os.path.abspath(OUT))
