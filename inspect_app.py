#!/usr/bin/env python3
"""Inspection de l'architecture et de la sécurité d'une application Python / Streamlit / SQLite.

Usage (terminal, dans le dossier de l'application, environnement (venv) activé) :
    python inspect_app.py                 -> inspecte le dossier où se trouve ce script
    python inspect_app.py C:\\chemin\\vers\\dossier

LECTURE SEULE : ne modifie ni le code ni la base de données (ouverte en mode lecture seule).
Aucune installation requise (bibliothèque standard uniquement).
Le rapport est affiché puis enregistré dans « rapport_inspection.md ».
"""
import ast
import importlib.metadata as md
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

SEV_ORDER = {"ÉLEVÉ": 0, "MOYEN": 1, "FAIBLE": 2, "INFO": 3}
SECTIONS = ["Sécurité du code", "Configuration", "Dépendances", "Base de données",
            "Qualité des données", "Architecture"]
EXCLUDE_DIRS = {"venv", ".venv", "env", "__pycache__", ".git", "node_modules", "site-packages",
                ".idea", ".vscode", ".pytest_cache"}
SELF = Path(__file__).name
# Dossiers de copies/sauvegardes/paquets de déploiement : ignorés de l'analyse détaillée (doublons du code)
BACKUP_DIR_RE = re.compile(r"^(archives?(_.*)?|backups?(_.*)?|.*_backup|save_.*|deploy_ready|dist|build)$", re.I)
SKIPPED = set()
FILE_COPY_RE = re.compile(r".*(_version_stable|_stable|_backup|_bak|_old|_copy|_copie)\.py$|.* \(\d+\)\.py$", re.I)
SKIPPED_FILES = set()


@dataclass
class Finding:
    section: str
    sev: str
    title: str
    where: str = ""
    detail: str = ""
    fix: str = ""


FINDINGS: list = []


def add(section, sev, title, where="", detail="", fix=""):
    FINDINGS.append(Finding(section, sev, title, where, detail, fix))


def walk(root: Path):
    for dp, dn, fn in os.walk(root):
        keep = []
        for d in dn:
            if d in EXCLUDE_DIRS or d.startswith("venv"):
                continue
            if BACKUP_DIR_RE.match(d):
                SKIPPED.add(Path(dp) / d)
                continue
            keep.append(d)
        dn[:] = keep
        for f in fn:
            yield Path(dp) / f


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


# =====================================================================
# 1. SÉCURITÉ DU CODE (analyse statique, sans exécuter le code)
# =====================================================================
DANGEROUS = {
    "eval": ("ÉLEVÉ", "eval() exécute du texte comme du code.", "Supprimer eval ; utiliser ast.literal_eval ou json.loads."),
    "exec": ("ÉLEVÉ", "exec() exécute du texte comme du code.", "Supprimer exec ; réécrire la logique en code normal."),
    "os.system": ("ÉLEVÉ", "os.system lance une commande système depuis du texte.", "Utiliser subprocess.run([...], shell=False)."),
    "os.popen": ("ÉLEVÉ", "os.popen lance une commande système depuis du texte.", "Utiliser subprocess.run([...], shell=False)."),
    "pickle.load": ("ÉLEVÉ", "pickle peut exécuter du code caché dans un fichier.", "Utiliser JSON, CSV ou Parquet."),
    "pickle.loads": ("ÉLEVÉ", "pickle peut exécuter du code caché dans des données.", "Utiliser JSON, CSV ou Parquet."),
    "marshal.loads": ("ÉLEVÉ", "marshal peut exécuter du code caché.", "Utiliser JSON."),
    "yaml.load": ("MOYEN", "yaml.load sans SafeLoader peut exécuter du code.", "Utiliser yaml.safe_load."),
    "__import__": ("MOYEN", "Import dynamique : difficile à contrôler.", "Préférer un import normal."),
}
SQL_FUNCS = {"execute", "executemany", "executescript", "read_sql", "read_sql_query", "read_sql_table"}
NETWORK_LIBS = {"requests", "urllib", "urllib3", "httpx", "aiohttp", "socket", "smtplib", "ftplib",
                "yfinance", "paramiko"}


def dotted(n):
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        b = dotted(n.value)
        return f"{b}.{n.attr}" if b else n.attr
    return ""


def is_const(n, value):
    return isinstance(n, ast.Constant) and n.value is value


