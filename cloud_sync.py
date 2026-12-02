import os, base64, sqlite3, requests
from datetime import datetime

def push_db_to_github(reason: str = "Sync cloud"):
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        try:
            import streamlit as st
            token = str(st.secrets.get("GITHUB_TOKEN", "")).strip()
        except Exception:
            token = ""
    if not token:
        tok_file = os.path.join(os.path.dirname(__file__), ".github_token")
        if os.path.exists(tok_file):
            with open(tok_file, "r", encoding="utf-8") as f:
                token = f.read().strip()
    if not token:
        return False

    db_src = os.path.join(os.path.dirname(__file__), "data", "bvmt.db")
    db_tmp = os.path.join(os.path.dirname(__file__), "data", "bvmt_cloud_tmp.db")
    if not os.path.exists(db_src):
        return False

    try:
        src = sqlite3.connect(db_src)
        dst = sqlite3.connect(db_tmp)
        src.backup(dst)
        dst.close()
        src.close()
        with open(db_tmp, "rb") as f:
            b64_content = base64.b64encode(f.read()).decode("utf-8")
        if os.path.exists(db_tmp):
            os.remove(db_tmp)

        api_url = "https://github.com"
        headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
        r_get = requests.get(api_url, headers=headers, timeout=12)
        sha = r_get.json().get("sha") if r_get.status_code == 200 else None
        payload = {
            "message": f"{reason} ({datetime.now().strftime('%Y-%m-%d %H:%M')})",
            "content": b64_content,
            "branch": "main"
        }
        if sha:
            payload["sha"] = sha
        r_put = requests.put(api_url, json=payload, headers=headers, timeout=25)
        return r_put.status_code in (200, 201)
    except Exception:
        return False
