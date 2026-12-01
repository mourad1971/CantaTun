import shutil
shutil.copy("app.py", "app_avant_cartes.py")

with open("app.py", "r", encoding="utf-8") as f:
    code = f.read()

code = code.replace(
    'st.info("**🤖 IA Analytique & Prévisionnelle**\\n\\nSimulations stochastiques Monte Carlo (1 000 trajectoires), cônes de confiance à 68 % et 95 %, détection d\'anomalies et classement Top 10 des opportunités BVMT.")',
    'st.markdown("""<div style="background:#F8FAFC;border:1px solid #E2E8F0;border-top:4px solid #059669;border-radius:10px;padding:18px;min-height:190px;"><div style="color:#0F172A;font-weight:700;font-size:16px;margin-bottom:8px;">🤖 IA Analytique & Prévisionnelle</div><p style="color:#334155;font-size:14px;line-height:1.5;margin:0;">Simulations stochastiques Monte Carlo (1 000 trajectoires), cônes de confiance à 68 % et 95 %, détection d\'anomalies et classement Top 10 des opportunités.</p></div>""", unsafe_allow_html=True)'
)

code = code.replace(
    'st.success("**⚖️ Gestion de Portefeuille UCITS**\\n\\nAllocation mathématique optimale sous contraintes réglementaires, Frontière Efficiente, matrice de corrélation et score de liquidité BVMT (/100).")',
    'st.markdown("""<div style="background:#F8FAFC;border:1px solid #E2E8F0;border-top:4px solid #059669;border-radius:10px;padding:18px;min-height:190px;"><div style="color:#0F172A;font-weight:700;font-size:16px;margin-bottom:8px;">⚖️ Gestion de Portefeuille UCITS</div><p style="color:#334155;font-size:14px;line-height:1.5;margin:0;">Allocation mathématique optimale sous contraintes réglementaires, Frontière Efficiente, matrice de corrélation et score de liquidité (/100).</p></div>""", unsafe_allow_html=True)'
)

code = code.replace(
    'st.warning("**🇹🇳 Spécificités Locales & Fiscalité**\\n\\nIntégration native des frais d\'intermédiation (IB), commissions BVMT/CMF, TVA 19 % et retenue à la source de 10 % sur les dividendes.")',
    'st.markdown("""<div style="background:#F8FAFC;border:1px solid #E2E8F0;border-top:4px solid #059669;border-radius:10px;padding:18px;min-height:190px;"><div style="color:#0F172A;font-weight:700;font-size:16px;margin-bottom:8px;">🇹🇳 Spécificités Locales & Fiscalité</div><p style="color:#334155;font-size:14px;line-height:1.5;margin:0;">Intégration native des frais d\'intermédiation (0,6 %), gestion séparée CTO et CEA, TVA 19 % et retenue à la source de 10 % sur les dividendes.</p></div>""", unsafe_allow_html=True)'
)

with open("app.py", "w", encoding="utf-8") as f:
    f.write(code)

print("TERMINE AVEC SUCCES !")

