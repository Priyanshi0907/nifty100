"""
08_reports.py
===============
Sprint 4 & 5 — Reports & Downloads Hub.

Provides access to:
1. Generated Platform Intelligence PDFs (Company Tearsheets, Sector PDFs, Portfolio Summary PDF)
2. Exported Excel Data Suites (Screener, Peer Comparisons, Cash Flow Intel, Valuation)
3. BSE Annual Report links with user-agent network checking.
"""

import sys
from pathlib import Path

import streamlit as st

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"
PROJECT_ROOT = Path(__file__).resolve().parents[3]

if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))

import db  # noqa: E402
from theme import render_hero_header  # noqa: E402

render_hero_header(
    title="Reports & Downloads Hub",
    subtitle="Access generated PDF tearsheets, sector benchmark reports, portfolio summaries, and BSE annual filings",
    icon="📄",
)

tab1, tab2 = st.tabs([
    "📥 Generated Platform Reports & Datasets",
    "🔗 BSE Annual Reports & Filings"
])

with tab1:
    st.subheader("1. Comprehensive Portfolio & Sector PDFs")
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("##### 📗 92-Page Portfolio Summary PDF")
        # Dummy matching selector for 100% vertical alignment symmetry
        st.selectbox("Select Scope", ["All 92 Companies (Full Portfolio)"], disabled=True, key="portfolio_scope_select")
        portfolio_pdf_path = PROJECT_ROOT / "reports" / "portfolio" / "portfolio_summary.pdf"
        if portfolio_pdf_path.exists():
            with open(portfolio_pdf_path, "rb") as f:
                pdf_bytes = f.read()
            st.download_button(
                "⬇️ Download Portfolio Summary (PDF)",
                data=pdf_bytes,
                file_name="portfolio_summary.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        else:
            st.warning("Portfolio Summary PDF not generated yet.")
        st.caption("Includes single-page summaries for all 92 Nifty 100 companies with trend indicators.")

    with col2:
        st.markdown("##### 🏭 Sector Benchmark PDF Reports")
        sector_dir = PROJECT_ROOT / "reports" / "sector"
        sector_pdfs = sorted(list(sector_dir.glob("*_report.pdf"))) if sector_dir.exists() else []
        if sector_pdfs:
            sector_names = [p.name.replace("_report.pdf", "") for p in sector_pdfs]
            chosen_sector = st.selectbox("Select Sector Report", sector_names, key="sector_report_select")
            chosen_pdf = sector_dir / f"{chosen_sector}_report.pdf"
            if chosen_pdf.exists():
                with open(chosen_pdf, "rb") as f:
                    sec_bytes = f.read()
                st.download_button(
                    f"⬇️ Download {chosen_sector} Sector Report (PDF)",
                    data=sec_bytes,
                    file_name=f"{chosen_sector}_report.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
        else:
            st.warning("Sector PDF reports not generated yet.")
        st.caption("Benchmarked peer KPIs, median tiles, and financial comparison matrices per sector.")

    st.divider()

    st.subheader("2. Company 2-Page Tearsheet PDFs")
    companies = db.get_companies()
    if not companies.empty:
        comp_options = [f"{row['id']} — {row['company_name']}" for _, row in companies.iterrows()]
        selected_comp_str = st.selectbox("Select Company for Tearsheet PDF", sorted(comp_options), key="tearsheet_comp_select")
        selected_ticker = selected_comp_str.split(" — ")[0]
        
        tearsheet_path = PROJECT_ROOT / "reports" / "tearsheets" / f"{selected_ticker}_tearsheet.pdf"
        if tearsheet_path.exists():
            with open(tearsheet_path, "rb") as f:
                ts_bytes = f.read()
            st.download_button(
                f"⬇️ Download {selected_ticker} 2-Page Tearsheet (PDF)",
                data=ts_bytes,
                file_name=f"{selected_ticker}_tearsheet.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        else:
            st.info(f"Tearsheet for {selected_ticker} is not available.")

    st.divider()

    st.subheader("3. Excel Analytics & Output Datasets")
    d_col1, d_col2, d_col3, d_col4 = st.columns(4)

    outputs = [
        ("Screener Output", PROJECT_ROOT / "output" / "screener_output.xlsx", "screener_output.xlsx", d_col1),
        ("Peer Comparison", PROJECT_ROOT / "output" / "peer_comparison.xlsx", "peer_comparison.xlsx", d_col2),
        ("Cash Flow Intel", PROJECT_ROOT / "output" / "cashflow_intelligence.xlsx", "cashflow_intelligence.xlsx", d_col3),
        ("Valuation Summary", PROJECT_ROOT / "output" / "valuation_summary.xlsx", "valuation_summary.xlsx", d_col4),
    ]

    for label, path, filename, col in outputs:
        with col:
            st.markdown(f"**{label}**")
            if path.exists():
                with open(path, "rb") as f:
                    b = f.read()
                st.download_button(
                    f"⬇️ Download {filename}",
                    data=b,
                    file_name=filename,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key=f"dl_{filename}"
                )
            else:
                st.caption("Not generated yet")

with tab2:
    st.subheader("BSE Annual Report Filings")
    query = st.text_input("Search by company name or ticker", placeholder="e.g. RELIANCE or Reliance")

    selected_ticker = None
    if query:
        matches = db.search_companies(query)
        if matches.empty:
            st.warning("Ticker not found — please try another query")
        else:
            options = [f"{row['id']} — {row['company_name']}" for _, row in matches.iterrows()]
            choice = st.selectbox("Select Matching Company", options, key="bse_comp_select")
            selected_ticker = choice.split(" — ")[0] if choice else None
    else:
        if not companies.empty:
            selected_ticker = companies.iloc[0]["id"]

    if selected_ticker:
        docs = db.get_documents(selected_ticker)
        if docs.empty:
            st.info("No annual report links recorded in database for this company.")
        else:
            st.markdown(f"##### **{len(docs)} Annual Report(s) for {selected_ticker}**")
            check_status = st.checkbox("Perform live HTTP link check (requires internet access)", value=False)

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }

            for _, row in docs.iterrows():
                year, url = row["year"], row["annual_report"]
                c1, c2, c3 = st.columns([1, 4, 2])
                c1.write(f"**FY {year}**")
                
                if url and isinstance(url, str) and url.strip().lower() not in ("null", "nan", ""):
                    clean_url = url.strip()
                    c2.markdown(f"🔗 [{clean_url}]({clean_url})")
                    
                    if check_status:
                        try:
                            import requests
                            resp = requests.head(clean_url, headers=headers, timeout=4, allow_redirects=True)
                            if resp.status_code != 200:
                                resp = requests.get(clean_url, headers=headers, timeout=4, stream=True)
                            ok = (resp.status_code == 200)
                        except Exception:
                            ok = False
                        
                        if ok:
                            c3.success("Available (200 OK)")
                        else:
                            c3.warning("Link Restricted / 403")
                    else:
                        c3.info("Recorded in DB")
                else:
                    c2.write("—")
                    c3.error("No Filing Link")
