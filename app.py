from contextlib import contextmanager
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps
import mysql.connector
from flask import Flask, render_template, request, redirect, url_for, flash, session
import config

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

@contextmanager
def db():
    conn = mysql.connector.connect(**config.DB)
    try:
        yield conn, conn.cursor(dictionary=True)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def rows(cur, sql, args=()):
    cur.execute(sql, args)
    return cur.fetchall()

ACTIVE = """SELECT m.*, s.festival_name AS active_festival FROM menu_items m
 LEFT JOIN seasonal_items s ON s.item_id=m.item_id AND CURDATE() BETWEEN s.start_date AND s.end_date
 WHERE m.is_seasonal='NO' OR s.item_id IS NOT NULL ORDER BY m.category, m.item_name"""

def admin_only(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return view(*a, **kw)
    return wrapped

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/menu")
def menu():
    with db() as (_, cur):
        food = rows(cur, ACTIVE)
    return render_template("menu.html", food=food, gst=float(config.GST_RATE))

@app.post("/place_order")
def place_order():
    f = request.form
    name, email = f.get("name", "").strip()[:100], f.get("email", "").strip().lower()[:100]
    mode = f.get("mode") if f.get("mode") in ("UPI", "Cash", "Card") else "Cash"
    try:
        with db() as (_, cur):
            chosen = []
            for m in rows(cur, ACTIVE):
                q = f.get(f"qty_{m['item_id']}", type=int) or 0
                if 0 < q <= 20:
                    chosen.append((m["item_id"], q))
            if not (name and email and chosen):
                flash("Add your name, email and at least one item.")
                return redirect(url_for("menu"))
            cur.execute("INSERT INTO students(name,email,phone) VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE student_id=LAST_INSERT_ID(student_id)",
                        (name, email, f.get("phone", "")[:20]))
            cur.execute("INSERT INTO orders(student_id) VALUES(%s)", (cur.lastrowid,))
            oid = cur.lastrowid
            for item, q in sorted(chosen):
                cur.execute("INSERT INTO order_items(order_id,item_id,quantity) VALUES(%s,%s,%s)", (oid, item, q))
            cur.callproc("calculate_bill", [oid])
            row = next(cur.stored_results()).fetchone()
            sub = Decimal(row["bill"] if isinstance(row, dict) else row[0])
            total = (sub * (1 + Decimal(config.GST_RATE))).quantize(Decimal("0.01"), ROUND_HALF_UP)
            cur.execute("UPDATE orders SET total_amount=%s, token_number=%s WHERE order_id=%s", (total, 100 + oid, oid))
            cur.execute("INSERT INTO payments(order_id,amount,mode) VALUES(%s,%s,%s)", (oid, total, mode))
    except mysql.connector.Error as e:
        if e.sqlstate != "45000":
            raise
        flash("Not enough stock for one of your items. Lower the quantity and try again.")
        return redirect(url_for("menu"))
    return render_template("success.html", token=100 + oid, oid=oid, sub=sub, tax=total - sub, total=total, mode=mode)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == config.ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Wrong password.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin")
@admin_only
def admin():
    with db() as (_, cur):
        stock = rows(cur, "SELECT * FROM menu_items ORDER BY stock")
        orders = rows(cur, """SELECT o.*, s.name, GROUP_CONCAT(CONCAT(i.quantity,' x ',m.item_name) SEPARATOR ', ') AS food
          FROM orders o JOIN students s USING(student_id) JOIN order_items i USING(order_id) JOIN menu_items m USING(item_id)
          WHERE o.status<>'DELIVERED' GROUP BY o.order_id ORDER BY o.order_id""")
    return render_template("admin.html", stock=stock, orders=orders)

@app.post("/restock")
@admin_only
def restock():
    item, qty = request.form.get("item_id", type=int), request.form.get("qty", type=int)
    if item and qty and 0 < qty <= 1000:
        with db() as (_, cur):
            cur.execute("UPDATE menu_items SET stock=stock+%s WHERE item_id=%s", (qty, item))
        flash("Stock updated.")
    return redirect(url_for("admin"))

@app.post("/status/<int:oid>")
@admin_only
def status(oid):
    new = request.form.get("status")
    if new in ("READY", "DELIVERED"):
        with db() as (_, cur):
            cur.execute("UPDATE orders SET status=%s WHERE order_id=%s", (new, oid))
    return redirect(url_for("admin"))

@app.route("/reports")
@admin_only
def reports():
    with db() as (_, cur):
        cur.callproc("mark_expired_items")
        popular = rows(cur, """SELECT m.item_name, SUM(i.quantity) AS sold FROM order_items i JOIN menu_items m USING(item_id)
          GROUP BY m.item_id, m.item_name ORDER BY sold DESC LIMIT 8""")
        daily = rows(cur, "SELECT DATE(order_time) AS day, COUNT(*) AS n, SUM(total_amount) AS sales FROM orders GROUP BY day ORDER BY day DESC LIMIT 14")
        expired = rows(cur, "SELECT m.item_name, e.expiry_date FROM expiry_tracker e JOIN menu_items m USING(item_id) WHERE e.is_expired='YES' ORDER BY e.expiry_date DESC")
    return render_template("reports.html", popular=popular, daily=daily, expired=expired)

if __name__ == "__main__":
    app.run()
