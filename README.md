# WUDC Ottawa 2027 Backtab

A Streamlit dashboard that refreshes the public WUDC Ottawa 2027 Calicotab standings.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy online (Streamlit Community Cloud)

1. Create a GitHub repository and upload `app.py`, `requirements.txt`, and this README.
2. Sign in to Streamlit Community Cloud.
3. Create an app from that repository, selecting `app.py` as the entry point.
4. Share the generated public app URL.

## Data behaviour

- Reads the official public Calicotab current standings page.
- Refreshes cached data every 120 seconds.
- Does not infer silent-round results.
- Defaults: Open 48, ESL 16, EFL 8.
- If category eligibility is not exposed in the standings table, upload a CSV with columns `Team,ESL,EFL`.

This is an independent tracker, not an official WUDC product. Always treat Calicotab and the official break announcement as authoritative.
