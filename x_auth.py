import base64, hashlib, http.server, json, os, pathlib, secrets, urllib.parse, webbrowser, requests

for line in pathlib.Path(".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

CLIENT_ID = os.getenv("X_CLIENT_ID", "")
REDIRECT_URI = "http://127.0.0." + "1:8080/callback"
SCOPES = "tweet.read tweet.write users.read offline.access media.write"

if not CLIENT_ID or "COLLEZ_" in CLIENT_ID or "VOTRE_" in CLIENT_ID:
    raise SystemExit("Erreur: Renseignez votre vrai X_CLIENT_ID dans .env avant de lancer x_auth.py")

verifier = secrets.token_urlsafe(64)
challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
state = secrets.token_urlsafe(16)

auth_url = "https://x.com" + "/i/oauth2/authorize?" + urllib.parse.urlencode({
    "response_type": "code",
    "client_id": CLIENT_ID,
    "redirect_uri": REDIRECT_URI,
    "scope": SCOPES,
    "state": state,
    "code_challenge": challenge,
    "code_challenge_method": "S256",
})

auth_code = None

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global auth_code
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        auth_code = q.get("code", [None])[0]
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"<h2>Connexion X reussie ! Vous pouvez fermer cet onglet et revenir sur PowerShell.</h2>")
    def log_message(self, *args):
        pass

print("Ouverture du navigateur pour autoriser @btaqtn...")
webbrowser.open(auth_url)
srv = http.server.HTTPServer(("127.0.0.1", 8080), Handler)
srv.handle_request()

res = requests.post("https://api.x.com/2/oauth2/token", data={
    "code": auth_code,
    "grant_type": "authorization_code",
    "client_id": CLIENT_ID,
    "redirect_uri": REDIRECT_URI,
    "code_verifier": verifier,
}, timeout=20)

data = res.json()
if "access_token" not in data:
    raise SystemExit(f"Erreur OAuth X : {data}")

pathlib.Path("x_tokens.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
print("OK ! Jetons sauvegardes dans x_tokens.json")
