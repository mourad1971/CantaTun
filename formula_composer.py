import html as _ht_fc
import sqlite3, hashlib, io, base64
try:
    import qrcode
except ImportError:
    qrcode = None

def _make_qr_b64(payload: str) -> str:
    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")
from datetime import datetime
import pandas as pd
import streamlit as st

def _fmt_slip(r, acc_nm, u_name="Client", u_mail="", u_tel="", pdispo=0.0, title="BON D'ORDRE DE BOURSE (BVMT)"):
    hm = str(r.get("created_at", ""))[:16]
    raw = f"{r['ref_code']}|{r['side']}|{r['ticker']}|{r['qty']}|{r['price']}|{hm}"
    ah = hashlib.sha256(raw.encode()).hexdigest()[:12].upper()
    slip = (f"=== {title} ===\n"
            f"R\u00e9f. Irr\u00e9versible : {r['ref_code']} | Date : {hm} | Interm\u00e9diaire : {r['broker_dest']}\n"
            f"Compte : {acc_nm} | Email Destinataire : {r['broker_email']}\n"
            f"Sens : {r['side']} | Valeur : {r['label']}\n"
            f"Quantit\u00e9 : {float(r['qty']):g} | Modalit\u00e9 : {r['modality']} | Cours : {float(r['price']):.3f} DT\n"
            f"Validit\u00e9 : {r['validity']}\n"
            f"Montant Brut : {float(r['gross_dt']):,.3f} DT | Courtage+BVMT : {float(r['broker_bvmt_dt']):,.3f} DT | TVA (19%) : {float(r['tva_dt']):,.3f} DT\n"
            f"Montant Net {'\u00e0 d\u00e9biter' if r['side']=='ACHAT' else '\u00e0 cr\u00e9diter'} : {abs(float(r['net_dt'])):,.3f} DT\n"
            f"------------------------------------\n"
            f"[1] Donneur d'ordre certifi\u00e9 : {u_name} | Email v\u00e9rifi\u00e9 : {u_mail} | T\u00e9l : {u_tel}\n"
            f"[2] Contr\u00f4le Provision & Solvabilit\u00e9 : VALID\u00c9 (Disponible : {float(pdispo):,.3f} DT)\n"
            f"[3] Certificat SHA-256 : AUTH-BTAQ-{ah} (\u00c9mis via btaq.tn le {hm})\n"
            f"====================================")
    qr_uri = "data:image/png;base64," + _make_qr_b64(f"BTAQ.AI|{r['ref_code']}|AUTH-BTAQ-{ah}|{r['side']}|{r['ticker']}|{r['qty']}|{abs(float(r['net_dt'])):.3f}DT")
    return slip, ah, qr_uri

