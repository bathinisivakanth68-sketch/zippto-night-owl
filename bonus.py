"""Bonus: daytime ordering of night users, and a 4-week night demand forecast. Run from the repo root."""
import numpy as np, pandas as pd

o = pd.read_csv("data_clean/orders_clean.csv.gz", parse_dates=["ts_ist"])
users = pd.read_csv("data_clean/customers.csv.gz").customer_id
d = o[o.delivered == 1]
night_users = set(d[(d.night == 1) & (d.post == 1)].customer_id)

# 1. Day orders per user per 8 weeks, before and after launch
day = d[d.night == 0]
u = pd.DataFrame(index=users)
for name, post in [("before", 0), ("after", 1)]:
    u[name] = day[day.post == post].groupby("customer_id").size()
u = u.fillna(0)
u["group"] = np.where(u.index.isin(night_users), "night user", "other")
u["change"] = u.after - u.before
g = u.groupby("group")
print(g[["before", "after", "change"]].mean().round(4), "\n", g.size())
a, b = u[u.group == "night user"].change, u[u.group == "other"].change
did, se = a.mean() - b.mean(), np.sqrt(a.var() / len(a) + b.var() / len(b))
print(f"difference in change {did:.4f}  95% CI [{did-1.96*se:.4f}, {did+1.96*se:.4f}]")

# 2. Night orders per day by city: recent level x day-of-week factor
n = d[(d.night == 1) & (d.post == 1)]
daily = n.groupby([n.ts_ist.dt.normalize(), "city"]).size().unstack(fill_value=0)

def forecast(train, dates):
    recent = train.tail(28)
    factor = recent.groupby(recent.index.dayofweek).mean() / recent.mean()
    f = factor.loc[dates.dayofweek] * recent.mean()
    f.index = dates
    return f

test = daily.tail(14)
pred = forecast(daily.iloc[:-14], test.index)
print("\nBacktest, last 14 days: daily error % by city",
      (100 * (pred - test).abs().sum() / test.sum()).round(1).to_dict(),
      "| total error %", round(100 * (pred.sum().sum() / test.sum().sum() - 1), 1))
future = pd.date_range(daily.index.max() + pd.Timedelta("1D"), periods=28)
f = forecast(daily, future)
weekly = f.groupby(np.arange(28) // 7).sum().round(0).astype(int)
weekly.index = [f"{future[i*7]:%d %b} - {future[i*7+6]:%d %b}" for i in range(4)]
weekly["Total"] = weekly.sum(axis=1)
print(weekly)
print("orders per store-night", (f.mean() / 4).round(1).to_dict())
print("day-of-week factor (Mon=0)", (daily.sum(axis=1).groupby(daily.index.dayofweek).mean() / daily.sum(axis=1).mean()).round(2).to_dict())
print("actual weekly night totals", daily.sum(axis=1).groupby(np.arange(len(daily)) // 7).sum().tolist())