def html_kind(a):
    """Classe l'argument HTML : fixe (texte constant), variable (nom de variable) ou assemblé (f-string, concaténation, format)."""
    if a is None:
        return "variable"
    if isinstance(a, ast.Constant):
        return "fixe"
    if isinstance(a, ast.JoinedStr):
        return "assemblé" if any(isinstance(v, ast.FormattedValue) for v in a.values) else "fixe"
    if isinstance(a, ast.BinOp):
        return "fixe" if isinstance(a.left, ast.Constant) and isinstance(a.right, ast.Constant) else "assemblé"
    if isinstance(a, ast.Call):
        if isinstance(a.func, ast.Attribute) and a.func.attr == "format":
            return "assemblé"
        return "fixe" if all(isinstance(x, ast.Constant) for x in a.args) and not a.keywords else "assemblé"
    return "variable"


class SecurityVisitor(ast.NodeVisitor):
    def __init__(self, rel):
        self.rel = rel
        self.imports = set()
        self.html = {"assemblé": [], "variable": [], "fixe": []}

    def finish(self, has_escape):
        def lines(l):
            return ", ".join(map(str, l[:8])) + ("…" if len(l) > 8 else "")
        h = self.html
        if h["assemblé"]:
            add("Sécurité du code", "FAIBLE" if has_escape else "MOYEN",
                f"HTML assemblé avec des valeurs variables (unsafe_allow_html) × {len(h['assemblé'])}", f"{self.rel}: lignes {lines(h['assemblé'])}",
                "Si une valeur vient de la base, d'un fichier importé ou d'un champ saisi, elle peut injecter du code dans la page."
                + (" html.escape est utilisé dans ce fichier : vérifier qu'il couvre chaque valeur." if has_escape else ""),
                "Appliquer html.escape(valeur) à tout texte non maîtrisé avant de l'insérer dans le HTML.")
        if h["variable"]:
            add("Sécurité du code", "FAIBLE", f"HTML passé par une variable (unsafe_allow_html) × {len(h['variable'])}",
                f"{self.rel}: lignes {lines(h['variable'])}", "Contenu non vérifiable automatiquement : à contrôler si la variable reçoit des données externes.")
        if h["fixe"]:
            add("Sécurité du code", "INFO", f"HTML fixe de mise en forme (unsafe_allow_html) × {len(h['fixe'])}",
                f"{self.rel}: lignes {lines(h['fixe'])}", "Texte constant : sans risque en soi.")

    def where(self, node):
        return f"{self.rel}:{node.lineno}"

    def visit_Import(self, node):
        for a in node.names:
            self.imports.add(a.name.split(".")[0])

    def visit_ImportFrom(self, node):
        if node.level == 0 and node.module:
            self.imports.add(node.module.split(".")[0])

    def visit_ExceptHandler(self, node):
        if node.type is None:
            add("Sécurité du code", "FAIBLE", "« except: » sans type d'erreur", self.where(node),
                "Cache toutes les erreurs, y compris l'arrêt du programme.", "Écrire « except Exception as e: » et traiter l'erreur.")
        elif all(isinstance(s, ast.Pass) for s in node.body):
            add("Sécurité du code", "FAIBLE", "Erreur ignorée en silence", self.where(node),
                "Une erreur est attrapée puis ignorée : des problèmes passent inaperçus.", "Au minimum, afficher ou enregistrer l'erreur.")
        self.generic_visit(node)

    def visit_Call(self, node):
        name = dotted(node.func)
        last = name.split(".")[-1]
        if name in DANGEROUS:
            sev, why, fix = DANGEROUS[name]
            add("Sécurité du code", sev, f"Appel à {name}()", self.where(node), why, fix)
        if name.startswith("subprocess."):
            shell = any(k.arg == "shell" and is_const(k.value, True) for k in node.keywords)
            if shell:
                add("Sécurité du code", "ÉLEVÉ", f"{name}(…, shell=True)", self.where(node),
                    "Permet l'injection de commandes si une partie vient de l'utilisateur.", "Utiliser shell=False avec une liste d'arguments.")
            else:
                add("Sécurité du code", "MOYEN", f"Lancement d'un programme externe ({name})", self.where(node),
                    "À vérifier : les arguments ne doivent jamais venir d'un fichier ou d'un champ saisi.")
        for k in node.keywords:
            if k.arg == "verify" and is_const(k.value, False):
                add("Sécurité du code", "MOYEN", "Vérification du certificat HTTPS désactivée (verify=False)", self.where(node),
                    "Permet l'interception des échanges.", "Retirer verify=False.")
            if k.arg == "unsafe_allow_html" and is_const(k.value, True):
                self.html[html_kind(node.args[0] if node.args else None)].append(node.lineno)
            if k.arg == "debug" and is_const(k.value, True):
                add("Sécurité du code", "MOYEN", "Mode debug activé (debug=True)", self.where(node),
                    "Peut exposer des informations internes.", "Désactiver en usage normal.")
        if last in SQL_FUNCS and node.args:
            a = node.args[0]
            bad = False
            if isinstance(a, ast.JoinedStr) and any(isinstance(v, ast.FormattedValue) for v in a.values):
                bad = True
            elif isinstance(a, ast.BinOp) and isinstance(a.op, (ast.Add, ast.Mod)) and not (
                    isinstance(a.left, ast.Constant) and isinstance(a.right, ast.Constant)):
                bad = True
            elif isinstance(a, ast.Call) and isinstance(a.func, ast.Attribute) and a.func.attr == "format":
                bad = True
            if bad:
                add("Sécurité du code", "ÉLEVÉ", "Requête SQL construite par assemblage de texte", self.where(node),
                    "Risque d'injection SQL si une valeur vient de l'utilisateur ou d'un fichier.",
                    "Utiliser des paramètres : execute(\"... WHERE x = ?\", (valeur,)).")
        self.generic_visit(node)


