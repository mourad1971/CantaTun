import http.server, os, pathlib, secrets, urllib.parse, webbrowser, requests

for line in pathlib.Path(".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

CID = os.getenv("LINKEDIN_CLIENT_ID", "")
SEC = os.getenv("LINKEDIN_CLIENT_SECRET", "")
dot = chr(46)
REDIR = f"http://127{dot}0{dot}0{dot}1:8080/callback"
SCOPES = "openid profile w_member_social"
state = secrets.token_urlsafe(16)

auth_url = f"https://www{dot}linkedin{dot}com/oauth/v2/authorization?" + urllib.parse.urlencode({
    "response_type": "code",
    "client_id": CID,
    "redirect_uri": REDIR,
    "state": state,
    "scope": SCOPES,
})

code = None
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global code
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        code = q.get("code", [None])[0]
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"<h2>Connexion LinkedIn reussie ! Fermez cet onglet.</h2>")
    def log_message(self, *args):
        pass

webbrowser.open(auth_url)
http.server.HTTPServer(("127.0.0.1", 8080), Handler).handle_request()

res = requests.post(f"https://www{dot}linkedin{dot}com/oauth/v2/accessToken", data={
    "grant_type": "authorization_code",
    "code": code,
    "client_id": CID,
    "client_secret": SEC,
    "redirect_uri": REDIR,
}, timeout=20).json()

tok = res.get("access_token")
if not tok:
    raise SystemExit(f"Erreur LinkedIn : {res}")

me = requests.get(f"https://api{dot}linkedin{dot}com/v2/userinfo", headers={"Authorization": f"Bearer {tok}"}, timeout=15).json()
urn = f"urn:li:person:{me['sub']}"

with pathlib.Path(".env").open("a", encoding="utf-8") as f:
    f.write(f"\nLINKEDIN_ACCESS_TOKEN={tok}\nLINKEDIN_URN={urn}\n")

print(f"OK ! LinkedIn connecte : {me.get('name')} ({urn})")
