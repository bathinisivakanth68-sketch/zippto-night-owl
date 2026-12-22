import re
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

st.subheader("Ask the data")
st.caption("Type a question, for example: What is night margin in Mumbai? Answers use all delivered orders since 28 Sep unless you name a week "
           "or say 'all weeks' or 'before launch'. The sidebar filters do not apply here.")

def ask(question):
    q = question.lower()
    metrics = [("repeat", "Repeat rate %"), ("on-time", "On-time %"), ("on time", "On-time %"), ("refund", "Refund rate %"),
               ("share", "Night share %"), ("margin", "Margin / order (Rs)"), ("profit", "Margin / order (Rs)"),
               ("aov", "AOV (Rs)"), ("average order", "AOV (Rs)"), ("gmv", "Net GMV (Rs)"), ("order", "Orders")]
    metric = next((m for word, m in metrics if word in q), None)
    if metric is None:
        return None
    x, used = o[o.delivered == 1], []
    weeks = [int(w) for w in re.findall(r"week\s*(\d+)", q)]
    if weeks:
        x = x[x.week.isin(weeks)]; used.append("week " + ", ".join(map(str, weeks)))
    elif "before" in q:
        x = x[x.post == 0]; used.append("before launch")
    elif "all weeks" in q or "16 weeks" in q:
        used.append("all 16 weeks")
    else:
        x = x[x.post == 1]; used.append("since launch")
    names = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
             "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad"}
    cities = sorted({city for word, city in names.items() if word in q})
    if cities:
        x = x[x.city.isin(cities)]; used.append(", ".join(cities))
    if "control" in q:
        x = x[x.experiment_group == "control"]; used.append("control group")
    elif "free" in q:
        x = x[x.experiment_group == "free_delivery"]; used.append("free-delivery group")
    night, day = "night" in q, re.search(r"\bday(time)?\b", q) is not None
    if metric != "Night share %":
        if night and not day:
            x = x[x.night == 1]; used.append("night orders")
        elif day and not night:
            x = x[x.night == 0]; used.append("day orders")

    def value(g):
        if g.empty: return None
        if metric == "Refund rate %": return 100 * g.refund.sum() / g.gmv.sum()
        if metric == "Night share %": return 100 * g.night.mean()
        return kpis(g)[metric]

    if night and day and metric != "Night share %":
        groups = [("Night or day", "night")]
    elif re.search(r"which city|by city|each city|cities|compare", q):
        groups = [("City", "city")]
    else:
        groups = []
    if groups:
        label, col = groups[0]
        table_ = pd.DataFrame([{label: ("Night" if k == 1 else "Day") if col == "night" else k, metric: round(value(g), 2)} for k, g in x.groupby(col)])
        return metric, used, table_.sort_values(metric, ascending=metric == "Margin / order (Rs)") if len(table_) else None
    return metric, used, value(x)

question = st.text_input("Your question")
if question:
    answer = ask(question)
    if answer is None:
        st.warning("I can answer about orders, GMV, AOV, margin, repeat rate, on-time %, refund rate and night share.")
    else:
        metric, used, result = answer
        st.write(f"**{metric}** for: {', '.join(used)}")
        if result is None:
            st.info("No orders match that question.")
        elif isinstance(result, pd.DataFrame):
            st.dataframe(result, hide_index=True)
        else:
            st.markdown(f"### {result:,.2f}" if metric != "Orders" else f"### {result:,}")

st.subheader("Drill down: city → store → orders")
city = st.selectbox("City", ["All"] + sorted(f.city.unique()))
if city == "All":
    st.dataframe(table(f, "city"), hide_index=True)
else:
    g = f[f.city == city]; st.dataframe(table(g, "store_id"), hide_index=True)
    store = st.selectbox("Store", sorted(g.store_id.unique()))
    st.dataframe(g[g.store_id == store].sort_values("ts_ist", ascending=False).head(500)
                 [["order_id","ts_ist","status","gmv","refund","delivery_fee","delivered_minutes","cm"]], hide_index=True)
