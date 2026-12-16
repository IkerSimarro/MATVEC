"""Page styling: the CSS injected once at the top of the app."""


# ---------------------------------------------------------------------------
# CSS injection — dark scientific instrument theme
# ---------------------------------------------------------------------------
CSS = """
<style>
/* ── Global ── */
html, body, [class*="css"] {
    font-family: -apple-system, "Segoe UI", sans-serif;
    font-size: 14px;
}
.stApp {
    background-color: #0d1117;
    color: #c9d1d9;
}
/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: #161b22;
    border-right: 1px solid #21262d;
}
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span {
    color: #c9d1d9 !important;
}
/* ── Main content area ── */
.block-container {
    background-color: #0d1117;
    padding-top: 3.5rem !important;
}
/* ── Inputs ── */
input[type="number"], input[type="text"] {
    background-color: #161b22 !important;
    border: 1px solid #30363d !important;
    color: #c9d1d9 !important;
    border-radius: 4px !important;
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace !important;
}
input[type="number"]:focus, input[type="text"]:focus {
    border-color: #58a6ff !important;
    box-shadow: 0 0 0 2px rgba(88,166,255,0.15) !important;
}
.stNumberInput label, .stTextInput label, .stRadio label {
    color: #8b949e !important;
    font-size: 11px !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
}
/* ── Buttons (sharp corners) ── */
button[kind="primary"], button[kind="secondary"], .stButton > button {
    background-color: #161b22 !important;
    border: 1px solid #30363d !important;
    color: #c9d1d9 !important;
    border-radius: 3px !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    padding: 0.3rem 0.8rem !important;
    transition: border-color 0.15s, background-color 0.15s;
}
.stButton > button:hover {
    border-color: #58a6ff !important;
    background-color: #1f2937 !important;
    color: #58a6ff !important;
}
/* ── Selectbox ── */
.stSelectbox div[data-baseweb="select"] > div {
    background-color: #161b22 !important;
    border: 1px solid #30363d !important;
    border-radius: 4px !important;
    color: #c9d1d9 !important;
}
/* ── Metrics ── */
[data-testid="metric-container"] {
    background-color: #161b22;
    border: 1px solid #21262d;
    border-radius: 4px;
    padding: 0.75rem 1rem;
}
[data-testid="metric-container"] label {
    color: #8b949e !important;
    font-size: 11px !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace !important;
    font-size: 1.5rem !important;
    color: #58a6ff !important;
}
/* ── Tabs ── */
[data-testid="stTabs"] {
    background-color: #0d1117;
}
button[data-baseweb="tab"] {
    background-color: transparent !important;
    border-bottom: 2px solid transparent !important;
    color: #8b949e !important;
    font-size: 12px !important;
    text-transform: uppercase !important;
    letter-spacing: 0.06em !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #58a6ff !important;
    border-bottom: 2px solid #58a6ff !important;
}
/* ── Info / Warning / Error boxes ── */
.stAlert {
    border-radius: 3px !important;
    border-left-width: 3px !important;
}
/* ── Divider ── */
hr {
    border-color: #21262d !important;
    margin: 1rem 0 !important;
}
/* ── Expander ── */
details summary {
    color: #8b949e !important;
    font-size: 12px !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
}
/* ── Instrument card ── */
.instrument-card {
    background-color: #161b22;
    border: 1px solid #21262d;
    border-radius: 4px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.75rem;
}
.card-title {
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: #8b949e;
    margin-bottom: 0.4rem;
}
.card-primary-row {
    display: flex;
    align-items: baseline;
    gap: 0.4rem;
    margin-bottom: 0.6rem;
}
.card-value {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    font-size: 1.75rem;
    font-weight: 700;
    color: #58a6ff;
    line-height: 1;
}
.card-unit {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    font-size: 0.9rem;
    color: #8b949e;
}
.card-range {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    font-size: 0.75rem;
    color: #8b949e;
    margin-bottom: 0.5rem;
}
.card-row {
    font-size: 13px;
    color: #c9d1d9;
    margin: 0.2rem 0;
    display: flex;
    gap: 0.5rem;
}
.card-row-label {
    color: #8b949e;
    min-width: 10rem;
    font-size: 12px;
}
.card-row-value {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    font-size: 13px;
    color: #c9d1d9;
}
.card-badge {
    display: inline-block;
    padding: 0.1rem 0.45rem;
    border-radius: 2px;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 0.4rem;
}
.badge-warn {
    background-color: rgba(210,153,34,0.15);
    border: 1px solid #d29922;
    color: #d29922;
}
.badge-ok {
    background-color: rgba(35,134,54,0.15);
    border: 1px solid #238636;
    color: #3fb950;
}
/* ── Atmosphere panel ── */
.atm-panel {
    background-color: #0d1117;
    border: 1px solid #21262d;
    border-radius: 4px;
    padding: 0.75rem 1rem;
    margin-top: 0.5rem;
}
.atm-title {
    font-size: 10px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: #8b949e;
    margin-bottom: 0.4rem;
}
.atm-row {
    font-size: 12px;
    color: #8b949e;
    display: flex;
    gap: 0.5rem;
    margin: 0.15rem 0;
}
.atm-val {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    color: #c9d1d9;
}
/* ── Material table ── */
.matvec-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
    color: #c9d1d9;
    margin-top: 0.5rem;
}
.matvec-table thead tr {
    border-bottom: 1px solid #30363d;
}
.matvec-table th {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #8b949e;
    font-weight: 600;
    padding: 0.4rem 0.6rem;
    text-align: left;
    white-space: nowrap;
}
.matvec-table td {
    padding: 0.35rem 0.6rem;
    border-bottom: 1px solid #161b22;
    vertical-align: middle;
    white-space: nowrap;
}
.matvec-table .col-mono {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
}
.matvec-table .col-notes {
    white-space: normal;
    font-size: 11px;
    color: #8b949e;
    max-width: 280px;
}
.matvec-table tr.row-viable > td:first-child {
    border-left: 3px solid #238636;
    padding-left: 0.5rem;
}
.matvec-table tr.row-marginal > td:first-child {
    border-left: 3px solid #d29922;
    padding-left: 0.5rem;
}
.matvec-table tr.row-fail > td:first-child {
    border-left: 3px solid #da3633;
    padding-left: 0.5rem;
}
.matvec-table tr.row-coating > td:first-child {
    border-left: 3px solid #f0883e;
    padding-left: 0.5rem;
}
.matvec-table tr:hover td {
    background-color: #1c2128;
}
/* ── Export section ── */
.export-section {
    background-color: #161b22;
    border: 1px solid #21262d;
    border-radius: 4px;
    padding: 1.25rem 1.5rem;
    margin-top: 1.5rem;
}
.export-title {
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #8b949e;
    margin-bottom: 0.75rem;
}
.btn-export-primary {
    display: inline-block;
    background-color: #1f6feb;
    color: #ffffff !important;
    border: 1px solid #388bfd;
    border-radius: 3px;
    padding: 0.5rem 1.25rem;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    text-decoration: none;
}
.btn-export-secondary {
    display: inline-block;
    background-color: #161b22;
    color: #c9d1d9 !important;
    border: 1px solid #30363d;
    border-radius: 3px;
    padding: 0.5rem 1.25rem;
    font-size: 13px;
    cursor: pointer;
}
/* ── Section headers ── */
.section-header {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: #58a6ff;
    border-bottom: 1px solid #21262d;
    padding-bottom: 0.4rem;
    margin-bottom: 1rem;
    margin-top: 0.5rem;
}
/* ── Regime badge ── */
.regime-badge {
    display: inline-block;
    padding: 0.2rem 0.7rem;
    border-radius: 2px;
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
}
.regime-subsonic   { background-color: rgba(88,166,255,0.1);  border:1px solid #58a6ff; color:#79c0ff; }
.regime-supersonic { background-color: rgba(210,153,34,0.1);  border:1px solid #d29922; color:#e3b341; }
.regime-hypersonic { background-color: rgba(218,55,51,0.1);   border:1px solid #da3633; color:#f85149; }
.regime-reentry    { background-color: rgba(188,103,252,0.1); border:1px solid #bc6ffc; color:#d2a8ff; }
/* ── Computed metric ── */
.computed-metric {
    font-size: 12px;
    color: #8b949e;
    margin-top: 0.25rem;
    margin-bottom: 0.6rem;
}
.computed-metric span {
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    color: #79c0ff;
}
/* ── Equation section ── */
.eq-panel {
    background-color: #161b22;
    border: 1px solid #21262d;
    border-radius: 4px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.5rem;
}
.eq-label {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #8b949e;
    margin-bottom: 0.25rem;
}
</style>
"""
