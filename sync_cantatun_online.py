import base64, os, shutil, sqlite3, requests
from datetime import datetime

BASE_DIR = r"C:\Users\DELL\Desktop\CantaTun"
TOKEN_FILE = os.environ.get("BTAQ_GH_TOKEN", "")
if not TOKEN_FILE and os.path.exists(".streamlit/secrets.toml"):
    import tomllib
    with open(".streamlit/secrets.toml", "rb") as _sf:
        TOKEN_FILE = tomllib.load(_sf).get("GH_TOKEN", "")
TOKEN = TOKEN_FILE.strip()

REPO = "mourad1971/CantaTun"
HEADERS = {
    "Authorization": "token " + TOKEN,
    "Accept": "application/vnd.github.v3+json",
}

def push_file(local_path: str, repo_path: str):
    if not os.path.exists(local_path):
        print("Ignore (absent) :", repo_path)
        return
    with open(local_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    url = "https://" + "api." + "github.com" + "/repos/" + REPO + "/contents/" + repo_path
    r_get = requests.get(url, headers=HEADERS, timeout=20)
    sha = r_get.json().get("sha") if r_get.status_code == 200 else None
    payload = {
        "message": f"Sync {repo_path} ({datetime.now().strftime('%Y-%m-%d %H:%M')})",
        "content": b64,
        "branch": "main",
    }
    if sha:
        payload["sha"] = sha
    r_put = requests.put(url, json=payload, headers=HEADERS, timeout=60)
    if r_put.status_code in (200, 201):
        print("OK ->", repo_path)
    else:
        print("ERREUR ->", repo_path, r_put.status_code, r_put.text[:200])

if __name__ == "__main__":
    print("=== 1. Consolidation de data/bvmt.db ===")
    db_src = os.path.join(BASE_DIR, "data", "bvmt.db")
    db_tmp = os.path.join(BASE_DIR, "data", "bvmt_upload_tmp.db")
    if os.path.exists(db_tmp):
        os.remove(db_tmp)
    c = sqlite3.connect(db_src)
    c.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    c_dst = sqlite3.connect(db_tmp)
    c.backup(c_dst)
    c_dst.close()
    c.close()
    _chk = sqlite3.connect(db_tmp)
    assert _chk.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "DB corrompue"
    _chk.close()

    files_to_sync = [
        (os.path.join(BASE_DIR, "app.py"), "app.py"),
        (os.path.join(BASE_DIR, "real_portfolio.py"), "real_portfolio.py"),
    (os.path.join(BASE_DIR, "ai_financial_agent.py"), "ai_financial_agent.py"),
    (os.path.join(BASE_DIR, "ai_engine.py"), "ai_engine.py"),
    (os.path.join(BASE_DIR, "order_engine.py"), "order_engine.py"),
    (os.path.join(BASE_DIR, "user_account.py"), "user_account.py"),
    (os.path.join(BASE_DIR, "messaging.py"), "messaging.py"),
    (os.path.join(BASE_DIR, "daily_sync.py"), "daily_sync.py"),
        (os.path.join(BASE_DIR, "market_sync.py"), "market_sync.py"),
        (os.path.join(BASE_DIR, "bvm_analytics_pro.py"), "bvm_analytics_pro.py"),
        (os.path.join(BASE_DIR, "visitor_analytics.py"), "visitor_analytics.py"),
        (os.path.join(BASE_DIR, "alerts_and_exports.py"), "alerts_and_exports.py"),
        (os.path.join(BASE_DIR, "account_subscription_admin.py"), "account_subscription_admin.py"),
        (os.path.join(BASE_DIR, "landing_page.py"), "landing_page.py"),
        (os.path.join(BASE_DIR, "bvmt_market_card.py"), "bvmt_market_card.py"),
        (os.path.join(BASE_DIR, "alert_dispatcher.py"), "alert_dispatcher.py"),
    (os.path.join(BASE_DIR, "admin_accounting_ui.py"), "admin_accounting_ui.py"),
        (os.path.join(BASE_DIR, "admin_backoffice.py"), "admin_backoffice.py"),
        (os.path.join(BASE_DIR, "cfa_library.py",
    "institutional_org.py"), "cfa_library.py",
    "institutional_org.py"),
        (os.path.join(BASE_DIR, "messaging.py"), "messaging.py"),
        (os.path.join(BASE_DIR, "landing_page_version_stable.py"), "landing_page_version_stable.py"),
        (os.path.join(BASE_DIR, ".streamlit", "config.toml"), ".streamlit/config.toml"),
        *(([(db_tmp, "data/bvmt.db")] if "--code-only" not in __import__("sys").argv else [])),
    ]

    print("=== 2. Envoi des fichiers vers GitHub (mourad1971/CantaTun) ===")
    for _it in files_to_sync:
        lp, rp = (_it[0], _it[1]) if isinstance(_it, (tuple, list)) else (_it, _it)
        push_file(lp, rp)

    if os.path.exists(db_tmp):
        os.remove(db_tmp)


push_file("bvmt_guardrails.py", "bvmt_guardrails.py")
for _f in ["bvmt_ost_adjuster.py", "device_guard.py", "virtual_portfolio.py", "real_portfolio.py", "opcvm_ui.py", "opcvm_sync.py", "bvmt_eod_updater.py", "risque_bvmt.py", "optimisation.py", "qaoa_selection.py", "selection_exacte.py", "sector_analytics.py", "ucits_markowitz_optimizer.py"]:
    push_file(os.path.join(BASE_DIR, _f), _f)
push_file(os.path.join(BASE_DIR, "static", "robots.txt"), "static/robots.txt")
push_file(os.path.join(BASE_DIR, "static", "sitemap.xml"), "static/sitemap.xml")
push_file("bvmt_labels.py", "bvmt_labels.py")
push_file("ucits_markowitz_optimizer.py", "ucits_markowitz_optimizer.py")
push_file("db.py",
        "analytics.py", "analytics.py")
push_file("import_data.py", "import_data.py")
push_file("bvmt_risk.py", "bvmt_risk.py")

push_file("risque_bvmt.py", "risque_bvmt.py")
push_file("opcvm_sync.py", "opcvm_sync.py")
push_file("opcvm_ui.py", "opcvm_ui.py")
push_file("opcvm_export.py", "opcvm_export.py")
push_file("legal_footer.py", "legal_footer.py")
push_file("vitrine_assistant.py", "vitrine_assistant.py")
push_file("portfolio_alerts_helper.py", "portfolio_alerts_helper.py")
push_file("bvmt_eod_updater.py", "bvmt_eod_updater.py")
push_file("virtual_portfolio.py", "virtual_portfolio.py")
push_file("cea_simulator.py", "cea_simulator.py")
push_file("compliance_footer.py", "compliance_footer.py")
push_file("captcha_security.py", "captcha_security.py")
push_file("auth_manager.py", "auth_manager.py")
push_file("user_account.py", "user_account.py")
push_file("account_recovery.py", "account_recovery.py")
push_file("agent_repertoires.py", "agent_repertoires.py")
if os.path.exists("static/manifest.json"): push_file("static/manifest.json", "static/manifest.json")
push_file("static/robots.txt", "static/robots.txt")
push_file("static/sitemap.xml", "static/sitemap.xml")
if os.path.exists("static/sw.js"): push_file("static/sw.js", "static/sw.js")
if os.path.exists("static/icon-192.png"): push_file("static/icon-192.png", "static/icon-192.png")
if os.path.exists("static/icon-512.png"): push_file("static/icon-512.png", "static/icon-512.png")
if os.path.exists("static/apple-touch-icon.png"): push_file("static/apple-touch-icon.png", "static/apple-touch-icon.png")
print("=== Termine ! https://streamlit.app se met a jour dans ~45s ===")