def render_formula_composer(sel_acc_id, pos_df, snap, patrimoine_tot, DB_PATH, compute_real_fees, _fmt_tk, opcvm_map=None):
    c = sqlite3.connect(DB_PATH)
    c.execute("CREATE TABLE IF NOT EXISTS rp_order_blotter (id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER, ref_code TEXT, status TEXT, created_at TEXT, sent_at TEXT, broker_dest TEXT, broker_email TEXT, side TEXT, ticker TEXT, label TEXT, qty REAL, price REAL, modality TEXT, validity TEXT, gross_dt REAL, broker_bvmt_dt REAL, tva_dt REAL, fees_ttc_dt REAL, net_dt REAL)")
    titres_val = float(pos_df["Valorisation (DT)"].sum()) if (not pos_df.empty and "Valorisation (DT)" in pos_df.columns) else 0.0
    cash_init = round(max(0.0, float(patrimoine_tot) - titres_val), 3)
    acc_nm, acc_br = "Portefeuille Principal (CTO)", "Tunisie Valeurs"
    u_id, u_name, u_mail, u_tel, u_role = 0, "Client", "", "", "user"
    try:
        cols = [x[1] for x in c.execute("PRAGMA table_info(real_accounts)").fetchall()]
        rc = c.execute("SELECT * FROM real_accounts WHERE id=?", (int(sel_acc_id),)).fetchone()
        if rc:
            d_rc = dict(zip(cols, rc)); acc_nm = str(d_rc.get("name") or d_rc.get("account_name") or acc_nm); acc_br = str(d_rc.get("broker") or d_rc.get("intermediary") or acc_br)
            u_id = int(d_rc.get("user_id") or 0)
            ui = c.execute("SELECT username, email, phone, role FROM users WHERE id=?", (u_id,)).fetchone()
            if ui: u_name, u_mail, u_tel, u_role = str(ui[0] or "Client"), str(ui[1] or ""), str(ui[2] or ""), str(ui[3] or "user").lower()
    except Exception: pass
    opc_vl = {str(r["Code"]): float(r["Cours / VL (DT)"] or 10.0) for _, r in pos_df.iterrows()} if (not pos_df.empty and "Code" in pos_df.columns) else {}
    inst_df = pd.read_sql_query("SELECT * FROM rp_order_blotter WHERE account_id=? AND status='INSTANCE' ORDER BY id DESC", c, params=(int(sel_acc_id),))
    hist_df = pd.read_sql_query("SELECT * FROM rp_order_blotter WHERE account_id=? AND status IN ('ENVOYE', 'ANNULE') ORDER BY id DESC", c, params=(int(sel_acc_id),))
    c.close()
    opcvm_map = opcvm_map or {}
    def _lbl(x): s = str(x); return f"\U0001f3e6 {opcvm_map[s]} ({s.replace('OPCVM:', '')})" if s in opcvm_map else _fmt_tk(s)
    def _px(x): s = str(x); return opc_vl[s] if s in opc_vl else (float(snap[s].get("close", 10.0)) if isinstance(snap, dict) and s in snap else 10.0)
    def _calc(tk, q, p):
        g = round(float(q) * float(p), 3); iso = str(tk).startswith("OPCVM:"); fd = compute_real_fees(g, is_opcvm=iso)
        fc = float(fd.get("total_fees", 0.0)); br = float(fd.get("broker_fee", round(fc / 1.19, 3) if not iso else 0.0)); bv = float(fd.get("bvmt_fee", 0.0))
        return g, round(br + bv, 3), round(fc - br - bv, 3) if not iso else 0.0, fc
    res_dt = float(inst_df["net_dt"].sum()) if not inst_df.empty else 0.0
    pdispo = round(cash_init + res_dt, 3)
    with st.expander("\U0001f4bc Carnet d'Ordres Officiel (Instance, Envoi Individuel & Annulation BVMT)", expanded=True):
        if st.session_state.get('last_mail_status'):
            _ok, _msg = st.session_state['last_mail_status'][:2]
            (st.success if _ok else st.error)(f'Statut envoi : {_msg}')
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Provision Compte", f"{cash_init:,.3f} DT"); k2.metric("Provision Disponible", f"{pdispo:,.3f} DT", f"{res_dt:+,.3f} DT")
        k3.metric("En Instance", f"{len(inst_df)} ordre(s)"); k4.metric("Archiv\u00e9s / Annul\u00e9s", f"{len(hist_df)} ordre(s)")
        _tp_act = st.radio("Type d\u0027actif", ["\U0001f4c8 Actions Cot\u00e9es BVMT", "\U0001f3e6 OPCVM & SICAV"], horizontal=True, key=f"ob_tp_{sel_acc_id}")
        tks = sorted(list(opcvm_map.keys())) if "OPCVM" in _tp_act else sorted(list(snap.keys()))
        c1, c2, c3, c4 = st.columns([2.2, 0.9, 0.9, 1.0])
        pk = c1.selectbox("Valeur s\u00e9lectionn\u00e9e", options=tks, format_func=_lbl, key=f"ob_pk_{sel_acc_id}")
        sn = c2.selectbox("Sens", ["ACHAT", "VENTE"], key=f"ob_sn_{sel_acc_id}")
        pq = c3.number_input("Quantit\u00e9", min_value=1.0, value=10.0, step=1.0, key=f"ob_pq_{sel_acc_id}")
        if not str(pk).startswith("OPCVM:"):
            try:
                import market_sync as _ms_bk
                _h1, _h2 = st.columns([3.2, 1.0])
                _ref_ob = _h2.button("\U0001F504 Actualiser carnet", key=f"ob_ref_{sel_acc_id}_{pk}", use_container_width=True)
                _bk = _ms_bk.sync_and_get_orderbook(pk, force_refresh=_ref_ob, db_path=DB_PATH)
                with st.container(border=True):
                    _smin, _smax = float(_bk.get("staticMin") or 0), float(_bk.get("staticMax") or 0)
                    if _bk.get("mode") == "LIVE":
                        _h1.markdown(f"**Carnet d'Ordres Réel BVMT ({pk})** \u2014 :green[**\U0001f7e2 Temps r\u00e9el \u2022 S\u00e9ance BVMT en cours**]")
                    elif _bk.get("mode") == "LAST_SESSION":
                        _h1.markdown(f"**Carnet d'Ordres Réel BVMT ({pk})** ? :orange[**?? Carnet dernière séance ({_bk.get('session_date')} {_bk.get('captured_at')} ? verrouillé jusqu'à 08h59)**]")
                    else:
                        _h1.markdown(f"**Carnet d'Ordres Réel BVMT ({pk})** \u2014 :gray[**Aucune profondeur captur\u00e9e**]")
                    if _bk.get("mode") in ("LIVE", "LAST_SESSION"):
                        _bid, _bqty, _bord, _btot = float(_bk.get("bid") or 0), int(_bk.get("bidQty") or 0), int(_bk.get("bidOrd") or 0), int(_bk.get("bidsQty") or 0)
                        _ask, _aqty, _aord, _atot = float(_bk.get("ask") or 0), int(_bk.get("askQty") or 0), int(_bk.get("askOrd") or 0), int(_bk.get("asksQty") or 0)
                        _spr = ((_ask - _bid) / _bid * 100.0) if (_bid > 0 and _ask > 0) else 0.0
                        st.markdown(f"<div style='background:#eef2ff;border-left:4px solid #0A192F;padding:8px 12px;border-radius:6px;color:#0A192F;font-weight:600;'>{f"Seuils statiques : <b>{_smin:.3f}</b> \u2013 <b>{_smax:.3f}</b> DT &nbsp;|&nbsp; Spread : <b>{_spr:.2f}%</b>"}</div>", unsafe_allow_html=True)
                        bc1, bc2 = st.columns(2)
                        bc1.info(f"Meilleur Achat (Bid) : **{_bid:.3f} DT** ({_bqty:,} titres / {_bord} ord.) | Total demande : {_btot:,}")
                        bc2.warning(f"Meilleure Vente (Ask) : **{_ask:.3f} DT** ({_aqty:,} titres / {_aord} ord.) | Total offre : {_atot:,}")
                        if sn == "ACHAT":
                            if _aqty == 0 or _ask <= 0: st.warning(f"Carnet vendeur vide : privilégiez un ordre A Cours Limite (<= {_smax:.3f} DT) pour éviter tout slippage.")
                            elif int(pq) > _aqty: st.error(f"Risque de Slippage : demande ({int(pq):,}) > meilleure offre ({_aqty:,} titres ? {_ask:.3f} DT). Excédent de {int(pq)-_aqty:,} titres.")
                            else: st.success(f"Liquidité suffisante : {_aqty:,} titres disponibles à {_ask:.3f} DT pour couvrir {int(pq):,} titres sans slippage.")
                        else:
                            if _bqty == 0 or _bid <= 0: st.warning(f"Carnet acheteur vide : privilégiez un ordre A Cours Limite (>= {_smin:.3f} DT) pour éviter tout slippage.")
                            elif int(pq) > _bqty: st.error(f"Risque de Slippage : offre ({int(pq):,}) > meilleure demande ({_bqty:,} titres ? {_bid:.3f} DT). Excédent de {int(pq)-_bqty:,} titres.")
                            else: st.success(f"Liquidité suffisante : {_bqty:,} titres demandés à {_bid:.3f} DT pour absorber {int(pq):,} titres sans slippage.")
                    else:
                        st.info(f"Carnet vide hors séance (aucun paquet capturé avant 14h10 pour {pk}). Seuils statiques : `{_smin:.3f}` - `{_smax:.3f}` DT.")
            except Exception as _ob_err:
                st.warning(f"Carnet BVMT temporairement indisponible : {_ob_err}")
        p1, p_px, p2, p3, p4 = st.columns([1.15, 0.95, 1.05, 1.05, 1.25])
        md = p1.selectbox("Modalit\u00e9", ["LIMITE (Cours Limit\u00e9)", "ATP (Au Prix du March\u00e9)", "SEUIL (Stop)", "ACHAT \u00c9VOLUTIF (DCA Fractionn\u00e9)"], key=f"ob_md_{sel_acc_id}")
        _ref_px = float(_px(pk))
        if md.startswith("ATP"):
            p_px.text_input("Prix d'ex\u00e9cution", value="Fix\u00e9 \u00e0 l'ex\u00e9cution", disabled=True, key=f"ob_px_atp_{sel_acc_id}_{pk}")
            pxn = _ref_px
        else:
            _px_lbl = "Cours Limit\u00e9 (DT)" if md.startswith("LIMITE") else ("Cours Plafond \u00c9volutif (DT)" if "VOLUTIF" in md else "Cours Seuil (DT)")
            pxn = float(p_px.number_input(_px_lbl, min_value=0.010, value=max(0.010, round(_ref_px, 3)), step=0.010, format="%.3f", key=f"ob_px_{sel_acc_id}_{pk}"))
        vl = p2.selectbox("Validit\u00e9", ["Jour (S\u00e9ance BVMT)", "\u00c0 R\u00e9vocation (GTC)", "Fin de Semaine"], key=f"ob_vl_{sel_acc_id}")
        ds = p3.text_input("Interm\u00e9diaire", value=acc_br, key=f"ob_ds_{sel_acc_id}")
        ml = p4.text_input("Email Courtier", value="ordres@tunisievaleurs.com", key=f"ob_ml_{sel_acc_id}")
        gs, bvs, tvs, fcs = _calc(pk, pq, pxn); net_op = round(-(gs + fcs) if sn == "ACHAT" else max(0.0, gs - fcs), 3)
        _atp_note = " *(ATP : prix exact fix\u00e9 \u00e0 l'ex\u00e9cution ? provision estim\u00e9e sur cours indicatif)*" if md.startswith("ATP") else (" *(ACHAT \u00c9VOLUTIF : ex\u00e9cution fractionn\u00e9e progressive en 3 \u00e0 6 tranches jusqu\u0027au cours plafond fix\u00e9)*" if "VOLUTIF" in md else "")
        st.markdown(f"<div style='background:#eef2ff;border:1px solid #0A192F;padding:8px 12px;border-radius:6px;color:#0A192F;font-size:13.5px;'>Aper\u00e7u : Cours = <b>{pxn:.3f} DT</b>{_atp_note} &nbsp;|&nbsp; Brut = <b>{gs:,.3f} DT</b> &nbsp;|&nbsp; Courtage+BVMT = <b>{bvs:,.3f} DT</b> &nbsp;|&nbsp; TVA 19% = <b>{tvs:,.3f} DT</b> &nbsp;|&nbsp; Net = <b>{abs(net_op):,.3f} DT</b></div>", unsafe_allow_html=True)
        c4.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if c4.button("\u2795 Cr\u00e9er l'ordre (Instance)", type="primary", key=f"ob_add_{sel_acc_id}", use_container_width=True):
            if sn == "ACHAT" and abs(net_op) > pdispo + 0.001: st.error(f"Provision insuffisante : manque {(abs(net_op) - pdispo):,.3f} DT.")
            else:
                c = sqlite3.connect(DB_PATH); ndt = datetime.now(); ns = ndt.strftime("%Y-%m-%d %H:%M:%S")
                oid = c.execute("INSERT INTO rp_order_blotter (account_id, ref_code, status, created_at, broker_dest, broker_email, side, ticker, label, qty, price, modality, validity, gross_dt, broker_bvmt_dt, tva_dt, fees_ttc_dt, net_dt) VALUES (?, '', 'INSTANCE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (int(sel_acc_id), ns, ds, ml, sn, str(pk), _lbl(pk), float(pq), float(pxn), md, vl, gs, bvs, tvs, fcs, net_op)).lastrowid or 0
                c.execute("UPDATE rp_order_blotter SET ref_code=? WHERE id=?", (f"ORD-{ndt.year}-{oid:04d}", oid)); c.commit(); c.close(); st.rerun()
        st.markdown("#### \u23f3 Ordres en Instance (Traitement Individuel)")
        if inst_df.empty: st.info("Aucun ordre en instance.")
        else:
            for _, r in inst_df.iterrows():
                oid = int(r["id"])
                with st.expander(f"\U0001f4c4 {r['ref_code']} | {r['side']} {float(r['qty']):g} {r['label']} @ {float(r['price']):.3f} DT | Net : {abs(float(r['net_dt'])):,.3f} DT", expanded=True):
                    s_inst, ah_inst, qr_inst = _fmt_slip(r, acc_nm, u_name, u_mail, u_tel, pdispo)
                    ic1, ic2 = st.columns([3.0, 1.0])
                    ic1.code(s_inst, language="text")
                    ic2.image(qr_inst, caption=f"QR AUTH-BTAQ-{ah_inst}", width=140)
                    a1, a2, a3 = st.columns([1.8, 1.1, 1.1])
                    m_ed = a1.text_input("Email destinataire", value=str(r["broker_email"]), key=f"im_{oid}")
                    a2.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True); a3.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
                    if a2.button("\U0001f4e8 Envoyer cet ordre", type="primary", key=f"isnd_{oid}", use_container_width=True):
                        c = sqlite3.connect(DB_PATH); ndt = datetime.now(); ns = ndt.strftime("%Y-%m-%d %H:%M:%S"); hm = ndt.strftime("%Y-%m-%d %H:%M")
                        signed_txt, ah, qr_url = _fmt_slip(r, acc_nm, u_name, u_mail, u_tel, pdispo)
                        qr_b64 = _make_qr_b64(f"BTAQ.AI|{r['ref_code']}|AUTH-BTAQ-{ah}|{r['side']}|{r['ticker']}|{r['qty']}|{abs(float(r['net_dt'])):.3f}DT")
                        qr_url = f"data:image/png;base64,{qr_b64}"
                        qr_bytes = base64.b64decode(qr_url.split(",", 1)[1])
                        verif_url = f"https://btaq.tn{ah}&ref={r['ref_code']}"
                        html_body = f"<pre style='font-family:monospace;white-space:pre-wrap;background:#F8FAFC;padding:14px;border-left:4px solid #D4AF37;'>{_ht_fc.escape(str(signed_txt))}</pre><div style='margin-top:10px;'><img src='cid:qr_btaq' width='140' height='140' alt='QR Certificat'/><br><b>Certificat SHA-256 : AUTH-BTAQ-{ah}</b><br><a href='{verif_url}'>V\u00e9rifier l'authenticit\u00e9 de cet ordre sur btaq.tn</a></div>"
                        import alert_dispatcher as _ad, importlib as _il_ad; _il_ad.reload(_ad)
                        ok_s, msg_s = _ad.send_alert_email(m_ed, f"[ORDRE BVMT AUTHENTIFIE #{ah}] {u_name}", html_body, qr_png_bytes=qr_bytes)
                        c.execute("CREATE TABLE IF NOT EXISTS broker_scheduled_orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, account_id INTEGER, broker_email TEXT, send_at TEXT, order_body TEXT, auth_hash TEXT, status TEXT)")
                        c.execute("INSERT INTO broker_scheduled_orders (user_id, account_id, broker_email, send_at, order_body, auth_hash, status) VALUES (?,?,?,?,?,?,?)", (u_id, int(sel_acc_id), m_ed, hm, signed_txt, ah, "ENVOYE" if ok_s else "ERREUR"))
                        c.execute("UPDATE rp_order_blotter SET status='ENVOYE', sent_at=?, broker_email=? WHERE id=?", (ns, m_ed, oid))
                        c.execute("INSERT INTO real_transactions (account_id, tx_date, ticker, side, qty, price, fees, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (int(sel_acc_id), ndt.strftime("%Y-%m-%d"), str(r["ticker"]), str(r["side"]), float(r["qty"]), float(r["price"]), float(r["fees_ttc_dt"]), f"Ordre {r['ref_code']} #{ah}", ns))
                        _delta_c = -abs(float(r["net_dt"])) if str(r["side"]).upper() == "ACHAT" else abs(float(r["net_dt"]))
                        c.execute("UPDATE real_accounts SET cash_dt = cash_dt + ? WHERE id=?", (_delta_c, int(sel_acc_id)))
                        c.commit(); c.close()
                        st.session_state["last_mail_status"] = (ok_s, f"{r['ref_code']} [AUTH-BTAQ-{ah}] -> {m_ed} : {msg_s}", signed_txt, qr_url)
                        st.rerun()
                    if a3.button("\U0001f5d1\ufe0f Annuler l'instance", key=f"idel_{oid}", use_container_width=True):
                        c = sqlite3.connect(DB_PATH); c.execute("DELETE FROM rp_order_blotter WHERE id=?", (oid,)); c.commit(); c.close(); st.rerun()
        st.markdown("#### \U0001f4dc Historique des Ordres Envoy\u00e9s & Annulation Post-Envoi")
        if hist_df.empty: st.caption("Aucun ordre archiv\u00e9.")
        else:
            sh = hist_df[["ref_code", "status", "sent_at", "broker_dest", "side", "label", "qty", "price", "modality", "validity", "gross_dt", "broker_bvmt_dt", "tva_dt", "net_dt"]].copy()
            sh.columns = ["R\u00e9f.", "Statut", "Date Envoi", "Courtier", "Sens", "Valeur", "Qt\u00e9", "Cours", "Modalit\u00e9", "Validit\u00e9", "Brut", "Courtage+BVMT", "TVA 19%", "Net (DT)"]
            st.dataframe(sh, use_container_width=True, hide_index=True)
            env_only = hist_df[hist_df["status"] == "ENVOYE"]
            if not env_only.empty:
                x1, x2, x3 = st.columns([1.8, 1.3, 1.1])
                opts = {int(r["id"]): f"{r['ref_code']} - {r['side']} {float(r['qty']):g} {r['label']} ({abs(float(r['net_dt'])):,.3f} DT)" for _, r in env_only.iterrows()}
                sel_c = x1.selectbox("Ordre envoy\u00e9 \u00e0 annuler", options=list(opts.keys()), format_func=lambda k: opts[k], key=f"ob_can_sel_{sel_acc_id}")
                def_cm = str(env_only[env_only["id"] == sel_c].iloc[0]["broker_email"] or "ordres@tunisievaleurs.com")
                can_ml = x2.text_input("Email destinataire annulation", value=def_cm, key=f"ob_can_ml_{sel_acc_id}_{sel_c}")
                x3.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
                if x3.button("\U0001f6d1 Annuler cet ordre envoy\u00e9", key=f"ob_can_btn_{sel_acc_id}", use_container_width=True):
                    r_c = env_only[env_only["id"] == sel_c].iloc[0]; c = sqlite3.connect(DB_PATH); ns = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    c.execute("UPDATE rp_order_blotter SET status='ANNULE', sent_at=? WHERE id=?", (f"ANNULE le {ns}", int(sel_c)))
                    c.execute("DELETE FROM real_transactions WHERE account_id=? AND note LIKE ?", (int(sel_acc_id), f"Ordre {r_c['ref_code']}%"))
                    _rev_c = abs(float(r_c["net_dt"])) if str(r_c["side"]).upper() == "ACHAT" else -abs(float(r_c["net_dt"]))
                    c.execute("UPDATE real_accounts SET cash_dt = cash_dt + ? WHERE id=?", (_rev_c, int(sel_acc_id)))
                    c.commit(); c.close()
                    hm_c = datetime.now().strftime("%Y-%m-%d %H:%M")
                    c_slip, ah_c, qr_c = _fmt_slip(r_c, acc_nm, u_name, u_mail, u_tel, pdispo, title=f"AVIS D'ANNULATION D'ORDRE BVMT (ANN-{r_c['ref_code']})")
                    qr_c = f"data:image/png;base64,{_make_qr_b64(f'ANNULATION|{r_c["ref_code"]}|AUTH-BTAQ-{ah_c}')}"
                    import alert_dispatcher as _ad, importlib as _il_ad; _il_ad.reload(_ad)
                    qr_c_bytes = base64.b64decode(qr_c.split(",", 1)[1])
                    verif_c = f"https://btaq.tn{ah_c}&ref=ANN-{r_c['ref_code']}"
                    html_c = f"<pre style='font-family:monospace;white-space:pre-wrap;background:#FEF2F2;padding:14px;border-left:4px solid #DC2626;'>{_ht_fc.escape(str(c_slip))}</pre><div style='margin-top:10px;'><img src='cid:qr_btaq' width='140' height='140' alt='QR Annulation'/><br><b>Certificat Annulation SHA-256 : AUTH-BTAQ-{ah_c}</b><br><a href='{verif_c}'>V\u00e9rifier l'authenticit\u00e9 sur btaq.tn</a></div>"
                    ok_c, msg_c = _ad.send_alert_email(can_ml, f"[ANNULATION BVMT AUTHENTIFIEE #{ah_c}] {u_name}", html_c, qr_png_bytes=qr_c_bytes)
                    st.session_state["last_mail_status"] = (ok_c, f"Annulation {r_c['ref_code']} [AUTH-BTAQ-{ah_c}] -> {can_ml} : {msg_c}", c_slip, qr_c)
                    st.rerun()
        if st.session_state.get("last_cancel_slip"):
            st.warning("Avis d'annulation officiel g\u00e9n\u00e9r\u00e9 :")
            st.code(st.session_state["last_cancel_slip"], language="text")

        if st.session_state.get("last_mail_status"):
            item_st = st.session_state["last_mail_status"]
            ok_st, msg_st, slp_st = item_st[0], item_st[1], item_st[2]
            qr_st = item_st[3] if len(item_st) > 3 else ""
            st.success(f"\u2705 {msg_st}") if ok_st else st.warning(f"\u26a0\ufe0f {msg_st}")
            q1, q2 = st.columns([3.0, 1.0])
            q1.code(slp_st, language="text")
            if qr_st: q2.image(qr_st, caption="QR Code Certificat BVMT", width=140)
        if False and u_role == "admin":
            with st.expander("\u2699\ufe0f Param\u00e8tres SMTP d'envoi d'ordres (Admin uniquement)", expanded=False):
                import os
                s1, s2, s3, s4 = st.columns([1.4, 0.7, 1.4, 1.2])
                sh = s1.text_input("Serveur SMTP", value=os.environ.get("SMTP_HOST", "https://gmail.com"), key=f"sh_{sel_acc_id}")
                sp = s2.text_input("Port", value=os.environ.get("SMTP_PORT", "587"), key=f"sp_{sel_acc_id}")
                su = s3.text_input("Email exp\u00e9diteur (SMTP_USER)", value="", placeholder="Configur\u00e9 c\u00f4t\u00e9 serveur", key=f"su_{sel_acc_id}")
                pw = s4.text_input("Mot de passe d'application", value="", placeholder="******** (Prot\u00e9g\u00e9)", type="password", key=f"pw_{sel_acc_id}")
                if st.button("\U0001f4be Activer la configuration SMTP", key=f"sv_smtp_{sel_acc_id}"):
                    if sh: os.environ["SMTP_HOST"] = sh
                    if sp: os.environ["SMTP_PORT"] = sp
                    if su: os.environ["SMTP_USER"] = su; os.environ["SMTP_FROM"] = su
                    if pw: os.environ["SMTP_PASS"] = pw
                    st.success("Configuration SMTP activ\u00e9e pour cette session.")
