from __future__ import annotations

from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Customer, Orders, and Returns Dashboard",
    page_icon="📊",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_CUSTOMERS = BASE_DIR / "customers.csv"
DEFAULT_ORDERS = BASE_DIR / "orders.csv"
DEFAULT_RETURNS = BASE_DIR / "returns.csv"


@st.cache_data
def mode_or_first(series: pd.Series):
    s = series.dropna()
    if s.empty:
        return pd.NA
    modes = s.mode()
    return modes.iloc[0] if not modes.empty else s.iloc[0]


@st.cache_data
def load_data(
    customers_file=None,
    orders_file=None,
    returns_file=None,
):
    customers = pd.read_csv(customers_file or DEFAULT_CUSTOMERS)
    orders = pd.read_csv(orders_file or DEFAULT_ORDERS)
    returns = pd.read_csv(returns_file or DEFAULT_RETURNS)

    orders["Order Date"] = pd.to_datetime(orders["Order Date"], format="%m/%d/%y")
    orders["Ship Date"] = pd.to_datetime(orders["Ship Date"], format="%m/%d/%y")

    customer_dim = (
        customers.groupby("Customer ID", as_index=False)
        .agg({
            "Segment": mode_or_first,
            "Country": mode_or_first,
            "City": mode_or_first,
            "State": mode_or_first,
            "Postal Code": mode_or_first,
            "Region": mode_or_first,
        })
    )

    returned_orders = (
        returns[["Order ID"]]
        .drop_duplicates()
        .assign(Returned_Flag=True)
    )

    df = (
        orders.merge(customer_dim, on="Customer ID", how="left", validate="many_to_one")
              .merge(returned_orders, on="Order ID", how="left", validate="many_to_one")
    )
    df["Returned_Flag"] = df["Returned_Flag"].fillna(False).astype(bool)

    return customers, orders, returns, customer_dim, df


def filter_data(df: pd.DataFrame, region: str, category: str, date_range):
    filtered = df.copy()

    if region != "All":
        filtered = filtered[filtered["Region"] == region]

    if category != "All":
        filtered = filtered[filtered["Category"] == category]

    start_date, end_date = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
    filtered = filtered[
        (filtered["Order Date"] >= start_date) &
        (filtered["Order Date"] <= end_date)
    ]

    return filtered


def build_monthly_sales_chart(filtered: pd.DataFrame):
    monthly_sales = (
        filtered
        .set_index("Order Date")
        .resample("MS")["Sales"]
        .sum()
        .reset_index()
    )

    fig = px.line(
        monthly_sales,
        x="Order Date",
        y="Sales",
        markers=True,
        title="Monthly Sales Over Time",
        labels={"Order Date": "Month", "Sales": "Sales"}
    )
    fig.update_layout(legend_title_text="Series")
    fig.update_traces(name="Sales", hovertemplate="Month=%{x|%Y-%m}<br>Sales=%{y:$,.2f}<extra></extra>")
    return fig


def build_profit_box_chart(filtered: pd.DataFrame):
    fig = px.box(
        filtered,
        x="Category",
        y="Profit",
        color="Category",
        points="outliers",
        title="Profit by Category",
        labels={"Category": "Category", "Profit": "Profit"}
    )
    return fig


def build_region_sales_chart(filtered: pd.DataFrame):
    sales_by_region = (
        filtered.groupby("Region", dropna=False)["Sales"]
        .sum()
        .reset_index()
        .sort_values("Sales", ascending=False)
    )

    fig = px.bar(
        sales_by_region,
        x="Region",
        y="Sales",
        color="Region",
        title="Total Sales by Region",
        labels={"Region": "Region", "Sales": "Sales"}
    )
    return fig


def build_returns_over_time_chart(filtered: pd.DataFrame):
    returned = filtered[filtered["Returned_Flag"]].copy()
    monthly_returns = (
        returned
        .set_index("Order Date")
        .resample("MS")["Sales"]
        .sum()
        .reset_index()
    )

    fig = px.bar(
        monthly_returns,
        x="Order Date",
        y="Sales",
        title="Returned Sales Over Time",
        labels={"Order Date": "Month", "Sales": "Returned Sales"}
    )
    return fig


