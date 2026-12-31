import streamlit as st
import pandas as pd
import requests
from io import StringIO
from datetime import datetime, timezone
import re

BASE = "https://wudc2027.calicotab.com/open/"
STANDINGS_URL = BASE + "tab/current-standings/"
ROUND_URL = BASE + "results/round/{}/"
HEADERS = {"User-Agent": "WUDC-Ottawa-Backtab/1.0 (personal research dashboard)"}

st.set_page_config(page_title="WUDC Ottawa 2027 Backtab", page_icon="🏆", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.5rem; max-width: 1500px;}
[data-testid="stMetric"] {background: rgba(120,120,120,.08); padding: 12px 16px; border-radius: 12px;}
.small-muted {color: #888; font-size: .88rem;}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=120, show_spinner=False)
def fetch_standings():
    r = requests.get(STANDINGS_URL, headers=HEADERS, timeout=25)
    r.raise_for_status()
    tables = pd.read_html(StringIO(r.text))
    if not tables:
        raise ValueError("No standings table was found in the official page.")
    # Choose the largest table, usually the team standings table.
    df = max(tables, key=lambda x: x.shape[0] * max(1, x.shape[1])).copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df, r.url, r.headers.get("Last-Modified")

@st.cache_data(ttl=300, show_spinner=False)
def fetch_round(round_no):
    r = requests.get(ROUND_URL.format(round_no), headers=HEADERS, timeout=25)
    r.raise_for_status()
    try:
        tables = pd.read_html(StringIO(r.text))
    except ValueError:
        tables = []
    return tables

def norm(s):
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())

def find_col(df, terms):
    for c in df.columns:
        n = norm(c)
        if any(t in n for t in terms):
            return c
    return None

def numeric(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "", regex=False), errors="coerce")

def prep(df):
    out = df.copy()
    rank_col = find_col(out, ["rank", "position", "place"])
    points_col = find_col(out, ["teampoints", "points", "totalpoints"])
    name_col = find_col(out, ["team", "name", "institution"])
    if name_col:
        out = out.rename(columns={name_col: "Team"})
    if points_col:
        out = out.rename(columns={points_col: "Team Points"})
        out["Team Points"] = numeric(out["Team Points"])
    if rank_col:
        out = out.rename(columns={rank_col: "Official Rank"})
    else:
        out.insert(0, "Official Rank", range(1, len(out) + 1))
    return out

st.title("🏆 WUDC Ottawa 2027 — Open / ESL / EFL Backtab")
st.caption("Independent tracker using public Calicotab data. Silent-round results are never estimated as confirmed results.")

with st.sidebar:
    st.header("Controls")
    refresh = st.button("↻ Refresh official standings", use_container_width=True)
    auto = st.toggle("Auto-refresh every 2 minutes", value=True)
    category = st.selectbox("Break category", ["Open", "ESL", "EFL"])
    st.divider()
    st.markdown("**Break sizes configured**")
    open_size = st.number_input("Open break", min_value=1, max_value=200, value=48)
    esl_size = st.number_input("ESL break", min_value=1, max_value=100, value=16)
    efl_size = st.number_input("EFL break", min_value=1, max_value=100, value=8)
    st.caption("Change these if the tournament publishes a different category size.")

if refresh:
    st.cache_data.clear()

if auto:
    st.markdown('<meta http-equiv="refresh" content="120">', unsafe_allow_html=True)

try:
    with st.spinner("Fetching the official Calicotab standings…"):
        raw, source_url, last_modified = fetch_standings()
    df = prep(raw)
    fetched_at = datetime.now(timezone.utc).astimezone().strftime("%d %b %Y, %H:%M:%S %Z")
except Exception as e:
    st.error("Could not fetch the live Calicotab standings.")
    st.exception(e)
    st.markdown(f"[Open the official standings]({STANDINGS_URL})")
    st.stop()

# A supplementary CSV can map team names to category eligibility when the public
# standings table does not expose the eligibility field.
with st.sidebar:
    st.divider()
    st.markdown("**Optional category eligibility file**")
    st.caption("CSV columns: Team, ESL, EFL. Values should be true/false or yes/no.")
    eligibility_file = st.file_uploader("Upload eligibility CSV", type=["csv"], key="eligibility")

if eligibility_file is not None:
    try:
        elig = pd.read_csv(eligibility_file)
        if "Team" in elig.columns:
            df = df.merge(elig, on="Team", how="left", suffixes=("", "_elig"))
    except Exception as e:
        st.sidebar.error(f"Eligibility CSV could not be read: {e}")

# Find the category eligibility field if it is exposed by Calicotab or uploaded.
def truthy(v):
    return str(v).strip().lower() in {"1", "true", "yes", "y", "eligible", "✓"}

