"""Interactive Streamlit entry point for Sales Explorer."""
from pathlib import Path
import os
import streamlit as st

from analytics import DEFAULT_DB, initialize, dimensions, query_sales, summary, monthly, by_dimension, display_rows

st.set_page_config(page_title="Sales Explorer | Analytics Lab", page_icon="📈", layout="wide")

db = initialize(Path(os.environ.get("SALES_DB", str(DEFAULT_DB))))
meta = dimensions(db)

st.title("Sales Explorer")
st.caption("DECISION SUPPORT DASHBOARD · Revenue, gross profit, customer orders and product performance")
source = meta["source"]
if source.startswith("Synthetic"):
    st.info("Synthetic sample data · 2025 · Fictional orders. This is a learning project, not a real business report.")
else:
    st.info("Data source: " + source + " · One row represents one order.")

if meta["start"] is None or meta["end"] is None:
    st.warning("There are no transactions in the database.")
    st.stop()

with st.sidebar:
    st.header("Filters")
    date_range = st.date_input("Order date", (meta["start"], meta["end"]),
                               min_value=meta["start"], max_value=meta["end"])
    regions = st.multiselect("Regions", meta["region"], default=meta["region"])
    channels = st.multiselect("Sales channels", meta["channel"], default=meta["channel"])
    categories = st.multiselect("Product categories", meta["category"], default=meta["category"])
    st.divider()
    st.markdown("**How it works**")
    st.caption("SQLite applies filters using parameterized SQL. Pandas calculates metrics and grouped results. Amounts are displayed in INR.")
    st.caption("To reset filters, reload the page. See the README to use your own CSV.")

if len(date_range) != 2:
    st.warning("Choose both a start and end date.")
    st.stop()

data = query_sales(db, date_range[0], date_range[1], regions, channels, categories)
if data.empty:
    st.warning("No orders match the current filters. Adjust your selection to see results.")
    st.stop()

kpis = summary(data)
fmt = lambda x: f"₹{x:,.0f}"
cards = st.columns(4)
cards[0].metric("Revenue", fmt(kpis["revenue"]))
cards[1].metric("Gross profit", fmt(kpis["profit"]))
cards[2].metric("Orders", f'{kpis["orders"]:,}')
cards[3].metric("Gross margin", f'{kpis["margin"]:.1f}%')
st.caption(f'Units sold: {kpis["units"]:,}  |  Average order value: {fmt(kpis["aov"])}  |  Selected period: {date_range[0]} to {date_range[1]}')

st.subheader("Monthly performance")
st.caption("Revenue and gross profit for the selected period (INR)")
st.line_chart(monthly(data), height=260, color=["#24777C", "#F29347"])
left, right = st.columns(2)
with left:
    st.subheader("Revenue by region")
    st.bar_chart(by_dimension(data, "region"), height=260, color="#24777C")
with right:
    st.subheader("Revenue by category")
    st.bar_chart(by_dimension(data, "category"), height=260, color="#F29347")

left, right = st.columns(2)
with left:
    st.subheader("Top products")
    st.dataframe(by_dimension(data, "product").head(5).style.format({"Revenue (INR)": "₹{:,.2f}"}),
                 use_container_width=True)
with right:
    st.subheader("Sales channel mix")
    st.dataframe(by_dimension(data, "channel").style.format({"Revenue (INR)": "₹{:,.2f}"}),
                 use_container_width=True)

st.subheader("Transaction records")
records = display_rows(data)
st.caption(f"{len(records):,} matching orders. Export the selected results as CSV.")
st.download_button("Download filtered CSV", records.to_csv(index=False).encode("utf-8"),
                   file_name="sales_filtered.csv", mime="text/csv")
st.dataframe(records, use_container_width=True, hide_index=True, height=300)

with st.expander("Calculation notes"):
    st.markdown("""
- **Revenue:** quantity × unit selling price (no tax or shipping).
- **Gross profit:** revenue − direct product cost; operating costs are excluded.
- **Gross margin:** gross profit / revenue × 100; shown as 0 when revenue is 0.
- **Average order value:** revenue / number of orders.
- Missing months are not imputed. Filters apply equally to every chart and export.
- For this simplified dataset one row is one order, unlike a multi-line order schema.
""")
