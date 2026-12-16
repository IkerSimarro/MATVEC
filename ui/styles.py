"""The little CSS the theme in .streamlit/config.toml cannot express."""

CSS = """
<style>
/* Less empty space around the page, so the results table fits. */
[data-testid="stMainBlockContainer"] {
    padding: 2.5rem 3rem 3rem;
}
/* Numbers line up in metrics and tables. */
[data-testid="stMetricValue"], [data-testid="stDataFrame"] {
    font-variant-numeric: tabular-nums;
}
</style>
"""
