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
/* HTML tables still used by the trade-offs tab. */
.section-header {
    font-size: 1.1rem; font-weight: 600; margin: 1.2rem 0 0.4rem;
}
.instrument-card {
    border: 1px solid #d5dae0; border-radius: 4px; padding: 0.8rem 1rem;
}
.card-title { font-weight: 600; margin-bottom: 0.3rem; }
.matvec-table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
.matvec-table th, .matvec-table td {
    padding: 4px 8px; border-bottom: 1px solid #e3e7eb; text-align: left;
}
.col-mono { font-variant-numeric: tabular-nums; }
</style>
"""
