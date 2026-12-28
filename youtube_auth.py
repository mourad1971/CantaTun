import pathlib
from google_auth_oauthlib.flow import InstalledAppFlow

dot = chr(46)
SCOPES = [f"https://www{dot}googleapis{dot}com/auth/youtube{dot}upload"]
flow = InstalledAppFlow.from_client_secrets_file("youtube_client.json", SCOPES)
creds = flow.run_local_server(port=8080)

pathlib.Path("youtube_token.json").write_text(creds.to_json(), encoding="utf-8")
print("OK ! Chaine YouTube autorisee et sauvegarde dans youtube_token.json")
