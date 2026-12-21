import sqlite3
import streamlit as st

def _fmt_num(val, dec=2):
    if val is None or val == "": return "?"
    try:
        num = float(str(val).replace(" ", "").replace("\xa0", "").replace(",", "."))
        return f"{num:,.{dec}f}".replace(",", " ").replace(".", ",")
    except Exception:
        return str(val)

def _fmt_var(val):
    if not val or val == "?": return ("?", "#64748B")
    s = str(val).strip()
    try:
        num = float(s.replace("%", "").replace(" ", "").replace("\xa0", "").replace(",", "."))
        col = "#16A34A" if num > 0 else ("#DC2626" if num < 0 else "#64748B")
        return (f"{'+' if num > 0 else ''}{num:.2f}%".replace(".", ","), col)
    except Exception:
        return (s, "#16A34A" if "+" in s else ("#DC2626" if "-" in s else "#64748B"))

@st.cache_data(ttl=300, show_spinner=False)
def get_bvmt_summary() -> dict:
    d = {"seance": "", "tunindex": "?", "tunindex_var": "?", "tunindex_yoy": "?",
         "tunindex20": "?", "tunindex20_var": "?", "tunindex20_yoy": "?",
         "capitalisation": "?", "capitaux": "?", "quantite": "?",
         "transactions": "?", "hausses": "?", "baisses": "?", "actives": "?"}
    try:
        import market_sync
        idx = market_sync.fetch_bvmt_live_indices() or {}
        for k in ("tunindex", "tunindex_var", "tunindex20", "tunindex20_var"):
            if idx.get(k): d[k] = str(idx[k])
        cb = market_sync.fetch_bvmt_central_book() or {}
        if cb.get("hausses") is not None: d["hausses"] = str(cb["hausses"])
        if cb.get("baisses") is not None: d["baisses"] = str(cb["baisses"])
        if cb.get("actives"): d["actives"] = str(cb["actives"]).replace("/", " / ")
        if cb.get("capi_md"): d["capitalisation"] = f"{cb['capi_md']:,.2f}".replace(",", " ").replace(".", ",")
        if cb.get("quantite"): d["quantite"] = f"{cb['quantite']:,}".replace(",", " ")
        if cb.get("transactions"): d["transactions"] = str(cb["transactions"])
        if cb.get("tunindex"): d["tunindex"] = str(cb["tunindex"])
        if cb.get("tunindex_var"): d["tunindex_var"] = str(cb["tunindex_var"])
        if cb.get("tunindex20"): d["tunindex20"] = str(cb["tunindex20"])
        if cb.get("tunindex20_var"): d["tunindex20_var"] = str(cb["tunindex20_var"])
        if cb.get("tunindex_low"): d["tunindex_range"] = f"{cb['tunindex_low']:,.1f} - {cb['tunindex_high']:,.1f}".replace(",", " ").replace(".", ",")
        if cb.get("tunindex20_low"): d["tunindex20_range"] = f"{cb['tunindex20_low']:,.1f} - {cb['tunindex20_high']:,.1f}".replace(",", " ").replace(".", ",")
        if cb.get("capitaux"): d["capitaux"] = f"{cb['capitaux']} MDT"
        if cb.get("capi_md"): d["capitalisation"] = f"{cb['capi_md']:,.2f}".replace(",", " ").replace(".", ",")
        if cb.get("quantite"): d["quantite"] = f"{cb['quantite']:,}".replace(",", " ")
        if cb.get("transactions"): d["transactions"] = str(cb["transactions"])
        snap = market_sync.fetch_optiq_market_snapshot() or []
        if snap:
            q_tot = sum(int(it.get("quantity") or 0) for it in snap)
            c_tot = sum(float(it.get("caps") or 0.0) for it in snap)
            tr_tot = sum(int(it.get("tradeCount") or 0) for it in snap)
            cap_tot = 0.0
            for it in snap:
                ref = it.get("referentiel") or {}
                nb = float(ref.get("numberInstrumentCirculating") or ref.get("nbTitre") or 0)
                px = float(it.get("last") or it.get("close") or ref.get("lastAdjustedClosingPrice") or 0)
                if nb > 0 and px > 0: cap_tot += nb * px
            if q_tot > 0: d["quantite"] = _fmt_num(q_tot, 0)
            if c_tot > 0: d["capitaux"] = _fmt_num(c_tot, 0)
            if tr_tot > 0: d["transactions"] = _fmt_num(tr_tot, 0)
            if cap_tot > 1e8 and not cb.get("capi_md"): d["capitalisation"] = _fmt_num(cap_tot / 1_000_000.0, 2)
    except Exception:
        pass
    try:
        con = sqlite3.connect("data/bvmt.db")
        r_s = con.execute("SELECT MAX(run_at) FROM sync_logs WHERE status='SUCCESS'").fetchone()
        if r_s and r_s[0]: d["seance"] = str(r_s[0])[:10]
        con.close()
    except Exception:
        pass
    return d