if category == "ESL":
    cat_col = find_col(df, ["esl"])
    if cat_col:
        df = df[df[cat_col].map(truthy)]
    else:
        st.warning("ESL eligibility is not exposed in the current standings table. Upload the optional eligibility CSV to calculate this category accurately.")
        st.stop()
    cutoff = int(esl_size)
elif category == "EFL":
    cat_col = find_col(df, ["efl"])
    if cat_col:
        df = df[df[cat_col].map(truthy)]
    else:
        st.warning("EFL eligibility is not exposed in the current standings table. Upload the optional eligibility CSV to calculate this category accurately.")
        st.stop()
    cutoff = int(efl_size)
else:
    cutoff = int(open_size)

df = df.reset_index(drop=True)
# Preserve official order. The current-standings page states that it is sorted by
# team points and then alphabetically, and excludes silent/current round results.
if "Official Rank" not in df:
    df.insert(0, "Official Rank", range(1, len(df) + 1))

# Re-rank the selected eligible subset while preserving source order.
df.insert(0, "Tracker Rank", range(1, len(df) + 1))
break_line = df.iloc[cutoff - 1] if len(df) >= cutoff else None

m1, m2, m3, m4 = st.columns(4)
m1.metric("Teams in category", f"{len(df):,}")
m2.metric("Rounds with public results", "6 / 9")
m3.metric(f"{category} break size", str(cutoff))
m4.metric("Current break line", str(break_line["Team"]) if break_line is not None and "Team" in df.columns else "Not available")

st.caption(f"Last fetched: {fetched_at} · Source: [Official Calicotab standings]({source_url})")
if last_modified:
    st.caption(f"Source Last-Modified header: {last_modified}")

tab1, tab2, tab3, tab4 = st.tabs(["Standings & break", "Cutoff watch", "Round results", "Data & methodology"])

with tab1:
    st.subheader(f"{category} standings after publicly released rounds")
    search = st.text_input("Find a team or institution", placeholder="Type a team name…")
    view = df.copy()
    if search:
        view = view[view.astype(str).apply(lambda row: row.str.contains(search, case=False, na=False)).any(axis=1)]
    # Highlight break line with a visible status column.
    view.insert(min(2, len(view.columns)), "Break status",
                ["IN BREAK" if r <= cutoff else "OUTSIDE" for r in view["Tracker Rank"]])
    st.dataframe(view, use_container_width=True, hide_index=True, height=650)
    st.download_button("Download current standings CSV", df.to_csv(index=False).encode("utf-8"),
                       file_name=f"wudc2027_{category.lower()}_standings.csv", mime="text/csv")

with tab2:
    st.subheader("The cutoff watch")
    if len(df) >= cutoff:
        start = max(0, cutoff - 6)
        end = min(len(df), cutoff + 6)
        watch = df.iloc[start:end].copy()
        watch["Break status"] = ["IN BREAK" if x <= cutoff else "OUTSIDE" for x in watch["Tracker Rank"]]
        st.dataframe(watch, use_container_width=True, hide_index=True)
        st.info("This is the official public order, not a probability forecast. Silent-round results remain unknown until released.")
    else:
        st.warning("Not enough eligible teams are available to calculate the cutoff.")

with tab3:
    st.subheader("Public round results")
    round_no = st.selectbox("Select round", [1, 2, 3, 4, 5, 6, 7, 8, 9], index=5)
    if round_no >= 7:
        st.warning("Rounds 7–9 are designated silent. This tracker will not display or infer unpublished results.")
    else:
        try:
            tables = fetch_round(round_no)
            if tables:
                for i, t in enumerate(tables):
                    st.markdown(f"**Results table {i+1}**")
                    st.dataframe(t, use_container_width=True, hide_index=True)
            else:
                st.info("No tabular results were found on this round page.")
            st.markdown(f"[Open Round {round_no} on Calicotab]({ROUND_URL.format(round_no)})")
        except Exception as e:
            st.error(f"Could not retrieve Round {round_no}: {e}")

with tab4:
    st.subheader("Data source and limitations")
    st.markdown(f"""
- Primary source: [Calicotab current team standings]({STANDINGS_URL}).
- The official page states that standings are sorted by team points, then alphabetically.
- The official page also states that silent-round results and the current round are excluded.
- The tracker refreshes the public standings every 120 seconds when auto-refresh is enabled.
- The tracker does not invent results for Rounds 7, 8 or 9.
- Open break size defaults to 48. ESL defaults to 16 and EFL to 8; these are configurable.
- ESL/EFL calculations require category eligibility to be present in the standings data or supplied through the optional CSV.
""")
    st.markdown("**Expected eligibility CSV format**")
    st.code("Team,ESL,EFL\nTeam A,yes,no\nTeam B,no,yes", language="csv")
    st.markdown("[Tabbycat API documentation](https://wudc2027.calicotab.com/api/schema/redoc/)")

st.divider()
st.caption("Unofficial independent analysis tool. Calicotab remains the authoritative source for tournament results and break announcements.")
