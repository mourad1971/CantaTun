import time, subprocess
from datetime import datetime

# Heures de publication = Cloture officielle + 15 min (Heure Tunis UTC+1)
# days: 0=Lun, 1=Mar, 2=Mer, 3=Jeu, 4=Ven, 5=Sam, 6=Dim
SCHEDULES = {
    "KWX":     {"time": "10:45", "days": [6, 0, 1, 2, 3]},
    "QSE":     {"time": "11:30", "days": [6, 0, 1, 2, 3]},
    "ASE":     {"time": "11:45", "days": [6, 0, 1, 2, 3]},
    "ADX":     {"time": "12:15", "days": [0, 1, 2, 3, 4]},
    "DFM":     {"time": "12:15", "days": [0, 1, 2, 3, 4]},
    "TADAWUL": {"time": "13:25", "days": [6, 0, 1, 2, 3]},
    "EGX":     {"time": "13:45", "days": [6, 0, 1, 2, 3]},
    "BVMT":    {"time": "14:25", "days": [0, 1, 2, 3, 4]},
    "CSE":     {"time": "15:45", "days": [0, 1, 2, 3, 4]},
    "JSE":     {"time": "16:15", "days": [0, 1, 2, 3, 4]},
    "BRVM":    {"time": "16:15", "days": [0, 1, 2, 3, 4]},
}

sent_today = set()
print("BTAQ.AI Scheduler actif (Cloture +15 min & Golden/Death Cross max 2/salle/jour)...")

while True:
    now = datetime.now()
    day_key, hhmm, wd = now.strftime("%Y-%m-%d"), now.strftime("%H:%M"), now.weekday()

    for code, cfg in SCHEDULES.items():
        if wd in cfg["days"] and hhmm == cfg["time"]:
            tag = f"{day_key}_{code}_CLOSE"
            if tag not in sent_today:
                sent_today.add(tag)
                print(f"[{hhmm}] Publication Cloture (+15m) : {code}")
                subprocess.Popen(["python", "social_broadcaster.py", "--market", code, "--live"])

    OPEN_SCHEDULE = [
        ("06:55", {6, 0, 1, 2, 3}, ["KWX"]),
        ("06:55", {0, 1, 2, 3, 4}, ["DFM", "ADX"]),
        ("07:25", {6, 0, 1, 2, 3}, ["QSE"]),
        ("07:55", {6, 0, 1, 2, 3}, ["TADAWUL", "ASE"]),
        ("07:55", {0, 1, 2, 3, 4}, ["JSE"]),
        ("08:55", {6, 0, 1, 2, 3}, ["EGX"]),
        ("08:55", {0, 1, 2, 3, 4}, ["BVMT"]),
        ("09:25", {0, 1, 2, 3, 4}, ["BRVM", "CSE"]),
    ]
    for o_time, o_days, o_mkts in OPEN_SCHEDULE:
        if hhmm == o_time and now.weekday() in o_days:
            for mk in o_mkts:
                if f"{day_key}_OPEN_{mk}" not in sent_today:
                    sent_today.add(f"{day_key}_OPEN_{mk}")
                    print(f"[{hhmm}] Alerte d'Ouverture {mk} (theme open)")
                    subprocess.Popen(["python", "social_broadcaster.py", "--market", mk, "--theme", "open", "--live"])

    if hhmm == "19:30" and f"{day_key}_SPOTLIGHT" not in sent_today:
        sent_today.add(f"{day_key}_SPOTLIGHT")
        print(f"[{hhmm}] Publication Focus Fonctionnalite BTAQ.AI")
        subprocess.Popen(["python", "feature_spotlight.py"])

    if now.minute in (0, 15, 30, 45) and now.second < 10:
        for code, cfg in SCHEDULES.items():
            if wd in cfg["days"]:
                subprocess.run(["python", "social_broadcaster.py", "--market", code, "--cross", "--live"])
        time.sleep(12)

    time.sleep(5)
