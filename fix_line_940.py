import py_compile

with open("app.py", "r", encoding="utf-8") as f:
    code = f.read()

code = code.replace("\n    legal_footer.render_legal_footer()\n    st.stop()", "\n        legal_footer.render_legal_footer()\n    st.stop()", 1)

with open("app.py", "w", encoding="utf-8") as f:
    f.write(code)

py_compile.compile("app.py", doraise=True)
print("APP_SYNTAXE_100_POURCENT_OK")
