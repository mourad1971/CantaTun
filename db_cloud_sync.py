import base64
import glob
import json
import os
import sqlite3
import tempfile
import threading
import urllib.error
import urllib.request

REPO = "mourad1971/btaq-db-backup"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
_lock = threading.Lock()
_timer = None


def _token():
    return os.environ.get("GITHUB_BACKUP_TOKEN", "").strip()


def _gh_request(path, method="GET", payload=None):
    tok = _token()
    if not tok:
        return None
    url = "https://api." + "github.com" + f"/repos/{REPO}/contents/{path}"
    headers = {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "btaq-db-sync",
    }
    data = json.dumps(payload).encode("utf-8") if payload else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        print(f"[DB_SYNC] HTTP {e.code} sur {path}: {e.reason}")
        return None
    except Exception as ex:
        print(f"[DB_SYNC] Erreur réseau sur {path}: {ex}")
        return None


def _list_local_dbs():
    files = []
    main_db = os.path.join(DATA_DIR, "bvmt.db")
    if os.path.exists(main_db):
        files.append(("bvmt.db", main_db))
    for p in glob.glob(os.path.join(DATA_DIR, "global", "*.db")):
        files.append((f"global/{os.path.basename(p)}", p))
    return files


def _safe_copy_db(src_path, dst_path):
    src = sqlite3.connect(src_path, timeout=30.0)
    dst = sqlite3.connect(dst_path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def backup_now():
    if not _token():
        return
    with _lock:
        for remote_name, local_path in _list_local_dbs():
            if not os.path.exists(local_path):
                continue
            tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
            os.close(tmp_fd)
            try:
                _safe_copy_db(local_path, tmp_path)
                with open(tmp_path, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("ascii")
                existing = _gh_request(remote_name, method="GET")
                payload = {
                    "message": f"auto-backup {remote_name}",
                    "content": b64,
                }
                if existing and "sha" in existing:
                    payload["sha"] = existing["sha"]
                res = _gh_request(remote_name, method="PUT", payload=payload)
                if res:
                    print(f"[DB_SYNC] Sauvegarde réussie : {remote_name}")
            except Exception as ex:
                print(f"[DB_SYNC] Échec sauvegarde {remote_name}: {ex}")
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)


def trigger_backup(delay=4.0):
    global _timer
    if not _token():
        return
    if _timer is not None:
        _timer.cancel()
    _timer = threading.Timer(delay, backup_now)
    _timer.daemon = True
    _timer.start()


def restore_all():
    if not _token():
        print("[DB_SYNC] Aucun GITHUB_BACKUP_TOKEN détecté.")
        return
    os.makedirs(os.path.join(DATA_DIR, "global"), exist_ok=True)
    restored_any = False
    for remote_name in ["bvmt.db", "global/tadawul.db", "global/qse.db"]:
        info = _gh_request(remote_name, method="GET")
        if info and "download_url" in info and info["download_url"]:
            try:
                req = urllib.request.Request(
                    info["download_url"],
                    headers={"Authorization": f"Bearer {_token()}", "User-Agent": "btaq-db-sync"},
                )
                with urllib.request.urlopen(req, timeout=25) as resp:
                    raw = resp.read()
                if len(raw) > 1024:
                    target = os.path.join(DATA_DIR, *remote_name.split("/"))
                    with open(target, "wb") as f:
                        f.write(raw)
                    restored_any = True
                    print(f"[DB_SYNC] Base restaurée depuis GitHub : {remote_name} ({len(raw)} octets)")
            except Exception as ex:
                print(f"[DB_SYNC] Erreur restauration {remote_name}: {ex}")
    if not restored_any:
        print("[DB_SYNC] Première exécution : création de la sauvegarde initiale...")
        backup_now()
