"""Authentification par token JWT. Le secret vient d'une variable d'environnement, jamais du code."""
import datetime as dt
import os

import jwt  # PyJWT
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

import db_manager

TOKEN_TTL_HOURS = 24 * 7
_bearer = HTTPBearer()


def _secret() -> str:
    s = os.environ.get("BTAQ_JWT_SECRET")
    if not s or len(s) < 32:
        raise RuntimeError("Définir BTAQ_JWT_SECRET (32 caractères minimum).")
    return s


def verify_user(username: str, password: str):
    """Réutilise exactement la vérification du site (auth_manager.authenticate_user).
    Retourne {"id", "username", "role"} si les identifiants sont valides, sinon None."""
    import auth_manager
    user = auth_manager.authenticate_user(username.strip(), password)
    if isinstance(user, dict) and user.get("id") is not None:
        return {"id": int(user["id"]), "username": user.get("username"), "role": user.get("role")}
    return None


def _is_active(uid: int) -> bool:
    with db_manager.get_db_connection() as conn:
        row = conn.execute("SELECT is_active FROM users WHERE id = ?", (uid,)).fetchone()
    return bool(row and row[0])


def create_token(user_id: int) -> str:
    exp = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=TOKEN_TTL_HOURS)
    return jwt.encode({"sub": str(user_id), "exp": exp}, _secret(), algorithm="HS256")


def current_user_id(cred: HTTPAuthorizationCredentials = Depends(_bearer)) -> int:
    try:
        uid = int(jwt.decode(cred.credentials, _secret(), algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Token invalide ou expiré")
    if not _is_active(uid):  # un compte désactivé perd l'accès immédiatement
        raise HTTPException(403, "Compte inactif")
    return uid