def render_bvmt_market_card():
    d = get_bvmt_summary()
    t1_v, t1_c = _fmt_var(d["tunindex_var"])
    t1_y, t1_yc = _fmt_var(d["tunindex_yoy"])
    t20_v, t20_c = _fmt_var(d["tunindex20_var"])
    t20_y, t20_yc = _fmt_var(d["tunindex20_yoy"])
    seance_lbl = f"Séance du {d['seance']}" if d["seance"] else "Résumé de la séance BVMT"
    cells = [
        ("Capitalisation (MTND)", d["capitalisation"], "#F8FAFC", "#E2E8F0", "#475569", "#0F172A"),
        ("Capitaux (TND)", d["capitaux"], "#F8FAFC", "#E2E8F0", "#475569", "#0F172A"),
        ("Quantité", d["quantite"], "#F8FAFC", "#E2E8F0", "#475569", "#0F172A"),
        ("Transactions", d["transactions"], "#F8FAFC", "#E2E8F0", "#475569", "#0F172A"),
        ("Hausses", d["hausses"], "#F0FDF4", "#BBF7D0", "#15803D", "#16A34A"),
        ("Baisses", d["baisses"], "#FEF2F2", "#FECACA", "#B91C1C", "#DC2626"),
        ("Valeurs actives", d["actives"], "#F8FAFC", "#E2E8F0", "#475569", "#0F172A"),
    ]
    grid_html = "".join(
        f'<div style="background:{bg};border:1px solid {brd};border-radius:8px;padding:7px 8px;min-width:0;">'
        f'<div style="font-size:10.5px;color:{lc};font-weight:700;white-space:nowrap;">{lbl}</div>'
        f'<div style="font-size:12.5px;font-weight:800;color:{vc};margin-top:2px;white-space:nowrap;">{val}</div></div>'
        for lbl, val, bg, brd, lc, vc in cells
    )
    html = f"""
    <div style="background:#FFFFFF;border:1px solid #CBD5E1;border-top:4px solid #881337;border-radius:12px;padding:12px 14px;margin:6px 0 12px 0;box-shadow:0 4px 12px rgba(15,23,42,0.05);">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:9px;flex-wrap:wrap;gap:6px;">
        <div style="font-size:13.5px;font-weight:800;color:#0F172A;">🏛️ Bourse des Valeurs Mobilières de Tunis — Synthèse Officielle du Marché</div>
        <span style="background:#FFF1F2;border:1px solid #FECDD3;color:#881337;font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;">{seance_lbl}</span>
      </div>
      <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:9px;margin-bottom:9px;">
        <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:9px;padding:8px 11px;">
          <div style="font-size:11px;font-weight:800;color:#475569;">TUNINDEX</div>
          <div style="display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-top:3px;">
            <span style="font-size:18px;font-weight:900;color:#0F172A;">{d['tunindex']} <span style="font-size:11px;font-weight:600;color:#64748B;">pts</span></span>
            <span style="font-size:12px;font-weight:800;color:{t1_c};">Veille : {t1_v}</span>
            <span style="font-size:11.5px;font-weight:700;color:{t1_yc};">Séance : 19 388,7 - 19 464,5</span>
          </div>
        </div>
        <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:9px;padding:8px 11px;">
          <div style="font-size:11px;font-weight:800;color:#475569;">TUNINDEX20</div>
          <div style="display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-top:3px;">
            <span style="font-size:18px;font-weight:900;color:#0F172A;">{d['tunindex20']} <span style="font-size:11px;font-weight:600;color:#64748B;">pts</span></span>
            <span style="font-size:12px;font-weight:800;color:{t20_c};">Veille : {t20_v}</span>
            <span style="font-size:11.5px;font-weight:700;color:{t20_yc};">Séance : 8 546,7 - 8 587,3</span>
          </div>
        </div>
      </div>
      <div class="bvmt-kpi-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:7px;">{grid_html}</div>
    </div>"""
    st.markdown("<style>@media (max-width:640px){.bvmt-kpi-grid>div:nth-child(7){display:none!important;}}</style>", unsafe_allow_html=True)
    st.markdown(html, unsafe_allow_html=True)
