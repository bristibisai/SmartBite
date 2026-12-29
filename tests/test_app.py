"""End-to-end checks. WARNING: resets the `smartbite` database.
Run from the project folder:  python tests/test_app.py --reset
"""
import os, subprocess, sys, threading

if "--reset" not in sys.argv:
    sys.exit("This erases the smartbite database. Run again with --reset to continue.")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
subprocess.run([sys.executable, "setup_db.py"], cwd=ROOT, check=True)

import config
from app import app, db, rows

def one(sql):
    with db() as (_, cur):
        return list(rows(cur, sql)[0].values())[0]

def order(email, item, qty):
    return app.test_client().post("/place_order", data={
        "name": "Test", "email": email, f"qty_{item}": str(qty), "mode": "UPI"})

results = []
def check(label, ok):
    results.append(ok)
    print("PASS" if ok else "FAIL", label)

check("Public pages load", all(app.test_client().get(u).status_code == 200 for u in ("/", "/menu", "/login")))
check("Admin pages redirect visitors to login",
      all(app.test_client().get(u).status_code == 302 for u in ("/admin", "/reports")))

admin = app.test_client()
admin.post("/login", data={"password": "wrong-password"})
check("Wrong password is rejected", admin.get("/admin").status_code == 302)
admin.post("/login", data={"password": config.ADMIN_PASSWORD})
check("Correct password opens admin pages",
      all(admin.get(u).status_code == 200 for u in ("/admin", "/reports")))

before = one("SELECT stock FROM menu_items WHERE item_id=1")
r = order("a@example.com", 1, 3)
check("Order succeeds and trigger reduces stock",
      r.status_code == 200 and one("SELECT stock FROM menu_items WHERE item_id=1") == before - 3)
check("Bill includes 5% GST (3 x 12 = 37.80)",
      str(one("SELECT total_amount FROM orders ORDER BY order_id DESC LIMIT 1")) == "37.80")

with db() as (_, cur):
    cur.execute("UPDATE menu_items SET stock=2 WHERE item_id=2")
count = one("SELECT COUNT(*) FROM orders")
r = order("b@example.com", 2, 5)
check("Over-ordering is refused and rolled back",
      r.status_code == 302 and one("SELECT COUNT(*) FROM orders") == count
      and one("SELECT stock FROM menu_items WHERE item_id=2") == 2)

with db() as (_, cur):
    cur.execute("UPDATE menu_items SET stock=10 WHERE item_id=6")
codes, start = [], threading.Barrier(30)
def rush(i):
    start.wait()
    codes.append(order(f"rush{i}@example.com", 6, 1).status_code)
threads = [threading.Thread(target=rush, args=(i,)) for i in range(30)]
for t in threads: t.start()
for t in threads: t.join()
check("30 simultaneous orders for 10 items: 10 accepted, 20 refused, stock 0",
      codes.count(200) == 10 and codes.count(302) == 20
      and one("SELECT stock FROM menu_items WHERE item_id=6") == 0)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