def build_summary_table(filtered: pd.DataFrame):
    summary = (
        filtered.groupby("Category")
        .agg(
            Orders=("Order ID", "nunique"),
            Sales=("Sales", "sum"),
            Profit=("Profit", "sum"),
            Avg_Discount=("Discount", "mean"),
            Returned_Line_Items=("Returned_Flag", "sum"),
        )
        .reset_index()
    )
    return summary


def main():
    st.title("Customer, Orders, and Returns Dashboard")
    st.caption("Streamlit app with Plotly charts and sidebar filters for region, category, and date range.")

    st.sidebar.header("Data")
    uploaded_customers = st.sidebar.file_uploader("Upload customers.csv", type=["csv"])
    uploaded_orders = st.sidebar.file_uploader("Upload orders.csv", type=["csv"])
    uploaded_returns = st.sidebar.file_uploader("Upload returns.csv", type=["csv"])

    use_uploaded = uploaded_customers and uploaded_orders and uploaded_returns

    try:
        customers, orders, returns, customer_dim, df = load_data(
            customers_file=uploaded_customers if use_uploaded else None,
            orders_file=uploaded_orders if use_uploaded else None,
            returns_file=uploaded_returns if use_uploaded else None,
        )
    except FileNotFoundError:
        st.error(
            "CSV files were not found next to the app. Upload customers.csv, orders.csv, and returns.csv in the sidebar."
        )
        st.stop()

    st.sidebar.header("Filters")
    region_options = ["All"] + sorted([x for x in df["Region"].dropna().unique().tolist()])
    category_options = ["All"] + sorted([x for x in df["Category"].dropna().unique().tolist()])

    min_date = df["Order Date"].min().date()
    max_date = df["Order Date"].max().date()

    selected_region = st.sidebar.selectbox("Region", region_options, index=0)
    selected_category = st.sidebar.selectbox("Category", category_options, index=0)
    selected_dates = st.sidebar.date_input(
        "Order date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    if not isinstance(selected_dates, tuple) or len(selected_dates) != 2:
        st.warning("Please select both a start and end date.")
        st.stop()

    filtered = filter_data(df, selected_region, selected_category, selected_dates)

    unique_orders = filtered["Order ID"].nunique()
    unique_customers = filtered["Customer ID"].nunique()
    total_sales = filtered["Sales"].sum()
    total_profit = filtered["Profit"].sum()
    returned_orders = filtered.loc[filtered["Returned_Flag"], "Order ID"].nunique()
    return_rate = (returned_orders / unique_orders) if unique_orders else 0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Orders", f"{unique_orders:,}")
    c2.metric("Customers", f"{unique_customers:,}")
    c3.metric("Sales", f"${total_sales:,.0f}")
    c4.metric("Profit", f"${total_profit:,.0f}")
    c5.metric("Return Rate", f"{return_rate:.1%}")

    st.info(
        "Data quality note: customers.csv contains duplicate Customer ID rows. "
        "The app collapses customers to one row per Customer ID using the modal value for descriptive columns before merging."
    )

    fig_monthly = build_monthly_sales_chart(filtered)
    fig_profit = build_profit_box_chart(filtered)
    fig_region = build_region_sales_chart(filtered)
    fig_returns = build_returns_over_time_chart(filtered)

    st.plotly_chart(fig_monthly, use_container_width=True)

    col_left, col_right = st.columns(2)
    with col_left:
        st.plotly_chart(fig_profit, use_container_width=True)
    with col_right:
        st.plotly_chart(fig_region, use_container_width=True)

    st.plotly_chart(fig_returns, use_container_width=True)

    st.subheader("Category Summary")
    summary_table = build_summary_table(filtered).copy()
    if not summary_table.empty:
        summary_table["Sales"] = summary_table["Sales"].map(lambda x: f"${x:,.2f}")
        summary_table["Profit"] = summary_table["Profit"].map(lambda x: f"${x:,.2f}")
        summary_table["Avg_Discount"] = summary_table["Avg_Discount"].map(lambda x: f"{x:.2%}")
    st.dataframe(summary_table, use_container_width=True)

    with st.expander("Preview filtered data"):
        st.dataframe(filtered.head(200), use_container_width=True)

    csv = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download filtered data as CSV",
        data=csv,
        file_name="filtered_orders_analysis.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    main()
