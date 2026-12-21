"""Zippto Night Owl: provisional answers from data_clean/orders_clean.csv.gz. Run from the repo root.
Margin follows cost_sheet.json: 22% of (GMV - discount) + delivery fee. Q10 and Q11 come from clean.py."""
import pandas as pd

o = pd.read_csv("data_clean/orders_clean.csv.gz", parse_dates=["ts_ist"])
stores = pd.read_csv("data_clean/stores.csv")
d = o[o.delivered == 1].copy()
d["cm1"] = 0.22 * (d.gmv - d.discount) + d.delivery_fee - d.rider_cost - d.packaging
launch = pd.Timestamp("2026-09-28")
p = d[d.ts_ist >= launch]
night, day = p[p.night == 1], p[p.night == 0]
days = (p.ts_ist.max().normalize() - launch).days + 1
night_stores = stores[stores.night_enabled].groupby("city").size()
store_cost = night_stores * days * 2300   # every store-night, with or without orders

print("Q1 delivered orders:", len(d))
print("Q2 net GMV by city:\n", p.groupby("city").net_gmv.sum().sort_values(ascending=False).round(0))
print("Q3 night share %:", round(100 * len(night) / len(p), 2))
for name, g, cost in [("night", night, store_cost.sum()), ("day", day, 0)]:
    print(f"{name}: Q4 AOV {g.gmv.mean():.2f} | Q5 on-time % {100*g.on_time.mean():.2f} | "
          f"Q6 margin/order {(g.cm1.sum()-cost)/len(g):.2f} | Q9 refund % {100*g.refund.sum()/g.gmv.sum():.2f}")
city_cm = (night.groupby("city").cm1.sum() - store_cost) / night.groupby("city").size()
print("Q7 night margin/order by city:\n", city_cm.sort_values().round(2))
per = night.groupby("customer_id").size()
print("Q8 night repeat %:", round(100 * (per >= 2).mean(), 2))

print("M2 margin/order by hour band and city, since launch, BEFORE store cost:\n",
      p.pivot_table(index="hour_band", columns="city", values="cm1").round(2))

users = pd.read_csv("data_clean/customers.csv.gz")
users["night_orders"] = users.customer_id.map(per).fillna(0)
q12 = users.groupby("experiment_group").night_orders.mean()
print("Q12 night orders per assigned user:\n", q12.round(4), "\nlift %:", round(100 * (q12.free_delivery / q12.control - 1), 2))

# M2 margin build-up per order since launch: GMV -> net revenue -> costs -> contribution margin
b = p.assign(goods_22pct=0.22 * (p.gmv - p.discount))
b["net_revenue_cs"] = b.goods_22pct + b.delivery_fee
b["margin"] = b.net_revenue_cs - b.rider_cost - b.packaging
b["night_store_cost"] = 0.0
b.loc[b.night == 1, "night_store_cost"] = store_cost.sum() / len(night)
steps = ["gmv", "discount", "goods_22pct", "delivery_fee", "net_revenue_cs", "rider_cost", "packaging", "night_store_cost", "margin"]
by_band = b.groupby("hour_band")[steps].mean()
by_band["margin"] -= by_band.night_store_cost
print("M2 build-up by hour band:\n", by_band.T.round(2).to_string())
by_city = b[b.night == 1].groupby("city")[steps].mean()
by_city["night_store_cost"] = store_cost / night.groupby("city").size()
by_city["margin"] -= by_city.night_store_cost
print("M2 night build-up by city:\n", by_city.T.round(2).to_string())
