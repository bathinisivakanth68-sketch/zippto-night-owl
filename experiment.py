"""M4 experiment readout and night break-even scenarios. Run from the repo root (needs scipy)."""
import numpy as np, pandas as pd
from scipy import stats

o = pd.read_csv("data_clean/orders_clean.csv.gz", parse_dates=["ts_ist"])
u = pd.read_csv("data_clean/customers.csv.gz").set_index("customer_id")
d = o[o.delivered == 1].copy()
d["cm1"] = .22 * (d.gmv - d.discount) + d.delivery_fee - d.rider_cost - d.packaging   # before store cost
pre, p = d[d.post == 0], d[d.post == 1]
night = p[p.night == 1]
u["pre_orders"] = pre.groupby("customer_id").size()
u["pre_gmv"] = pre.groupby("customer_id").gmv.sum()
u["night_orders"] = night.groupby("customer_id").size()
u["orders"] = p.groupby("customer_id").size()
u["margin"] = p.groupby("customer_id").cm1.sum()
u = u.fillna({c: 0 for c in ["pre_orders", "pre_gmv", "night_orders", "orders", "margin"]})
u["conversion"] = (u.night_orders > 0) * 1.0
g = u.experiment_group
n = g.value_counts()
print("users", n.to_dict(), "sample ratio p", stats.binomtest(int(n.free_delivery), len(u), .5).pvalue)
print("city balance p", stats.chi2_contingency(pd.crosstab(u.city, g)).pvalue)

def compare(label, a, b):
    diff, se = a.mean() - b.mean(), np.sqrt(a.var() / len(a) + b.var() / len(b))
    print(f"{label}: free {a.mean():.4f} control {b.mean():.4f} diff {diff:.4f} "
          f"95% CI [{diff-1.96*se:.4f}, {diff+1.96*se:.4f}] p {stats.ttest_ind(a, b, equal_var=False).pvalue:.3g}")

for c in ["pre_orders", "pre_gmv", "night_orders", "conversion", "orders", "margin"]:
    compare(c, u[g == "free_delivery"][c], u[g == "control"][c])

for label, x in [("night AOV", night), ("all-order AOV", p)]:   # clustered by user
    a = x.groupby("customer_id").gmv.agg(["sum", "count"]).join(g)
    res = {}
    for k, v in a.groupby("experiment_group"):
        m = v["sum"].sum() / v["count"].sum()
        res[k] = m, ((v["sum"] - m * v["count"]) / v["count"].mean()).var() / len(v)
    diff = res["free_delivery"][0] - res["control"][0]
    se = np.sqrt(res["free_delivery"][1] + res["control"][1])
    print(label, {k: round(v[0], 2) for k, v in res.items()}, f"diff {diff:.2f} 95% CI [{diff-1.96*se:.2f}, {diff+1.96*se:.2f}]")

print("\nNovelty: night orders per user by week")
for w, x in night.groupby("week"):
    c = x.groupby("customer_id").size().reindex(u.index, fill_value=0)
    a, b = c[g == "free_delivery"], c[g == "control"]
    diff, se = a.mean() - b.mean(), np.sqrt(a.var() / len(a) + b.var() / len(b))
    print(w, f"free {a.mean():.4f} control {b.mean():.4f} lift {100*diff/b.mean():.1f}% "
             f"CI [{100*(diff-1.96*se)/b.mean():.1f}, {100*(diff+1.96*se)/b.mean():.1f}]")

print("\nWeekly delivered orders and total margin after store cost, pre vs post")
store_week = 16 * 7 * 2300
print("pre ", len(pre) / 8, pre.cm1.sum() / 8)
print("post", len(p) / 8, p.cm1.sum() / 8 - store_week, "day orders", len(p[p.night == 0]) / 8)

print("\nNight by city, 8 weeks")
stores = pd.read_csv("data_clean/stores.csv")
k = stores[stores.night_enabled].groupby("city").size()
for city, x in night.groupby("city"):
    cost = k[city] * 56 * 2300
    grp = x.groupby("experiment_group").cm1.agg(["size", "mean"])
    users = u[u.city == city].experiment_group.value_counts()
    ctl = grp.loc["control"]
    orders_all_control = ctl["size"] / users["control"] * users.sum()
    print(city, "orders/store-night", round(len(x) / (k[city] * 56), 1), "break-even", round(2300 / x.cm1.mean(), 1),
          "total", round(x.cm1.sum() - cost), "| before-store per order", grp["mean"].round(2).to_dict(),
          "| if all paid the fee: total", round(orders_all_control * ctl["mean"] - cost),
          "break-even", round(2300 / ctl["mean"], 1), "orders/store-night", round(orders_all_control / (k[city] * 56), 1))
