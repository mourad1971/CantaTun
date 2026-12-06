import py_compile

with open("app.py", "r", encoding="utf-8") as f:
    lines = f.read().splitlines()

idx_else = next(i for i, l in enumerate(lines) if i > 935 and l.strip() == "else:")
inner_indent = lines[idx_else][:len(lines[idx_else]) - len(lines[idx_else].lstrip())] + "    "

for j in range(idx_else - 5, idx_else):
    s = lines[j].strip()
    if s in ("legal_footer.render_legal_footer()", "st.stop()"):
        lines[j] = inner_indent + s

with open("app.py", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

py_compile.compile("app.py", doraise=True)
print("LOCAL_APP_COMPILE_OK")
