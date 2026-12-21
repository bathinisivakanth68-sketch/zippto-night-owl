"""Clean raw orders.csv and log every issue (M1). Run from the repo root: python clean.py path/to/orders.csv"""
import sys, pandas as pd

raw = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "orders.csv")
CITY = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad"}
log = []
def note(issue, rows, fix, before, after): log.append((issue, rows, fix, before, after))

r = raw.copy()
new_city = r.city.str.strip().str.lower().map(CITY)
assert new_city.notna().all()
note("City spelled several ways", int((r.city != new_city).sum()), "Mapped to 4 canonical names", len(r), len(r))
r["city"] = new_city

utc = r.created_at.str.endswith("Z")
ts = pd.to_datetime(r.created_at.str.rstrip("Z"), format="mixed")
r["ts_ist"] = ts.where(~utc, ts + pd.Timedelta("5h30min"))
note("UTC timestamps mixed with IST", int(utc.sum()), "Added 5:30 to rows ending in Z", len(r), len(r))

n = len(r)
r = r.sort_values("source_system").drop_duplicates("order_id")   # keeps the 'app' (IST) copy
note("Duplicate order_id rows", n - len(r), "Kept one row per order_id", n, len(r))
n = len(r); r = r[~r.is_test]
note("Test orders", n - len(r), "Removed is_test rows", n, len(r))

ref = r[r.status == "REFUNDED"]
o = r[r.status != "REFUNDED"].copy()
refunds = (-ref.gmv).groupby(ref.order_id.str.replace("-R$", "", regex=True)).sum()
o["refund"] = o.order_id.map(refunds).fillna(0)
note("Refunds stored as negative rows", len(ref), "Joined to parent order as 'refund'", len(r), len(o))
n = len(o)
note("Cancelled orders", int((o.status == "CANCELLED").sum()), "Kept in file, excluded from metrics",
     n, int((o.status == "DELIVERED").sum()))

pd.DataFrame(log, columns=["issue", "rows_affected", "fix", "rows_before", "rows_after"]).to_csv("data_quality_log.csv", index=False)
print(pd.read_csv("data_quality_log.csv").to_string(index=False))
o.to_csv("orders_from_raw.csv.gz", index=False)
