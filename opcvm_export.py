from compliance_footer import append_pedagogical_sheet_row as _append_ped_row
import io, pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

def _map_groupe_3(row) -> str:
    if int(row.get("cea_eligible") or 0) == 1:
        return "CEA"
    cat = str(row.get("Cat\u00e9gorie CMF") or "").lower()
    if "mixte" in cat:
        return "Mixte"
    return "Libre"

def _style_and_autofit(ws, df: pd.DataFrame):
    hdr_fill = PatternFill(start_color="0F2942", end_color="0F2942", fill_type="solid")
    hdr_font = Font(color="FFFFFF", bold=True, size=10)
    ws.freeze_panes = "A2"
    if not df.empty:
        ws.auto_filter.ref = ws.dimensions
    for c_idx, col_name in enumerate(df.columns, 1):
        cell = ws.cell(row=1, column=c_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        max_len = len(str(col_name))
        for val in df[col_name].dropna().astype(str):
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max(max_len + 5, 13), 46)
    for r_idx in range(2, len(df) + 2):
        for c_idx, col_name in enumerate(df.columns, 1):
            cell = ws.cell(row=r_idx, column=c_idx)
            if "VL" in col_name:
                cell.number_format = "#,##0.000"
            elif "Perf" in col_name:
                cell.number_format = '+0.00"%";-0.00"%";0.00"%"'

def build_opcvm_excel(df_all: pd.DataFrame, sim_df: pd.DataFrame = None) -> bytes:
    d = df_all.copy()
    d["R\u00e9gime (CEA / Mixte / Libre)"] = d.apply(_map_groupe_3, axis=1) if not d.empty else pd.Series(dtype=str)
    cols = ["R\u00e9gime (CEA / Mixte / Libre)", "ISIN", "Fonds", "Gestionnaire", "Cat\u00e9gorie CMF", "VL (TND)", "Perf 1 an %", "Perf 3 ans %", "MAJ"]
    d = d[[c for c in cols if c in d.columns]]
    if 'Perf 1 an %' in d.columns:
        d = d.sort_values('Perf 1 an %', ascending=False, na_position='last')
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        sheets = [
            ("Tous_OPCVM", d),
            ("CEA", d[d["R\u00e9gime (CEA / Mixte / Libre)"] == "CEA"]),
            ("Mixte", d[d["R\u00e9gime (CEA / Mixte / Libre)"] == "Mixte"]),
            ("Libre", d[d["R\u00e9gime (CEA / Mixte / Libre)"] == "Libre"]),
        ]
        if sim_df is not None and not sim_df.empty:
            sheets.append(("Simulation_CEA_2026", sim_df))
        for sname, sdf in sheets:
            sdf.to_excel(writer, sheet_name=sname, index=False)
            _style_and_autofit(writer.sheets[sname], sdf)
    return buf.getvalue()
