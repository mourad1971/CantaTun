from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.db_factory import ALLOWED_MARKETS, get_auth_db

router = APIRouter(prefix="/auth", tags=["Preferences"])

class MarketPrefIn(BaseModel):
    user_id: int
    default_exchange: str

@router.patch("/preferences")
def update_default_exchange(payload: MarketPrefIn):
    code = payload.default_exchange.strip().upper()
    if code not in ALLOWED_MARKETS:
        raise HTTPException(status_code=400, detail="Bourse invalide")
    conn = get_auth_db()
    try:
        conn.execute("UPDATE users SET default_exchange = ? WHERE id = ?", (code, payload.user_id))
        conn.commit()
        return {"status": "ok", "default_exchange": code}
    finally:
        conn.close()
