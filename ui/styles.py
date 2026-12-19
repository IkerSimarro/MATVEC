"""The little CSS the theme in .streamlit/config.toml cannot express.

The look is a printed technical report: thin black rules instead of boxes,
small upper-case labels, serif figures in the metrics, monospace for input
values. Colours repeat the theme's: ink #1b1b1b, accent #1d3c6e, muted
labels #55554f.
"""

CSS = """
<style>
/* Page margins; the top leaves room for the kicker line above the title. */
[data-testid="stMainBlockContainer"] {
    padding: 3.6rem 3rem 3rem;
}
/* Numbers line up in metrics and tables. */
[data-testid="stMetricValue"], [data-testid="stDataFrame"] {
    font-variant-numeric: tabular-nums;
}
/* Kicker: the small upper-case line above the title. */
.kicker {
    font: 600 .72rem/1.2 "Source Sans", sans-serif;
    letter-spacing: .16em; text-transform: uppercase;
    color: #1d3c6e; margin-bottom: -.9rem;
}
h1 { font-size: 2.6rem !important; letter-spacing: -.01em; }
/* Section label inside the input bar ("Flight envelope"). */
.bar-title {
    font: 600 .7rem/1.2 "Source Sans", sans-serif;
    letter-spacing: .14em; text-transform: uppercase;
    color: #55554f; margin-bottom: .2rem;
}
/* One-line monospace summary of the values set in the More inputs window. */
.summary { font: 400 .8rem/1.4 "IBM Plex Mono", monospace; color: #55554f; }
/* The Flight envelope bar: a light panel under a heavy rule. The +/- step
   buttons are hidden there (values are typed), and values use monospace. */
.st-key-envelope_bar {
    background: #f6f6f2; border: 1px solid #d4d4cc !important;
    border-top: 2px solid #1b1b1b !important; border-radius: 0 !important;
}
.st-key-envelope_bar [data-testid="stNumberInputStepDown"],
.st-key-envelope_bar [data-testid="stNumberInputStepUp"] { display: none; }
.st-key-envelope_bar input { font-family: "IBM Plex Mono", monospace; }
/* Verdict metrics: a rule above each column instead of a box around it. */
[data-testid="stColumn"]:has([data-testid="stMetric"]) {
    border: none !important; border-top: 1px solid #1b1b1b !important;
    border-radius: 0 !important; padding: .7rem .2rem .2rem !important;
}
[data-testid="stMetricLabel"] p {
    font-size: .7rem !important; letter-spacing: .12em;
    text-transform: uppercase; font-weight: 600; color: #55554f;
}
[data-testid="stMetricValue"] { font-family: "Source Serif", serif; font-weight: 600; }
/* Section headings start with a rule, like report sections. */
[data-testid="stHeading"] h2, [data-testid="stHeading"] h3 {
    border-top: 1px solid #1b1b1b; padding-top: .7rem !important; margin-top: .8rem;
}
/* Notes and warnings: a rule on the left instead of a filled box. */
[data-testid="stAlertContainer"] { border-left: 3px solid #1d3c6e; border-radius: 0 !important; }
/* Tab labels as small capitals. */
button[role="tab"] p {
    text-transform: uppercase; letter-spacing: .1em;
    font-size: .76rem !important; font-weight: 600;
}
[data-testid="stCaptionContainer"] { color: #5c5c55; }
</style>
"""
