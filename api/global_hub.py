import json
from fastapi import APIRouter
from api.db_factory import BASE_DIR, get_auth_db

router = APIRouter(prefix="/market", tags=["Global Hub"])
HUB_FILE = BASE_DIR / "global" / "hub_summary.json"

@router.get("/global-hub")
def get_global_hub():
    markets = json.loads(HUB_FILE.read_text(encoding="utf-8")) if HUB_FILE.exists() else {}
    conn = get_auth_db()
    try:
        fx = {r["currency_code"]: dict(r) for r in conn.execute("SELECT * FROM fx_rates").fetchall()}
    finally:
        conn.close()
    return {"status": "ok", "markets": markets, "fx_rates": fx}