SECRET_RE = re.compile(r"""(?i)\b(api[_-]?key|secret|passw(?:or)?d|passwd|pwd|token|private[_-]?key)\w*\s*[:=]\s*["']([^"']{8,})["']""")
PLACEHOLDER_RE = re.compile(r"(?i)xxx|your|changeme|example|<.*>|\*{3,}|todo|placeholder")
TOKEN_PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "clé d'accès AWS"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{20,}"), "clé d'API (format sk-…)"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"), "jeton GitHub"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "clé privée"),
]


def scan_secrets(rel, text):
    for i, line in enumerate(text.splitlines(), 1):
        m = SECRET_RE.search(line)
        if m and not PLACEHOLDER_RE.search(m.group(2)):
            add("Sécurité du code", "ÉLEVÉ", f"Secret écrit en clair dans le code ({m.group(1)})", f"{rel}:{i}",
                "Quiconque lit le fichier voit la valeur (la valeur n'est pas reproduite ici).",
                "Placer la valeur dans une variable d'environnement et révoquer/changer la clé exposée.")
        for rx, label in TOKEN_PATTERNS:
            if rx.search(line):
                add("Sécurité du code", "ÉLEVÉ", f"Possible {label} dans le code", f"{rel}:{i}",
                    "Un motif typique de secret a été trouvé.", "Le retirer du code et le révoquer.")


def scan_sensitive_files(root):
    for p in walk(root):
        n = p.name.lower()
        if n == ".env" or n.startswith(".env.") or n == "secrets.toml" or p.suffix.lower() in (".pem", ".key", ".pfx", ".p12") or n in ("id_rsa", "id_ed25519"):
            add("Sécurité du code", "MOYEN", "Fichier sensible présent dans le dossier", p.relative_to(root).as_posix(),
                "Ne jamais l'envoyer par e-mail, l'archiver ou le publier.", "Le garder hors du dossier partagé ; l'exclure de toute sauvegarde publique.")


# =====================================================================
# 2. CONFIGURATION STREAMLIT
# =====================================================================
CONFIG_FIX = ("Créer le fichier .streamlit\\config.toml dans le dossier de l'application avec :\n"
              "[server]\naddress = \"localhost\"\n\n[browser]\ngatherUsageStats = false")


def load_toml(p: Path):
    if not p.exists():
        return {}
    try:
        import tomllib
        return tomllib.loads(p.read_text("utf-8-sig"))
    except Exception:
        return None


