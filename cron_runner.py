import os, json, datetime, subprocess
from pathlib import Path

now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
day_s, wd, now_m = now.strftime("%Y-%m-%d"), now.weekday(), now.hour * 60 + now.minute
print(f"Heure Tunis: {now.strftime('%H:%M')} | Jour: {wd} | Event: {os.getenv('EVENT_NAME')}")
st_f = Path("exports/broadcast_state.json")
st_f.parent.mkdir(exist_ok=True)
sent = set(json.loads(st_f.read_text(encoding="utf-8"))) if st_f.exists() else set()

def due(tag, hhmm):
    h, m = map(int, hhmm.split(":"))
    k = f"{day_s}_{tag}_{hhmm}"
    if (k not in sent or (os.getenv("FORCE_FEAT") == "true" and tag == "FEAT")) and ((os.getenv("EVENT_NAME") == "workflow_dispatch" and tag == "FEAT") or (0 <= (now_m - (h * 60 + m)) <= 120)):
        sent.add(k)
        return True
    return False

if due("FEAT", "19:30"):
    subprocess.run(["python", "feature_spotlight.py"], check=False)

MENA = {"KWX", "DFM", "ADX", "QSE", "TADAWUL", "ASE", "EGX"}
OPEN_MAP = {"06:55": ["KWX", "DFM", "ADX"], "07:25": ["QSE"], "07:55": ["TADAWUL", "ASE", "JSE"], "08:55": ["EGX", "BVMT"], "09:25": ["BRVM", "CSE"]}
CLOSE_MAP = {"10:55": ["KWX"], "11:45": ["QSE"], "11:55": ["ASE"], "12:15": ["DFM", "ADX"], "13:15": ["TADAWUL"], "13:45": ["EGX"], "14:25": ["BVMT"], "15:45": ["CSE"], "16:15": ["BRVM", "JSE"]}

for t, mks in OPEN_MAP.items():
    for mk in mks:
        if ((wd in (6, 0, 1, 2, 3)) if mk in MENA else (wd in (0, 1, 2, 3, 4))) and due(f"OPEN_{mk}", t):
            subprocess.run(["python", "social_broadcaster.py", "--market", mk, "--theme", "open", "--live"], check=False)

for t, mks in CLOSE_MAP.items():
    for mk in mks:
        if ((wd in (6, 0, 1, 2, 3)) if mk in MENA else (wd in (0, 1, 2, 3, 4))) and due(f"CLOSE_{mk}", t):
            subprocess.run(["python", "social_broadcaster.py", "--market", mk, "--live"], check=False)

st_f.write_text(json.dumps(sorted(sent)[-150:], indent=2), encoding="utf-8")