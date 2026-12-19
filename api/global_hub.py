import json
from fastapi import APIRouter
from api.db_factory import BASE_DIR, get_auth_db

router = APIRouter(prefix="/market", tags=["Global Hub"])
HUB_FILE = BASE_DIR / "global" / "hub_summary.json"
FX_FILE = BASE_DIR / "global" / "fx_rates.json"


def _read_json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        return {}


@router.get("/global-hub")
def get_global_hub():
    markets = _read_json(HUB_FILE)
    try:
        conn = get_auth_db()
        try:
            fx = {r["currency_code"]: dict(r) for r in conn.execute("SELECT * FROM fx_rates").fetchall()}
        finally:
            conn.close()
    except Exception:
        fx = _read_json(FX_FILE)
    return {"status": "ok", "markets": markets, "fx_rates": fx}
