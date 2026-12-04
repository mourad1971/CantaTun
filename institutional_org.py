# -*- coding: utf-8 -*-
import sqlite3, secrets
from datetime import datetime
import streamlit as st

def calculate_institutional_tier_pricing(seats: int, base_seat_price: float = 20.0, platform_fee: float = 49.0) -> dict:
    seats_norm = max(5, ((int(seats) + 4) // 5) * 5)
    num_tiers = seats_norm // 5
    seats_total = 0.0
    breakdown = []
    for t in range(1, num_tiers + 1):
        discount_pct = min(0.05 * (t - 1), 0.25)
        unit_price = round(base_seat_price * (1.0 - discount_pct), 3)
        tier_cost = round(5 * unit_price, 3)
        seats_total += tier_cost
        breakdown.append({"palier": t, "plage": f"{(t-1)*5 + 1} \u00e0 {t*5} postes", "remise_pct": round(discount_pct * 100, 1), "prix_unitaire": unit_price, "sous_total": tier_cost})
    full_price = round(seats_norm * base_seat_price, 3)
    return {"seats": seats_norm, "tiers": num_tiers, "base_seat_price": base_seat_price, "platform_fee": platform_fee, "seats_total": round(seats_total, 3), "total_discount": round(full_price - seats_total, 3), "total_monthly": round(seats_total + platform_fee, 3), "avg_seat_effective": round(seats_total / seats_norm, 3), "breakdown": breakdown}

def ensure_org_initialized(db_path: str, user_id: int) -> dict:
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        conn.close()
        return {}
    ud = dict(row)
    org_id = ud.get("org_id") or f"ORG-{user_id}-{secrets.token_hex(3).upper()}"
    org_name = ud.get("org_name") or ud.get("company_name") or ud.get("full_name") or "Espace Institutionnel"
    if not ud.get("org_id"):
        conn.execute("UPDATE users SET org_id=?, org_name=?, org_role='owner', max_seats=COALESCE(max_seats,5), seat_tier=COALESCE(seat_tier,1) WHERE id=?", (org_id, org_name, user_id))
        conn.commit()
        ud.update({"org_id": org_id, "org_name": org_name, "org_role": "owner", "max_seats": ud.get("max_seats") or 5})
    if conn.execute("SELECT COUNT(*) FROM institutional_portfolios WHERE org_id=? AND is_active=1", (org_id,)).fetchone()[0] == 0:
        conn.execute("INSERT INTO institutional_portfolios (org_id, owner_user_id, portfolio_name, strategy_type, cash_balance, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)", (org_id, user_id, "Portefeuille Principal (Actions BVMT)", "Mandat Actions BVMT", 100000.0, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
    conn.close()
    return ud


def render_institutional_workspace(db_path: str, user_id: int):
    org_user = ensure_org_initialized(db_path, user_id)
    if not org_user:
        return
    org_id, org_name, org_role, max_seats = org_user["org_id"], org_user.get("org_name") or "Organisation", org_user.get("org_role") or "owner", int(org_user.get("max_seats") or 5)
    st.markdown(f"### \U0001f3db\ufe0f Espace Institutionnel \u2014 **{org_name}** (`{org_id}`)")
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row

    unpaid = [dict(r) for r in conn.execute("SELECT * FROM org_invoices WHERE org_id=? AND status!='PAID' ORDER BY id DESC", (org_id,)).fetchall()]
    if unpaid:
        total_due = sum(float(inv["amount_tnd"]) for inv in unpaid)
        st.error(f"\u26a0\ufe0f **Facturation en attente de r\u00e8glement ({len(unpaid)} facture(s) impay\u00e9e(s)) : `{total_due:,.3f} DT`**")
        for inv in unpaid:
            with st.expander(f"\U0001f9fe Facture **{inv['invoice_ref']}** | Extension `{inv['old_seats']} \u2192 {inv['new_seats']} postes` | **`{float(inv['amount_tnd']):,.3f} DT`** | Statut : **{inv['status']}**", expanded=True):
                note_pay = st.text_input("R\u00e9f\u00e9rence virement / justificatif", value=inv.get("receipt_note") or "", key=f"note_inv_{inv['id']}")
                if st.button("Notifier le r\u00e8glement \u00e0 l'administration", key=f"btn_notify_inv_{inv['id']}"):
                    conn.execute("UPDATE org_invoices SET status='RECEIPT_SENT', receipt_note=? WHERE id=?", (note_pay.strip(), inv["id"]))
                    conn.commit()
                    st.success("Justificatif transmis au Back-Office \u03b2TAQ.AI !")
                    st.rerun()

    t1, t2, t3, t4 = st.tabs(["\U0001f4c2 Multi-Portefeuilles", f"\U0001f465 Gestion des Postes ({max_seats} max)", "\U0001f4b3 Simulateur & Extension", "\U0001f9fe Historique Factures"])
    with t1:
        ports = [dict(r) for r in conn.execute("SELECT * FROM institutional_portfolios WHERE org_id=? AND is_active=1 ORDER BY id ASC", (org_id,)).fetchall()]
        st.caption(f"**{len(ports)} portefeuille(s) actif(s)** rattach\u00e9s \u00e0 `{org_name}`.")
        for p in ports:
            st.markdown(f"- **{p['portfolio_name']}** | Strat\u00e9gie : `{p['strategy_type']}` | Liquidit\u00e9s : **`{float(p['cash_balance']):,.3f} DT`**")
        with st.expander("\u2795 Cr\u00e9er un nouveau portefeuille / mandat"):
            p_name = st.text_input("Nom du portefeuille", key="inst_pname")
            p_strat = st.selectbox("Type de mandat", ["Mandat Actions BVMT", "Portefeuille UCITS (Plafond 10%)", "Tr\u00e9sorerie & OPCVM", "Arbitrage & Liquidit\u00e9"], key="inst_pstrat")
            p_cash = st.number_input("Dotation initiale (DT)", min_value=1000.0, value=100000.0, step=5000.0, key="inst_pcash")
            if st.button("Cr\u00e9er ce portefeuille", type="primary", key="btn_create_inst_port") and p_name.strip():
                conn.execute("INSERT INTO institutional_portfolios (org_id, owner_user_id, portfolio_name, strategy_type, cash_balance, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)", (org_id, user_id, p_name.strip(), p_strat, float(p_cash), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                conn.commit()
                st.rerun()
    with t2:
        members = [dict(r) for r in conn.execute("SELECT id, email, full_name, org_role FROM users WHERE org_id=? ORDER BY id ASC", (org_id,)).fetchall()]
        st.info(f"**Occupation des licences :** `{len(members)} / {max_seats}` postes utilis\u00e9s (Palier {max_seats // 5}).")
        for m in members:
            badge_r = "\U0001f451 Administrateur" if m.get("org_role") == "owner" else "\U0001f464 Collaborateur"
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{m.get('full_name') or m['email']}** (`{m['email']}`) \u2014 {badge_r}")
            if org_role == "owner" and m["id"] != user_id and c2.button("R\u00e9voquer", key=f"rev_seat_{m['id']}"):
                conn.execute("UPDATE users SET org_id=NULL, is_active=0 WHERE id=?", (m["id"],))
                conn.commit()
                st.rerun()
        if org_role == "owner" and len(members) < max_seats:
            with st.expander("\u2795 Ajouter un poste collaborateur"):
                m_name = st.text_input("Nom & Pr\u00e9nom", key="inst_mname")
                m_email = st.text_input("Email professionnel", key="inst_memail")
                m_pass = st.text_input("Mot de passe provisoire (min. 8 car.)", type="password", key="inst_mpass")
                if st.button("Activer ce poste", type="primary", key="btn_add_seat"):
                    if len(m_pass) >= 8 and "@" in m_email and not conn.execute("SELECT id FROM users WHERE LOWER(email)=?", (m_email.strip().lower(),)).fetchone():
                        import auth_manager as _am
                        ok_c, msg_c = _am.create_user(username=m_email.strip().lower(), password=m_pass, full_name=m_name.strip() or m_email.strip(), role="institutionnel")
                        if ok_c:
                            conn.execute("UPDATE users SET email=?, role='institutionnel', is_active=1, subscription_end='2027-12-31', org_id=?, org_name=?, org_role='member', max_seats=? WHERE LOWER(username)=?", (m_email.strip().lower(), org_id, org_name, max_seats, m_email.strip().lower()))
                            conn.commit()
                            st.rerun()
                        else:
                            st.error(msg_c)
                    else:
                        st.error("Email invalide/existant ou mot de passe < 8 caract\u00e8res.")

    with t3:
        opts = [5, 10, 15, 20, 25, 30, 35, 40, 50]
        target = st.select_slider("Nombre de postes requis (paliers de 5)", options=opts, value=max_seats if max_seats in opts else 5, key="slider_inst_seats")
        q = calculate_institutional_tier_pricing(target)
        q_curr = calculate_institutional_tier_pricing(max_seats)
        ca, cb, cc = st.columns(3)
        ca.metric("Total Mensuel TTC", f"{q['total_monthly']:.3f} DT", f"-{q['total_discount']:.3f} DT remise")
        cb.metric("Co\u00fbt moyen / poste", f"{q['avg_seat_effective']:.3f} DT", "Base 20.000 DT")
        cc.metric("Socle API & Multi-Portefeuilles", f"{q['platform_fee']:.3f} DT", "Inclus")
        if target > max_seats and org_role == "owner":
            diff = round(q["total_monthly"] - q_curr["total_monthly"], 3)
            st.warning(f"\U0001f680 **Extension : `{max_seats} \u2192 {target} postes`** | Suppl\u00e9ment : **`+{diff:.3f} DT`** (Nouveau total : `{q['total_monthly']:.3f} DT/mois`).")
            if st.button(f"\u2705 Activer imm\u00e9diatement {target} postes (Facture +{diff:.3f} DT)", type="primary", key="btn_upgrade_seats"):
                inv_ref = f"FAC-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}"
                conn.execute("UPDATE users SET max_seats=?, seat_tier=? WHERE org_id=?", (target, target // 5, org_id))
                conn.execute("INSERT INTO org_invoices (invoice_ref, org_id, org_name, old_seats, new_seats, amount_tnd, status, created_at) VALUES (?, ?, ?, ?, ?, ?, 'UNPAID', ?)", (inv_ref, org_id, org_name, max_seats, target, diff, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                conn.commit()
                st.rerun()
        for b in q["breakdown"]:
            st.markdown(f"- **Palier {b['palier']}** ({b['plage']}) : `{b['prix_unitaire']:.3f} DT/poste` (remise `{b['remise_pct']:.0f}%`) \u2192 **`{b['sous_total']:.3f} DT`**")
    with t4:
        all_invs = [dict(r) for r in conn.execute("SELECT * FROM org_invoices WHERE org_id=? ORDER BY id DESC", (org_id,)).fetchall()]
        if not all_invs:
            st.caption("Aucune facture d'extension enregistr\u00e9e.")
        for inv in all_invs:
            st_b = "\U0001f7e2 PAY\u00c9E" if inv["status"] == "PAID" else f"\U0001f534 IMPAY\u00c9E ({inv['status']})"
            st.markdown(f"- **{inv['invoice_ref']}** ({inv['created_at'][:10]}) | `{inv['old_seats']} \u2192 {inv['new_seats']} postes` | **`{float(inv['amount_tnd']):,.3f} DT`** | {st_b}")
    conn.close()

def render_admin_org_billing(db_path: str):
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS org_invoices (id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_ref TEXT, org_id TEXT, org_name TEXT, old_seats INT, new_seats INT, amount_tnd REAL, status TEXT DEFAULT 'UNPAID', receipt_note TEXT, created_at TEXT, paid_at TEXT, is_archived INTEGER DEFAULT 0)")
    if "is_archived" not in [d[1] for d in conn.execute("PRAGMA table_info(org_invoices)").fetchall()]:
        conn.execute("ALTER TABLE org_invoices ADD COLUMN is_archived INTEGER DEFAULT 0")
        conn.commit()

    st.markdown("### \U0001f9fe Facturation & Extensions Multi-Postes (Back-Office)")
    c_f1, c_f2, c_f3 = st.columns([2, 2, 1.5])
    f_stat = c_f1.selectbox("Filtrer par statut", ["Actives (Non archiv\u00e9es)", "\U0001f534 Impay\u00e9es uniquement", "\U0001f7e2 Sold\u00e9es uniquement", "\U0001f4e6 Archiv\u00e9es"], key="adm_inv_filter")
    f_search = c_f2.text_input("Rechercher (Client ou N\u00b0 Facture)", placeholder="Ex: Carthage ou FAC-2026...", key="adm_inv_search").strip().lower()
    f_sort = c_f3.selectbox("Trier par", ["Plus r\u00e9centes", "Montant d\u00e9croissant", "Plus anciennes"], key="adm_inv_sort")

    where_sql = "WHERE COALESCE(is_archived, 0) = 0"
    if "Impay" in f_stat:
        where_sql += " AND status != 'PAID'"
    elif "Sold" in f_stat:
        where_sql += " AND status = 'PAID'"
    elif "Archiv" in f_stat:
        where_sql = "WHERE COALESCE(is_archived, 0) = 1"

    order_sql = "ORDER BY CASE WHEN status='PAID' THEN 1 ELSE 0 END, id DESC"
    if "Montant" in f_sort:
        order_sql = "ORDER BY amount_tnd DESC, id DESC"
    elif "anciennes" in f_sort:
        order_sql = "ORDER BY id ASC"

    invs = [dict(r) for r in conn.execute(f"SELECT * FROM org_invoices {where_sql} {order_sql}").fetchall()]
    if f_search:
        invs = [x for x in invs if f_search in str(x.get("org_name","")).lower() or f_search in str(x.get("invoice_ref","")).lower()]

    if not invs:
        st.info("Aucune facture correspondante dans cette vue.")
    for inv in invs:
        is_paid = inv["status"] == "PAID"
        is_arch = int(inv.get("is_archived") or 0) == 1
        c1, c2, c3 = st.columns([4, 1.2, 1.1])
        lbl = "\U0001f7e2 SOLD\u00c9E" if is_paid else f"\U0001f534 IMPAY\u00c9E ({inv['status']})"
        nt = f" | Justif : `{inv['receipt_note']}`" if inv.get("receipt_note") else ""
        c1.markdown(f"**{inv['invoice_ref']}** ({inv['created_at'][:10]}) \u2014 **{inv['org_name']}** | `{inv['old_seats']} \u2192 {inv['new_seats']} postes` | **`{float(inv['amount_tnd']):,.3f} DT`** | {lbl}{nt}")
        if not is_paid and c2.button("\u2705 Valider", type="primary", key=f"adm_pay_{inv['id']}"):
            conn.execute("UPDATE org_invoices SET status='PAID', paid_at=? WHERE id=?", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), inv["id"]))
            conn.commit()
            st.rerun()
        if not is_arch:
            if c3.button("\U0001f4e6 Archiver", key=f"adm_arch_{inv['id']}"):
                conn.execute("UPDATE org_invoices SET is_archived=1 WHERE id=?", (inv["id"],))
                conn.commit()
                st.rerun()
        else:
            if c3.button("\u21a9\ufe0f Restaurer", key=f"adm_unarch_{inv['id']}"):
                conn.execute("UPDATE org_invoices SET is_archived=0 WHERE id=?", (inv["id"],))
                conn.commit()
                st.rerun()
    conn.close()
