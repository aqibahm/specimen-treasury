# Treasury Integration Workbench

A working reference implementation of the integration layer behind a Kyriba-style treasury management
system, built for a fictional multi-entity Saudi EPC group, **Specimen Group**.

It demonstrates, end to end and with tests:

| Area | What is implemented |
|---|---|
| Bank statements | MT940 and camt.053 writers and parsers into one canonical model; balance, sequence, currency and account-master checks; BTC- and narrative-based categorisation |
| Cash position | Prior-day position by account/entity in SAR, minimum balances, trapped cash, sweep and funding proposals, same-day book transfers |
| Payment factory | ERP payment run validation (IBAN mod-97, BIC, CBPR+ structured address, duplicates, cut-offs, KSA Fri–Sat and currency calendars, funds), fuzzy sanctions screening, explainable fraud scoring, tiered approvals with segregation of duties |
| Bank formats | pain.001.001.09 and .001.03 generation with a structural lint, MT101 for legacy channels, a bank simulator returning pain.002 (ACSP / ACCP / RJCT with AC01, AC04, AM04, DU01, FF01) |
| Reconciliation | Rule cascade: EndToEndId → reference + amount → amount + date + counterparty → one-to-many → auto-post; exception queue with suggestions; balanced GL interface file |
| Liquidity & risk | 13-week direct forecast with stress sliders and accuracy tracking; interest-rate-parity forwards, hedge coverage vs policy, MtM, unconfirmed-deal control |
| Governance | Control matrix, access matrix, audit trail, interface catalogue and requirements traceability to tests |

> All entities, banks, BICs, people and amounts are invented. IBANs carry valid check digits but
> arbitrary bank codes. Market data is illustrative. The watch-list is fictional, not a sanctions list.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Tests

```bash
pip install pytest
pytest -q
```

## Deploy on Streamlit Community Cloud

1. Push this folder to a new GitHub repository (public or private).
2. Go to share.streamlit.io → **Create app** → choose the repository, branch `main`, main file `app.py`.
3. Deploy. `requirements.txt` and `.streamlit/config.toml` are picked up automatically.

## Project layout

```
app.py                 Streamlit entry point and navigation
views/                 One file per page
twb/                   Core library (no Streamlit dependency)
  models.py            Canonical data model
  refdata.py           Entities, banks, accounts, flow codes, users, approval matrix, policy
  iban.py, bizcal.py   Identifier validation; business-day calendars, cut-offs, value dates
  mt940.py, camt053.py Statement formats
  pain001.py, mt101.py Payment formats and lint
  banksim.py           Bank simulator (pain.002, executed debits)
  controls.py          Validation, screening, risk scoring, approvals and SoD
  recon.py             Categorisation and reconciliation cascade
  accounting.py        GL journals
  cashpos.py           Cash position and proposals
  forecast.py, fx.py   Forecasting and FX risk
  engine.py            Orchestration of the day
  synth.py             Deterministic synthetic scenario with planted issues
tests/                 Pytest suite
```

## Scope notes

This is a demonstration of design and integration logic, not production software. A production
implementation would validate against official ISO 20022 XSDs and each bank's implementation guide,
use bank-published calendars and a licensed screening service, persist data, and integrate through
the client's middleware and identity provider.

## White paper

`docs/Treasury_Integration_Workbench_White_Paper.pdf` documents the design and is also readable inside the app (**White paper** page, with download). Its LaTeX source is in
`docs/paper/` (compile with `latexmk -xelatex twb_whitepaper.tex`; fonts are included under the SIL Open
Font License).

## Design

The interface uses the white paper's typography: Libertinus Serif for headings and JetBrains Mono for message
formats, self-hosted from `static/fonts` (both under the SIL Open Font License, included alongside). Colours,
type sizes and fonts are set in `.streamlit/config.toml`; the stylesheet, page header, the treasury-day rail and
the architecture schematic live in `views/theme.py`.

## Hosting on Streamlit Community Cloud

Share the embed address (`https://<subdomain>.streamlit.app/?embed=true`), which hides Community Cloud's toolbar
(GitHub and Fork buttons). Visitors who open the plain address are moved to the embed view automatically by
`embed_redirect()` in `views/theme.py`; it never runs on localhost. To try it locally, start the app with
`TWB_EMBED_REDIRECT_TEST=1 streamlit run app.py`.
