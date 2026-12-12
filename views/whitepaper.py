from pathlib import Path

import streamlit as st

from views.common import header

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "docs" / "Treasury_Integration_Workbench_White_Paper.pdf"
PREVIEW = ROOT / "docs" / "paper" / "preview"

header("Technical white paper",
       "The design document behind this workbench: architecture, formats and mappings, payment controls, "
       "reconciliation, forecasting and FX, the control framework and requirements traceability to tests.")

c1, c2 = st.columns([3, 1])
c1.markdown("*A reference implementation of ERP–TMS–bank integration for a fictional multi-entity Saudi group.*  \n"
            "By Aqib Ahmed, December 2026. Twenty-two pages, typeset in LaTeX.")
c2.download_button("Download PDF", PDF.read_bytes(), file_name=PDF.name, mime="application/pdf",
                   type="primary", use_container_width=True)

with st.expander("Contents", expanded=False):
    st.markdown(
        "1. Introduction — purpose, scenario, AS-IS → TO-BE, requirements coverage\n"
        "2. Architecture — system context, canonical data model, static vs transactional data\n"
        "3. Bank statements — MT940 and camt.053, integrity checks, categorisation\n"
        "4. Cash position and liquidity structuring\n"
        "5. The payment factory — lifecycle, validation rules, calendars, screening, approvals and SoD\n"
        "6. ISO 20022 payment files and bank status — pain.001, lint, MT101, pain.002\n"
        "7. Reconciliation and accounting — rule cascade, one-to-many, GL interface\n"
        "8. Liquidity forecasting and FX risk\n"
        "9. Controls, testing and delivery\n"
        "10. Conclusion · Appendices: interface catalogue, running the demo")

viewer_ok = False
try:
    st.pdf(str(PDF), height=1000)
    viewer_ok = True
except Exception:  # noqa: BLE001 – viewer extra not installed: fall back to page images
    pass

if not viewer_ok:
    pages = sorted(PREVIEW.glob("page-*.jpg"))
    st.caption(f"{len(pages)} pages. Download the PDF for full-resolution typography.")
    for p in pages:
        st.image(str(p), use_container_width=True)
