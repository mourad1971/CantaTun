src_bytes = open("api/core_finance.py", "rb").read()
try:
    src = src_bytes.decode("utf-8-sig")
except UnicodeDecodeError:
    src = src_bytes.decode("cp1252")

marks = {
    "core_finance.py": '"""Logique métier extraite',
    "auth.py": '"""Authentification par token JWT',
    "main.py": '"""API mobile',
}
pos = sorted((src.find(m), name) for name, m in marks.items())
print(pos)
if any(p < 0 for p, _ in pos):
    raise SystemExit("Marqueur introuvable : le fichier ne contient pas les 3 blocs.")

for i, (p, name) in enumerate(pos):
    end = pos[i + 1][0] if i + 1 < len(pos) else len(src)
    lines = src[p:end].rstrip().splitlines()
    while lines and (not lines[-1].strip() or lines[-1].startswith("```") or lines[-1].startswith("## ")):
        lines.pop()
    with open("api/" + name, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(name, len(lines), "lignes")