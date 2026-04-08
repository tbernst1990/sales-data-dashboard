# Streamlit App

This app converts the customer, orders, and returns analysis into a local Streamlit dashboard with Plotly charts.

## Files
- `streamlit_app.py`
- `customers.csv`
- `orders.csv`
- `returns.csv`

## Run
```bash
pip install streamlit plotly pandas
streamlit run streamlit_app.py
```

## Features
- Sidebar filters for Region, Category, and Order Date range
- Plotly charts
- KPI cards
- Download filtered data
- Optional CSV upload in the sidebar

## Data note
`customers.csv` contains duplicate `Customer ID` rows. The app reduces it to one row per customer before merging so orders are not duplicated.
