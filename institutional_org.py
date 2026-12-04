# -*- coding: utf-8 -*-
import sqlite3
import hashlib
import secrets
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
        breakdown.append({
            "palier": t,
            "plage": f"{(t-1)*5 + 1} a {t*5} postes",
            "remise_pct": round(discount_pct * 100, 1),
            "prix_unitaire": unit_price,
            "sous_total": tier_cost,
        })
    full_price_no_discount = round(seats_norm * base_seat_price, 3)
    total_discount = round(full_price_no_discount - seats_total, 3)
    total_monthly = round(seats_total + platform_fee, 3)
    return {
        "seats": seats_norm,
        "tiers": num_tiers,
        "base_seat_price": base_seat_price,
        "platform_fee": platform_fee,
        "seats_total": round(seats_total, 3),
        "total_discount": total_discount,
        "total_monthly": total_monthly,
        "avg_seat_effective": round(seats_total / seats_norm, 3),
        "breakdown": breakdown,
    }


def _hash_password_secure(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def ensure_org_initialized(db_path: str, user_id: int, default_org_name: str = "Espace Institutionnel") -> dict:
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        conn.close()
        return {}
    ud = dict(row)
    org_id = ud.get("org_id")
    if not org_id:
        org_id = f"ORG-{user_id}-{secrets.token_hex(3).upper()}"
        org_name = ud.get("org_name") or ud.get("company") or ud.get("full_name") or default_org_name
        conn.execute(
            "UPDATE users SET org_id = ?, org_name = ?, org_role = 'owner', max_seats = COALESCE(max_seats, 5), seat_tier = COALESCE(seat_tier, 1) WHERE id = ?",
            (org_id, org_name, user_id),
        )
        now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO institutional_portfolios (org_id, owner_user_id, portfolio_name, strategy_type, cash_balance, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            (org_id, user_id, "Portefeuille Principal (Actions BVMT)", "Mandat Actions BVMT", 100000.0, now_s),
        )
        conn.commit()
        ud.update({"org_id": org_id, "org_name": org_name, "org_role": "owner", "max_seats": ud.get("max_seats") or 5})
    conn.close()
    return ud


def render_institutional_workspace(db_path: str, user_id: int):
    org_user = ensure_org_initialized(db_path, user_id)
    if not org_user:
        st.error("Utilisateur introuvable.")
        return
    org_id = org_user["org_id"]
    org_name = org_user.get("org_name") or "Organisation"
    org_role = org_user.get("org_role") or "owner"
    max_seats = int(org_user.get("max_seats") or 5)

    st.markdown(f"### ??? Espace Institutionnel ? **{org_name}** (`{org_id}`)")
    tab_port, tab_seats, tab_pricing = st.tabs([
        "?? Multi-Portefeuilles",
        f"?? Gestion des Postes ({max_seats} max)",
        "?? Simulateur Paliers (5 postes)"
    ])

    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row

    with tab_port:
        ports = [dict(r) for r in conn.execute(
            "SELECT * FROM institutional_portfolios WHERE org_id = ? AND is_active = 1 ORDER BY id ASC",
            (org_id,)
        ).fetchall()]
        st.caption(f"**{len(ports)} portefeuille(s) actif(s)** rattach?s ? `{org_name}`.")
        for p in ports:
            st.markdown(f"- **{p['portfolio_name']}** | `{p['strategy_type']}` | Liquidit?s : **`{float(p['cash_balance']):,.3f} DT`**")
        with st.expander("? Cr?er un nouveau portefeuille / mandat"):
            p_name = st.text_input("Nom du portefeuille", key="inst_pname")
            p_strat = st.selectbox("Type de mandat", ["Mandat Actions BVMT", "Portefeuille UCITS (Plafond 10%)", "Tr?sorerie & OPCVM", "Arbitrage & Liquidit?"], key="inst_pstrat")
            p_cash = st.number_input("Dotation initiale virtuelle (DT)", min_value=1000.0, value=100000.0, step=5000.0, key="inst_pcash")
            if st.button("Cr?er ce portefeuille", type="primary", key="btn_create_inst_port"):
                if p_name.strip():
                    conn.execute(
                        "INSERT INTO institutional_portfolios (org_id, owner_user_id, portfolio_name, strategy_type, cash_balance, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                        (org_id, user_id, p_name.strip(), p_strat, float(p_cash), datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    )
                    conn.commit()
                    st.success(f"Portefeuille **{p_name.strip()}** cr?? !")
                    st.rerun()

    with tab_seats:
        members = [dict(r) for r in conn.execute(
            "SELECT id, email, full_name, org_role FROM users WHERE org_id = ? ORDER BY id ASC",
            (org_id,)
        ).fetchall()]
        st.info(f"**Occupation des licences :** `{len(members)} / {max_seats}` postes utilis?s (Palier {max_seats // 5}).")
        for m in members:
            badge_r = "?? Administrateur" if m.get("org_role") == "owner" else "?? Collaborateur"
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{m.get('full_name') or m['email']}** (`{m['email']}`) ? {badge_r}")
            if org_role == "owner" and m["id"] != user_id:
                if c2.button("R?voquer", key=f"rev_seat_{m['id']}"):
                    conn.execute("UPDATE users SET org_id = NULL, is_active = 0 WHERE id = ?", (m["id"],))
                    conn.commit()
                    st.rerun()

        if org_role == "owner" and len(members) < max_seats:
            with st.expander("? Ajouter un poste collaborateur"):
                m_name = st.text_input("Nom & Pr?nom", key="inst_mname")
                m_email = st.text_input("Email professionnel", key="inst_memail")
                m_pass = st.text_input("Mot de passe provisoire (min. 8 car.)", type="password", key="inst_mpass")
                if st.button("Activer ce poste", type="primary", key="btn_add_seat"):
                    if len(m_pass) >= 8 and "@" in m_email:
                        exists = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?", (m_email.strip().lower(),)).fetchone()
                        if not exists:
                            import auth_manager as _am
                            _ok_c, _msg_c = _am.create_user(username=m_email.strip().lower(), password=m_pass, full_name=m_name.strip() or m_email.strip(), role="institutionnel")
                            if not _ok_c:
                                st.error(_msg_c)
                                st.stop()
                            conn.execute(
                                "UPDATE users SET email=?, role='institutionnel', is_active=1, subscription_end='2027-12-31', org_id=?, org_name=?, org_role='member', max_seats=? WHERE LOWER(username)=?",
                                (m_email.strip().lower(), org_id, org_name, max_seats, m_email.strip().lower())
                            )
                            conn.commit()
                            st.success(f"Poste cr?? pour **{m_email.strip()}** !")
                            st.rerun()
                        else:
                            st.error("Email d?j? existant.")
                    else:
                        st.error("Email invalide ou mot de passe < 8 caract?res.")

    with tab_pricing:
        opts = [5, 10, 15, 20, 25, 30, 35, 40, 50]
        target_seats = st.select_slider("Nombre de postes requis (paliers de 5)", options=opts, value=max_seats if max_seats in opts else 5, key="slider_inst_seats")
        quote = calculate_institutional_tier_pricing(target_seats)
        col_a, col_b, col_c = st.columns(3)
        col_a.metric("Total Mensuel TTC", f"{quote['total_monthly']:.3f} DT", f"-{quote['total_discount']:.3f} DT remise")
        col_b.metric("Co?t moyen / poste", f"{quote['avg_seat_effective']:.3f} DT", "Base 20.000 DT")
        col_c.metric("Socle API & Multi-Portefeuilles", f"{quote['platform_fee']:.3f} DT", "Inclus")
        for b in quote["breakdown"]:
            st.markdown(f"- **Palier {b['palier']}** ({b['plage']}) : `{b['prix_unitaire']:.3f} DT/poste` (remise `{b['remise_pct']:.0f}%`) ? **`{b['sous_total']:.3f} DT`**")

    conn.close()
