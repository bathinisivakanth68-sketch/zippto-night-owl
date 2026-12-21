import pandas as pd, streamlit as st
st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    o = pd.read_csv("data_clean/orders_clean.csv.gz", parse_dates=["date"])
    o.loc[o.delivered == 1, "cm"] += 0.22 * o.refund   # margin follows the cost sheet formula
    return o

def kpis(x):
    d = x[x.delivered == 1]; per = d.groupby("customer_id").size(); n = max(len(d), 1)
    return {"Orders": len(d), "Net GMV (Rs)": d.net_gmv.sum(), "AOV (Rs)": d.gmv.sum()/n,
            "Margin / order (Rs)": d.cm.sum()/n, "Repeat rate %": 100*(per >= 2).mean() if len(per) else 0,
            "On-time %": 100*d.on_time.mean() if len(d) else 0}

def table(x, by):
    return pd.DataFrame([{by: k, **kpis(g)} for k, g in x.groupby(by)]).round(1)

o = load()
st.title("Zippto Night Owl")
f = o
for col, label in [("city","City"), ("hour_band","Hour band (IST)"), ("week","Week (1 = 3 Aug)"), ("experiment_group","Experiment group")]:
    pick = st.sidebar.multiselect(label, sorted(o[col].unique()))
    if pick: f = f[f[col].isin(pick)]
if f.empty:
    st.info("No orders match these filters."); st.stop()
for c, (k, v) in zip(st.columns(6), kpis(f).items()):
    c.metric(k, f"{v/1e7:,.2f} Cr" if v >= 1e7 else f"{v:,.0f}" if v > 1000 else f"{v:,.1f}")
st.caption("Refunds are netted into the original order. Margin includes the night store cost. Experiment groups were assigned on 28 Sep (week 9). "
           "On-time uses the promise on each order: 15 min at night, 10 min otherwise.")
weekly = table(f, "week").set_index("week")
a, b = st.columns(2)
a.subheader("Orders by week"); a.line_chart(weekly["Orders"])
b.subheader("Margin per order by week"); b.line_chart(weekly["Margin / order (Rs)"])

st.subheader("Drill down: city → store → orders")
city = st.selectbox("City", ["All"] + sorted(f.city.unique()))
if city == "All":
    st.dataframe(table(f, "city"), hide_index=True)
else:
    g = f[f.city == city]; st.dataframe(table(g, "store_id"), hide_index=True)
    store = st.selectbox("Store", sorted(g.store_id.unique()))
    st.dataframe(g[g.store_id == store].sort_values("ts_ist", ascending=False).head(500)
                 [["order_id","ts_ist","status","gmv","refund","delivery_fee","delivered_minutes","cm"]], hide_index=True)
