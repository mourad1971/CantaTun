import sqlite3
_CACHE=None
def _load():
 global _CACHE
 if _CACHE is not None: return _CACHE
 m={}
 try:
  from bvmt_eod_updater import SYMBOLS
  for k,v in SYMBOLS.items():
   if isinstance(v,(tuple,list)) and v: m[str(k).strip().upper()]=str(v[0]).strip()
 except Exception: pass
 try:
  c=sqlite3.connect("data/bvmt.db")
  cols=[r[1] for r in c.execute("PRAGMA table_info(companies)")]
  tc=next((x for x in cols if x.lower() in ("ticker","symbol","code")),cols[0])
  nc=next((x for x in cols if x.lower() in ("name","nom","company_name","libelle","societe")),cols[1])
  for r in c.execute(f"SELECT {tc},{nc} FROM companies"):
   if r[0] and r[1]: m[str(r[0]).strip().upper()]=str(r[1]).strip()
  c.close()
 except Exception: pass
 _CACHE=m
 return m
def fmt_tk(tk):
 s=str(tk).strip(); u=s.upper(); nm=_load().get(u,"")
 return f"{s} — {nm}" if nm and nm.upper()!=u else s
def get_recap(tk):
 s=str(tk).strip(); u=s.upper(); nm=_load().get(u,""); sec=""; px=None; chg=None; dt=""
 try:
  from bvmt_eod_updater import SYMBOLS
  v=SYMBOLS.get(u)
  if isinstance(v,(tuple,list)) and len(v)>1: sec=str(v[1]).strip()
 except Exception: pass
 try:
  c=sqlite3.connect("data/bvmt.db")
  r=c.execute("SELECT COALESCE(NULLIF(TRIM(sector),''),'') FROM companies WHERE UPPER(ticker)=?",(u,)).fetchone()
  if r and r[0]: sec=str(r[0]).strip()
  rows=c.execute("SELECT date, close FROM prices WHERE UPPER(ticker)=? ORDER BY date DESC LIMIT 2",(u,)).fetchall()
  if rows:
   dt=str(rows[0][0]); px=float(rows[0][1])
   if len(rows)>1 and rows[1][1]: chg=((px-float(rows[1][1]))/float(rows[1][1]))*100.0
  c.close()
 except Exception: pass
 return {"ticker":s,"name":nm,"sector":sec,"price":px,"chg":chg,"date":dt}
def render_ticker_recap(tk):
 import streamlit as st
 d=get_recap(tk)
 title=f"{d['ticker']} — {d['name']}" if d['name'] and d['name'].upper()!=d['ticker'].upper() else d['ticker']
 sec_html=f"<span style='background:rgba(212,175,55,0.18);color:#F3D06B;border:1px solid rgba(212,175,55,0.45);padding:2px 9px;border-radius:999px;font-size:0.78rem;font-weight:700;'>Secteur : {d['sector']}</span>" if d['sector'] else ""
 px_html=""
 if d['price'] is not None:
  c_col="#4ADE80" if (d['chg'] or 0)>0 else ("#F87171" if (d['chg'] or 0)<0 else "#E2E8F0")
  c_str=f" ({d['chg']:+.2f}%)" if d['chg'] is not None else ""
  px_html=f"<div style='text-align:right;'><div style='font-size:1.05rem;font-weight:800;color:#FFFFFF;'>{d['price']:.3f} TND <span style='color:{c_col};font-size:0.88rem;'>{c_str}</span></div><div style='font-size:0.72rem;color:#94A3B8;'>Séance : {d['date']}</div></div>"
 st.markdown(f"<div style='background:linear-gradient(135deg,#0B192C 0%,#162E4D 100%);border-left:4px solid #D4AF37;border-radius:10px;padding:10px 16px;margin:6px 0 12px 0;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'><div><div style='color:#FFFFFF;font-size:1.05rem;font-weight:800;letter-spacing:0.2px;'>{title}</div><div style='margin-top:4px;'>{sec_html}</div></div>{px_html}</div>",unsafe_allow_html=True)
