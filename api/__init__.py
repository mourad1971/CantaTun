"""Compatibilité : garantit que `db.get_conn` existe avant l'import de analytics / portfolio.
- si le module `db` du projet fournit déjà get_conn, rien n'est modifié ;
- s'il est absent, cassé, ou si un autre module `db` le masque, get_conn est branché sur db_manager."""
import sys
import types

try:
    import db
except Exception:
    db = types.ModuleType("db")
    sys.modules["db"] = db

if not hasattr(db, "get_conn"):
    import db_manager
    db.get_conn = db_manager.get_db_connection