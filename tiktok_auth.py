import os, json, webbrowser, requests
from urllib.parse import urlencode, urlparse, parse_qs
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
S = chr(47)
CLIENT_KEY = os.getenv("TIKTOK_CLIENT_KEY", "").strip()
CLIENT_SECRET = os.getenv("TIKTOK_CLIENT_SECRET", "").strip()
REDIRECT_URI = "https:" + S + S + "btaq-ai.streamlit.app"

params = {"client_key": CLIENT_KEY, "scope": "user.info.basic,video.upload", "response_type": "code", "redirect_uri": REDIRECT_URI, "state": "btaq_init"}
auth_url = "https:" + S + S + "www.tiktok.com" + S + "v2" + S + "auth" + S + "authorize" + S + "?" + urlencode(params)
webbrowser.open(auth_url)
cb = input("Collez l'URL complete de redirection (https://streamlit.app...): ").strip()
code = parse_qs(urlparse(cb).query).get("code", [""])[0]
token_url = "https:" + S + S + "open.tiktokapis" + ".com" + S + "v2" + S + "oauth" + S + "token" + S
res = requests.post(token_url, headers={"Content-Type": "application/x-www-form-urlencoded"}, data={"client_key": CLIENT_KEY, "client_secret": CLIENT_SECRET, "code": code, "grant_type": "authorization_code", "redirect_uri": REDIRECT_URI}, timeout=20).json()
if "access_token" in res:
    res.update({"client_key": CLIENT_KEY, "client_secret": CLIENT_SECRET})
    Path("tiktok_token.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print("SUCCES : tiktok_token.json cree pour open_id =", res.get("open_id"))
else:
    print("ERREUR TikTok :", res)