def deep_update(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            deep_update(a[k], v)
        else:
            a[k] = v


def check_streamlit_config(root, uses_streamlit):
    if not uses_streamlit:
        return
    sec = "Configuration"
    cfg = {}
    for c in (Path.home() / ".streamlit" / "config.toml", root / ".streamlit" / "config.toml"):
        data = load_toml(c)
        if data is None:
            add(sec, "FAIBLE", "Fichier config.toml illisible", str(c), "Erreur de format dans le fichier.")
        else:
            deep_update(cfg, data)
    launch = ""
    for p in walk(root):
        if p.suffix.lower() in (".bat", ".cmd", ".ps1", ".sh"):
            launch += p.read_text("utf-8-sig", errors="replace")
    flag_local = bool(re.search(r"--server\.address[ =]+(localhost|127\.0\.0\.1)", launch))
    addr = cfg.get("server", {}).get("address")
    if addr not in ("localhost", "127.0.0.1", "::1") and not flag_local:
        add(sec, "MOYEN", "L'application n'est pas explicitement limitée à votre ordinateur", ".streamlit/config.toml",
            "Sans adresse d'écoute fixée, l'application peut être joignable depuis d'autres appareils du même réseau, et elle n'a aucun mot de passe. "
            "(Ignorez ce point si vous la lancez toujours avec --server.address localhost.)", CONFIG_FIX)
    if cfg.get("browser", {}).get("gatherUsageStats") is not False:
        add(sec, "FAIBLE", "Statistiques d'usage Streamlit non désactivées", ".streamlit/config.toml",
            "Par défaut, Streamlit envoie des statistiques d'usage à son éditeur.", "Ajouter gatherUsageStats = false dans [browser].")
    if cfg.get("server", {}).get("enableXsrfProtection") is False:
        add(sec, "MOYEN", "Protection XSRF désactivée", ".streamlit/config.toml",
            "Réduit la protection contre les requêtes forgées depuis un autre site.", "Retirer enableXsrfProtection = false.")


# =====================================================================
# 3. DÉPENDANCES
# =====================================================================
def check_dependencies(root, all_imports, local_modules):
    sec = "Dépendances"
    reqs = {}
    files = sorted(root.glob("requirements*.txt"))
    for f in files:
        for line in f.read_text("utf-8-sig", errors="replace").splitlines():
            line = line.split("#")[0].strip()
            if not line or line.startswith(("-", "http", "git+")):
                continue
            m = re.match(r"^([A-Za-z0-9_.\-]+)\s*(?:\[[^\]]*\])?\s*(.*)$", line)
            if m:
                reqs[norm(m.group(1))] = (m.group(1), m.group(2).strip(), f.name)
    third = {m for m in all_imports if m not in sys.stdlib_module_names and m not in local_modules}
    if not files:
        if third:
            add(sec, "MOYEN", "Aucun fichier requirements.txt", "",
                "Impossible de réinstaller l'application à l'identique sur un autre poste.",
                "Créer requirements.txt (voir la suggestion de versions ci-dessous si l'environnement est activé).")
        return
    unpinned = [orig for (orig, spec, _f) in reqs.values() if "==" not in spec]
    if unpinned:
        sug = []
        for name in unpinned:
            try:
                sug.append(f"{name}=={md.version(name)}")
            except Exception:
                sug.append(f"{name}  (version installée introuvable : activez le venv avant l'inspection)")
        add(sec, "FAIBLE", f"{len(unpinned)} dépendance(s) sans version figée", ", ".join(f.name for f in files),
            "Une réinstallation future peut récupérer une version différente et casser l'application ou introduire du code non vérifié.",
            "Remplacer par les versions exactes installées :\n" + "\n".join(sug))
    try:
        dist_map = md.packages_distributions()
    except Exception:
        dist_map = {}
    undeclared = []
    for m in sorted(third):
        dists = dist_map.get(m, [m])
        if not any(norm(d) in reqs for d in dists):
            undeclared.append(m)
    if undeclared:
        add(sec, "FAIBLE", "Modules importés mais absents de requirements.txt", "",
            ", ".join(undeclared) + " (dépendances indirectes possibles).", "Les ajouter s'ils sont utilisés directement.")


# =====================================================================
# 4 & 5. BASE DE DONNÉES + QUALITÉ DES DONNÉES (lecture seule)
# =====================================================================
CURRENCY_HINTS = {"currency", "devise", "exchange", "place", "bourse", "market", "marche"}
PRICE_HINTS = {"close", "cloture", "price", "prix"}


def inspect_db(root, path):
    sec, qual = "Base de données", "Qualité des données"
    r = path.relative_to(root).as_posix()
    try:
        con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        q = lambda sql: con.execute(sql).fetchall()
        ic = q("PRAGMA integrity_check")[0][0]
    except sqlite3.Error as e:
        add(sec, "ÉLEVÉ", "Base illisible ou corrompue", r, str(e))
        return
    if ic != "ok":
        add(sec, "ÉLEVÉ", "Contrôle d'intégrité en échec", r, ic[:200], "Restaurer une sauvegarde.")
    tables = [x[0] for x in q("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    schema_sql = " ".join((x[0] or "") for x in q("SELECT sql FROM sqlite_master WHERE type='table'")).upper()
    cols, counts, any_fk = {}, {}, False
    for t in tables:
        tq = t.replace('"', '""')
        info = q(f'PRAGMA table_info("{tq}")')
        cols[t] = {row[1].lower() for row in info}
        counts[t] = q(f'SELECT COUNT(*) FROM "{tq}"')[0][0]
        if not any(row[5] > 0 for row in info):
            add(sec, "MOYEN", f"Table « {t} » sans clé primaire", r, "Risque de doublons impossibles à distinguer.",
                "Ajouter une clé primaire.")
        if q(f'PRAGMA foreign_key_list("{tq}")'):
            any_fk = True
    size_kb = path.stat().st_size / 1024
    add(sec, "INFO", f"{r} : {size_kb:.0f} Ko, intégrité OK", r,
        "Tables : " + ", ".join(f"{t} ({counts[t]} lignes)" for t in tables))
    if tables and "CHECK" not in schema_sql and not any_fk:
        add(sec, "FAIBLE", "Aucune contrainte de validité (CHECK) ni clé étrangère", r,
            "La base accepte des valeurs absurdes (quantité négative, sens inconnu, ticker inexistant).",
            "Ajouter des contraintes CHECK (ex. quantity > 0, side IN ('ACHAT','VENTE')).")
    allcols = set().union(*cols.values()) if cols else set()
    if allcols & PRICE_HINTS and not allcols & CURRENCY_HINTS:
        add(sec, "MOYEN", "Aucune colonne devise / place de cotation", r,
            "Des valeurs en USD, EUR ou TND seraient mélangées sans conversion ; deux places peuvent partager un même ticker.",
            "Ajouter une table companies avec devise et place de cotation, avant d'importer les données BVMT.")
    if "onedrive" in str(path).lower():
        add(sec, "FAIBLE", "La base est dans un dossier OneDrive", r, "Vos positions financières sont copiées dans le cloud.")
    add(sec, "INFO", "Chiffrement du fichier : non vérifiable ici", r,
        "SQLite ne chiffre pas ses fichiers ; protection possible par BitLocker (disque entier).")

    # ---- qualité des données ----
    def one(sql):
        return con.execute(sql).fetchone()[0]

    def safe(fn):
        try:
            fn()
        except sqlite3.Error:
            pass

    if "prices" in cols and {"ticker", "date", "close"} <= cols["prices"] and counts["prices"]:
        def prices_checks():
            bad_date = one("SELECT COUNT(*) FROM prices WHERE date NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'")
            if bad_date:
                add(qual, "MOYEN", f"{bad_date} date(s) de cours au mauvais format", "prices.date", "Format attendu AAAA-MM-JJ.")
            bad_close = one("SELECT COUNT(*) FROM prices WHERE close IS NULL OR close <= 0")
            if bad_close:
                add(qual, "MOYEN", f"{bad_close} cours de clôture vide ou ≤ 0", "prices.close")
            if {"high", "low"} <= cols["prices"]:
                hl = one("SELECT COUNT(*) FROM prices WHERE high IS NOT NULL AND low IS NOT NULL AND high < low")
                if hl:
                    add(qual, "MOYEN", f"{hl} séance(s) avec plus haut < plus bas", "prices")
            ext = con.execute(
                "WITH x AS (SELECT ticker, date, close, LAG(close) OVER (PARTITION BY ticker ORDER BY date) AS p FROM prices) "
                "SELECT ticker, date, p, close FROM x WHERE p > 0 AND ABS(close/p - 1) > 0.4 ORDER BY date DESC").fetchall()
            if ext:
                ex = "; ".join(f"{t} {d} ({p:.2f}→{c:.2f})" for t, d, p, c in ext[:5])
                add(qual, "FAIBLE", f"{len(ext)} variation(s) quotidienne(s) de plus de 40 %", "prices",
                    "Peut être un vrai choc, un split non ajusté ou une erreur de données. Exemples : " + ex)
            gaps = con.execute(
                "WITH x AS (SELECT ticker, date, julianday(date) - julianday(LAG(date) OVER (PARTITION BY ticker ORDER BY date)) AS g FROM prices) "
                "SELECT ticker, date, g FROM x WHERE g > 10 ORDER BY g DESC").fetchall()
            if gaps:
                ex = "; ".join(f"{t} avant {d} ({g:.0f} j)" for t, d, g in gaps[:5])
                add(qual, "FAIBLE", f"{len(gaps)} trou(s) de plus de 10 jours dans les séries", "prices", "Exemples : " + ex)
            per = con.execute("SELECT ticker, COUNT(*), MAX(date) FROM prices GROUP BY ticker").fetchall()
            short = [f"{t} ({n} séances)" for t, n, _m in per if n < 60]
            if short:
                add(qual, "INFO", "Historique court (moins de 60 séances)", "prices",
                    ", ".join(short) + " : indicateurs techniques et corrélations peu fiables.")
            try:
                gmax = max(datetime.strptime(m, "%Y-%m-%d") for _t, _n, m in per if m)
                stale = [t for t, _n, m in per if m and datetime.strptime(m, "%Y-%m-%d") < gmax - timedelta(days=14)]
                if stale:
                    add(qual, "INFO", "Valeurs sans cours récent (plus de 14 jours de retard)", "prices", ", ".join(stale))
            except ValueError:
                pass
        safe(prices_checks)

    if "financials" in cols and counts["financials"]:
        def fin_checks():
            if "equity" in cols["financials"]:
                neg = con.execute("SELECT ticker, year FROM financials WHERE equity <= 0").fetchall()
                if neg:
                    add(qual, "MOYEN", f"{len(neg)} exercice(s) avec fonds propres ≤ 0", "financials.equity",
                        "ROE et dette/fonds propres deviennent trompeurs (un ROE positif peut venir de deux nombres négatifs). Cas : "
                        + ", ".join(f"{t} {y}" for t, y in neg[:8]),
                        "Afficher ces ratios comme « non significatif » quand les fonds propres sont ≤ 0.")
            if "shares" in cols["financials"]:
                ns = one("SELECT COUNT(*) FROM financials WHERE shares IS NULL")
                if ns:
                    add(qual, "FAIBLE", f"{ns} ligne(s) sans nombre d'actions", "financials.shares", "BPA, PER et PBR impossibles à calculer.")
        safe(fin_checks)

    if "transactions" in cols and {"ticker", "side", "quantity", "price"} <= cols["transactions"] and counts["transactions"]:
        def tx_checks():
            bs = one("SELECT COUNT(*) FROM transactions WHERE side NOT IN ('ACHAT','VENTE')")
            if bs:
                add(qual, "MOYEN", f"{bs} transaction(s) avec un sens inconnu", "transactions.side")
            bn = one("SELECT COUNT(*) FROM transactions WHERE quantity <= 0 OR price <= 0")
            if bn:
                add(qual, "MOYEN", f"{bn} transaction(s) avec quantité ou prix ≤ 0", "transactions")
            order = "date, id" if {"date", "id"} <= cols["transactions"] else "rowid"
            held, over = defaultdict(float), []
            for t, s, qty in con.execute(f"SELECT ticker, side, quantity FROM transactions ORDER BY {order}"):
                held[t] += qty if s == "ACHAT" else -qty
                if held[t] < -1e-9:
                    over.append(t)
            if over:
                add(qual, "MOYEN", "Ventes supérieures aux quantités détenues", "transactions",
                    "Valeurs concernées : " + ", ".join(sorted(set(over))))
            if "prices" in cols:
                unk = [x[0] for x in con.execute("SELECT DISTINCT ticker FROM transactions WHERE ticker NOT IN (SELECT ticker FROM prices)")]
                if unk:
                    add(qual, "FAIBLE", "Transactions sur des valeurs sans cours en base", "transactions", ", ".join(unk))
        safe(tx_checks)
    con.close()


# =====================================================================
# 6. ARCHITECTURE
# =====================================================================
def find_cycle(graph):
    state, stack = {}, []

    def dfs(n):
        state[n] = 1
        stack.append(n)
        for m in graph.get(n, ()):
            if state.get(m) == 1:
                return stack[stack.index(m):] + [m]
            if state.get(m) is None:
                r = dfs(m)
                if r:
                    return r
        state[n] = 2
        stack.pop()
        return None

    for n in graph:
        if state.get(n) is None:
            r = dfs(n)
            if r:
                return r
    return None


def inspect_architecture(root, infos, uses_streamlit):
    sec = "Architecture"
    stems = {i["path"].stem for i in infos}
    graph = {i["path"].stem: {m for m in i["imports"] if m in stems and m != i["path"].stem} for i in infos}
    cyc = find_cycle(graph)
    if cyc:
        add(sec, "FAIBLE", "Imports circulaires entre modules", "", " → ".join(cyc), "Déplacer le code commun dans un module séparé.")
    for i in infos:
        t = i["text"]
        if "sqlite3.connect(" in t and ".close(" not in t and "closing(" not in t:
            add(sec, "MOYEN", "Connexion SQLite ouverte mais jamais fermée", i["rel"],
                "Avec sqlite3, « with conn: » valide les écritures mais ne ferme pas la connexion : fuite de connexions et fichier parfois verrouillé sous Windows.",
                "Utiliser contextlib.closing(sqlite3.connect(...)) ou appeler conn.close().")
        long = sorted([f for f in i["funcs"] if f[1] > 80], key=lambda f: -f[1])
        if long:
            add(sec, "FAIBLE", "Fonction(s) très longue(s) (> 80 lignes)", i["rel"],
                ", ".join(f"{n} ({ln} lignes)" for n, ln, _d in long[:3]), "Découper en fonctions plus petites.")
        if i["lines"] > 400:
            add(sec, "FAIBLE", f"Fichier volumineux ({i['lines']} lignes)", i["rel"], "", "Le séparer en modules.")
    uses_sqlite = any("sqlite3" in i["text"] for i in infos)
    if uses_streamlit and uses_sqlite and not any(("cache_data" in i["text"] or "cache_resource" in i["text"]) for i in infos):
        add(sec, "FAIBLE", "Aucun cache Streamlit alors que la base est lue à chaque clic", "",
            "Chaque interaction relit et recalcule tout : l'application ralentira quand la base grossira.", "Décorer les fonctions de lecture avec @st.cache_data.")
    names = {p.name.lower() for p in root.iterdir() if p.is_file()}
    if not any(n.startswith("readme") for n in names):
        add(sec, "FAIBLE", "Pas de fichier README", "", "", "Documenter l'installation et le lancement.")
    if not any(p.name.startswith("test_") or p.parent.name == "tests" for p in walk(root) if p.suffix == ".py"):
        add(sec, "FAIBLE", "Aucun test automatique", "", "Les corrections futures risquent de casser des calculs sans qu'on le voie.",
            "Ajouter quelques tests (pytest) sur les calculs : rendement, ROE, positions du portefeuille.")
    if (root / ".git").exists():
        gi = (root / ".gitignore").read_text("utf-8-sig", errors="replace") if (root / ".gitignore").exists() else ""
        if not re.search(r"\.db|data/", gi):
            add(sec, "MOYEN", "Dépôt Git sans exclusion de la base de données", ".gitignore",
                "Vos données financières risquent d'être publiées.", "Ajouter « *.db » et « data/ » dans .gitignore.")
    nfun = sum(len(i["funcs"]) for i in infos)
    ndoc = sum(1 for i in infos for f in i["funcs"] if f[2])
    if nfun and ndoc / nfun < 0.5:
        add(sec, "INFO", f"Fonctions documentées : {ndoc}/{nfun}", "", "", "Ajouter une phrase de description par fonction.")


def scan_backups(root):
    """Les copies de sauvegarde ne sont pas analysées en détail, mais on y cherche des secrets oubliés."""
    if not SKIPPED and not SKIPPED_FILES:
        return
    n_py, size, hits = 0, 0, []
    candidates = [p for d in sorted(SKIPPED) for p in d.rglob("*.py")] + sorted(SKIPPED_FILES)
    if True:
        for p in candidates:
            try:
                text = p.read_text("utf-8-sig", errors="replace")
                size += p.stat().st_size
            except OSError:
                continue
            n_py += 1
            for i, line in enumerate(text.splitlines(), 1):
                m = SECRET_RE.search(line)
                if (m and not PLACEHOLDER_RE.search(m.group(2))) or any(rx.search(line) for rx, _ in TOKEN_PATTERNS):
                    hits.append(f"{p.relative_to(root).as_posix()}:{i}")
    dirs = ", ".join(sorted([d.relative_to(root).as_posix() for d in SKIPPED] + [f.relative_to(root).as_posix() for f in SKIPPED_FILES]))
    add("Architecture", "INFO", f"{n_py} fichier(s) Python de sauvegarde/copie ignorés ({size / 1024:.0f} Ko)", dirs,
        "Ces copies ne sont pas analysées une par une. Pour inspecter l'une d'elles : python inspect_app.py \"chemin du dossier\".")
    if hits:
        add("Sécurité du code", "ÉLEVÉ", f"Secret en clair retrouvé dans {len(hits)} ligne(s) de copies de sauvegarde",
            "; ".join(hits[:3]), "Même retiré du code actuel, un secret reste lisible dans les anciennes copies (valeur non reproduite ici).",
            "Révoquer/changer la clé concernée, puis supprimer ou nettoyer ces copies avant tout partage.")


# =====================================================================
# RAPPORT
# =====================================================================
def render(root, infos):
    out = [f"# Rapport d'inspection – {root.name}", f"Généré le {datetime.now():%d/%m/%Y à %H:%M} – dossier : {root}", ""]
    c = Counter(f.sev for f in FINDINGS)
    out.append("**Résumé :** " + " | ".join(f"{s} : {c.get(s, 0)}" for s in SEV_ORDER))
    out.append("")
    out.append("## Carte des fichiers")
    for i in sorted(infos, key=lambda x: x["rel"]):
        loc = sorted(m for m in i["imports"] if m in {j["path"].stem for j in infos} and m != i["path"].stem)
        out.append(f"- {i['rel']} : {i['lines']} lignes, {len(i['funcs'])} fonctions" + (f", dépend de : {', '.join(loc)}" if loc else ""))
    for sec in SECTIONS:
        items = sorted((f for f in FINDINGS if f.section == sec), key=lambda f: SEV_ORDER[f.sev])
        out.append(f"\n## {sec}")
        if not items:
            out.append("- Rien à signaler.")
        for f in items:
            out.append(f"- [{f.sev}] {f.title}" + (f"  ({f.where})" if f.where else ""))
            if f.detail:
                out.append("    Pourquoi : " + f.detail.replace("\n", "\n    "))
            if f.fix:
                out.append("    Correctif : " + f.fix.replace("\n", "\n    "))
    top = [f for f in sorted(FINDINGS, key=lambda f: SEV_ORDER[f.sev]) if f.sev in ("ÉLEVÉ", "MOYEN")][:5]
    out.append("\n## À traiter en priorité")
    out += [f"{n}. [{f.sev}] {f.title}" for n, f in enumerate(top, 1)] or ["- Aucun point ÉLEVÉ ou MOYEN."]
    out.append("\nLimites : analyse statique et contrôles de base ; ce n'est pas un test d'intrusion.")
    return "\n".join(out)


def main():
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
    if not root.is_dir():
        print(f"Dossier introuvable : {root}")
        return 2
    print(f"Inspection de : {root}\n(lecture seule, aucune modification)\n")
    py_files = []
    for p in walk(root):
        if p.suffix != ".py" or p.name == SELF:
            continue
        if FILE_COPY_RE.match(p.name):
            SKIPPED_FILES.add(p)
        else:
            py_files.append(p)
    rel = lambda p: p.relative_to(root).as_posix()
    infos, all_imports, net = [], set(), defaultdict(set)
    for p in py_files:
        text = p.read_text("utf-8-sig", errors="replace")
        try:
            tree = ast.parse(text, filename=str(p))
        except SyntaxError as e:
            add("Architecture", "MOYEN", "Erreur de syntaxe Python", f"{rel(p)}:{e.lineno}", str(e.msg))
            continue
        v = SecurityVisitor(rel(p))
        v.visit(tree)
        v.finish("html.escape" in text or "escape(" in text)
        scan_secrets(rel(p), text)
        funcs = [(n.name, n.end_lineno - n.lineno + 1, bool(ast.get_docstring(n)))
                 for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        infos.append(dict(path=p, rel=rel(p), text=text, imports=v.imports, funcs=funcs, lines=len(text.splitlines())))
        all_imports |= v.imports
        for m in v.imports & NETWORK_LIBS:
            net[m].add(rel(p))
    if net:
        add("Sécurité du code", "INFO", "Accès réseau sortant", "",
            "; ".join(f"{m} ({', '.join(sorted(f))})" for m, f in sorted(net.items())),
            "Vérifier que ces appels ne se produisent que quand vous le décidez.")
    scan_sensitive_files(root)
    scan_backups(root)
    uses_streamlit = "streamlit" in all_imports
    check_streamlit_config(root, uses_streamlit)
    check_dependencies(root, all_imports, {i["path"].stem for i in infos})
    dbs = [p for p in walk(root) if p.suffix.lower() in (".db", ".sqlite", ".sqlite3")]
    if not dbs:
        add("Base de données", "INFO", "Aucune base SQLite trouvée", "", "Importez des données avant l'inspection pour contrôler leur qualité.")
    for d in dbs:
        inspect_db(root, d)
    inspect_architecture(root, infos, uses_streamlit)
    report = render(root, infos)
    print(report)
    out = root / "rapport_inspection.md"
    out.write_text(report, encoding="utf-8")
    print(f"\nRapport enregistré : {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

