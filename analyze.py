"""Reproduce the paired-replay table and the exhaustive order check.
Usage: python analyze.py [--rules A,B,L,...] [--csv out.csv]"""
import argparse, csv, math
from grade_model import RULES, SCHEDULES, run, all_orders, check_order

def pct(times, k):           # k-th stable match among 20 runs (1-based); None if unmet
    xs = sorted(x for x in times if x is not None)
    return xs[k - 1] if len(xs) >= k else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", default="A,B,L,B-authority,B-idem,B-order")
    ap.add_argument("--csv", default="runs.csv")
    a = ap.parse_args()
    rules = a.rules.split(",")
    rows = []
    for rk in rules:
        for sc in SCHEDULES:
            for v in range(20):
                r = run(sc, rk, v); r.pop("trace"); rows.append(r)
    with open(a.csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["schedule", "rule", "variant", "overwrite",
                                          "first_violation", "duplicate_keys", "recovery_s"])
        w.writeheader(); w.writerows(rows)
    print(f"{'rule':12} {'sched':5} {'overwrite':>9} {'dup':>6} {'unres':>6}  median/p95")
    for rk in rules:
        tot_o = tot_d = tot_u = 0
        for sc in SCHEDULES:
            rs = [r for r in rows if r["rule"] == rk and r["schedule"] == sc]
            o = sum(r["overwrite"] for r in rs); d = sum(r["duplicate_keys"] for r in rs)
            u = sum(r["recovery_s"] is None for r in rs)
            times = [r["recovery_s"] for r in rs]
            m, p = pct(times, 10), pct(times, 19)
            mp = f"{m:.3f} / {p:.3f}" if p is not None else "unreached"
            print(f"{rk:12} {sc:5} {o:>6}/20 {d:>3}/60 {u:>3}/20  {mp}")
            tot_o += o; tot_d += d; tot_u += u
        print(f"{rk:12} {'ALL':5} {tot_o:>5}/100 {tot_d:>2}/300 {tot_u:>2}/100")
    orders = all_orders()
    print(f"\nExhaustive check: {len(orders)} distinct orders of six deliveries")
    for rk in rules:
        res = [check_order(o, rk) for o in orders]
        print(f"{rk:12} overwrite {sum(r['overwrite'] for r in res):>3}  duplicate {sum(r['duplicate'] for r in res):>3}"
              f"  prefix-broken {sum(not r['prefix_ok'] for r in res):>3}  not-agreed {sum(not r['agreed'] for r in res):>3}"
              f"  changed-on-redelivery {sum(not r['fixed_on_redelivery'] for r in res):>3}")

if __name__ == "__main__":
    main()
