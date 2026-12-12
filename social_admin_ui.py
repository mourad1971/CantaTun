import os, sqlite3, streamlit as st
import social_publisher as sp

def render_social_publisher_panel():
    st.markdown("### 📣 Diffusion Réseaux Sociaux (LinkedIn, Facebook, X)")
    sp.load_env()
    sp.init_log_table()
    col_s1, col_s2, col_s3 = st.columns(3)
    col_s1.info(f"LinkedIn : {'✅ Configuré' if os.getenv('LINKEDIN_ACCESS_TOKEN') else '⚠️ Clé manquante'}")
    col_s2.info(f"Facebook : {'✅ Configuré' if os.getenv('FACEBOOK_PAGE_TOKEN') else '⚠️ Clé manquante'}")
    col_s3.info(f"X (Twitter) : {'✅ Configuré' if os.getenv('X_ACCESS_TOKEN') else '⚠️ Clé manquante'}")
    try:
        recap = sp.build_bvmt_recap()
    except Exception as e:
        st.error(f"Erreur lecture BVMT : {e}"); return
    st.caption(f"Séance détectée : **{recap['session_date']}** | Synchronisation BVMT : **{'Validée' if recap['sync_ok'] else 'En attente'}**")
    txt_long = st.text_area("Texte LinkedIn & Facebook", value=recap["long_text"], height=210, key="soc_long")
    txt_short = st.text_area("Texte X (280 car. max)", value=recap["short_text"], height=90, max_chars=280, key="soc_short")
    c1, c2, c3, c4 = st.columns(4)
    force_pub = c4.checkbox("Forcer (ignorer anti-doublon)", value=False)
    if c1.button("Publier LinkedIn", type="primary"):
        st.write(sp.publish_all(["linkedin"], txt_long, txt_short, force=force_pub))
    if c2.button("Publier Facebook", type="primary"):
        st.write(sp.publish_all(["facebook"], txt_long, txt_short, force=force_pub))
    if c3.button("Publier X", type="primary"):
        st.write(sp.publish_all(["x"], txt_long, txt_short, force=force_pub))
    if st.button("🚀 Diffuser sur les 3 réseaux maintenant"):
        st.write(sp.publish_all(["linkedin", "facebook", "x"], txt_long, txt_short, force=force_pub))
    con = sqlite3.connect(sp.DB_PATH)
    rows = con.execute("SELECT session_date, platform, status, post_id, created_at FROM social_posts_log ORDER BY id DESC LIMIT 15").fetchall()
    con.close()
    if rows:
        st.markdown("#### Historique des diffusions")
        st.dataframe([{"Séance": r[0], "Réseau": r[1], "Statut": r[2], "ID / Réponse": r[3], "Date": r[4]} for r in rows], width="stretch", hide_index=True)
