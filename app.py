from flask import Flask, jsonify, request, render_template, abort
from database import init_db, get_db
from datetime import datetime
import sqlite3

app = Flask(__name__)


# ==================== تهيئة قاعدة البيانات ====================

@app.before_request
def setup():
    init_db()


# ==================== المنتجات ====================

@app.route("/api/products", methods=["GET"])
def get_products():
    db = get_db()
    rows = db.execute("SELECT id, name, price FROM products ORDER BY name").fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/products", methods=["POST"])
def add_product():
    data = request.get_json()
    name  = (data.get("name") or "").strip()
    price = data.get("price")

    if not name:
        return jsonify({"error": "اسم المنتج مطلوب"}), 400
    try:
        price = float(price)
        if price < 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "السعر يجب أن يكون رقمًا موجبًا"}), 400

    db = get_db()
    cur = db.execute("INSERT INTO products (name, price) VALUES (?, ?)", (name, price))
    db.commit()
    return jsonify({"id": cur.lastrowid, "name": name, "price": price}), 201


@app.route("/api/products/<int:product_id>", methods=["PUT"])
def edit_product(product_id):
    data  = request.get_json()
    name  = (data.get("name") or "").strip()
    price = data.get("price")

    if not name:
        return jsonify({"error": "اسم المنتج مطلوب"}), 400
    try:
        price = float(price)
        if price < 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "السعر يجب أن يكون رقمًا موجبًا"}), 400

    db = get_db()
    result = db.execute(
        "UPDATE products SET name=?, price=? WHERE id=?",
        (name, price, product_id)
    )
    db.commit()
    if result.rowcount == 0:
        return jsonify({"error": "المنتج غير موجود"}), 404
    return jsonify({"id": product_id, "name": name, "price": price})


@app.route("/api/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    db = get_db()
    result = db.execute("DELETE FROM products WHERE id=?", (product_id,))
    db.commit()
    if result.rowcount == 0:
        return jsonify({"error": "المنتج غير موجود"}), 404
    return jsonify({"message": "تم الحذف"})


# ==================== العملاء ====================

@app.route("/api/customers", methods=["GET"])
def get_customers():
    db = get_db()
    rows = db.execute(
        "SELECT id, name, phone, department, balance FROM customers ORDER BY name"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/customers", methods=["POST"])
def add_customer():
    data       = request.get_json()
    name       = (data.get("name") or "").strip()
    phone      = (data.get("phone") or "").strip()
    department = (data.get("department") or "").strip()
    balance    = data.get("balance", 0)

    if not name:
        return jsonify({"error": "اسم العميل مطلوب"}), 400
    try:
        balance = float(balance)
    except (TypeError, ValueError):
        balance = 0.0

    db = get_db()
    cur = db.execute(
        "INSERT INTO customers (name, phone, department, balance) VALUES (?, ?, ?, ?)",
        (name, phone, department, balance)
    )
    db.commit()
    return jsonify({
        "id": cur.lastrowid, "name": name,
        "phone": phone, "department": department, "balance": balance
    }), 201


@app.route("/api/customers/<int:customer_id>", methods=["PUT"])
def edit_customer(customer_id):
    data       = request.get_json()
    name       = (data.get("name") or "").strip()
    phone      = (data.get("phone") or "").strip()
    department = (data.get("department") or "").strip()
    balance    = data.get("balance", 0)

    if not name:
        return jsonify({"error": "اسم العميل مطلوب"}), 400
    try:
        balance = float(balance)
    except (TypeError, ValueError):
        balance = 0.0

    db = get_db()
    result = db.execute(
        "UPDATE customers SET name=?, phone=?, department=?, balance=? WHERE id=?",
        (name, phone, department, balance, customer_id)
    )
    db.commit()
    if result.rowcount == 0:
        return jsonify({"error": "العميل غير موجود"}), 404
    return jsonify({
        "id": customer_id, "name": name,
        "phone": phone, "department": department, "balance": balance
    })


@app.route("/api/customers/<int:customer_id>", methods=["DELETE"])
def delete_customer(customer_id):
    db = get_db()
    result = db.execute("DELETE FROM customers WHERE id=?", (customer_id,))
    db.commit()
    if result.rowcount == 0:
        return jsonify({"error": "العميل غير موجود"}), 404
    return jsonify({"message": "تم الحذف"})


# ==================== المبيعات ====================

@app.route("/api/sales", methods=["GET"])
def get_sales():
    customer_id = request.args.get("customer_id", type=int)
    limit       = request.args.get("limit", 100, type=int)
    offset      = request.args.get("offset", 0, type=int)

    query  = """
        SELECT s.id, s.created_at, s.total, s.payment_method,
               c.name AS customer_name
        FROM sales s
        LEFT JOIN customers c ON s.customer_id = c.id
    """
    params = []
    if customer_id:
        query += " WHERE s.customer_id = ?"
        params.append(customer_id)
    query += " ORDER BY s.created_at DESC LIMIT ? OFFSET ?"
    params += [limit, offset]

    db   = get_db()
    rows = db.execute(query, params).fetchall()
    result = []
    for row in rows:
        sale = dict(row)
        items = db.execute(
            """SELECT si.qty, si.unit_price, p.name
               FROM sale_items si
               JOIN products p ON si.product_id = p.id
               WHERE si.sale_id = ?""",
            (sale["id"],)
        ).fetchall()
        sale["items"] = [dict(i) for i in items]
        result.append(sale)
    return jsonify(result)


@app.route("/api/sales", methods=["POST"])
def save_sale():
    data           = request.get_json()
    items          = data.get("items", [])
    payment_method = data.get("payment_method", "كاش")
    customer_id    = data.get("customer_id")  # None = بدون عميل
    total          = data.get("total", 0)

    if not items:
        return jsonify({"error": "الفاتورة فارغة"}), 400
    try:
        total = float(total)
        if total < 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "الإجمالي غير صحيح"}), 400

    db = get_db()

    # التحقق من وجود العميل إذا حُدِّد
    if customer_id:
        exists = db.execute(
            "SELECT id FROM customers WHERE id=?", (customer_id,)
        ).fetchone()
        if not exists:
            return jsonify({"error": "العميل غير موجود"}), 404

    # حفظ الفاتورة
    cur = db.execute(
        "INSERT INTO sales (customer_id, total, payment_method) VALUES (?, ?, ?)",
        (customer_id, total, payment_method)
    )
    sale_id = cur.lastrowid

    # حفظ عناصر الفاتورة
    for item in items:
        product_id = item.get("product_id")
        qty        = item.get("qty", 1)
        unit_price = item.get("unit_price", 0)

        if not product_id:
            db.rollback()
            return jsonify({"error": "product_id مطلوب لكل عنصر"}), 400

        db.execute(
            "INSERT INTO sale_items (sale_id, product_id, qty, unit_price) VALUES (?,?,?,?)",
            (sale_id, product_id, qty, unit_price)
        )

    # تحديث رصيد العميل إذا كان الدفع بالدين
    if payment_method == "دين" and customer_id:
        db.execute(
            "UPDATE customers SET balance = balance + ? WHERE id = ?",
            (total, customer_id)
        )
        # تسجيل الدين في جدول الديون
        db.execute(
            "INSERT INTO debts (customer_id, sale_id, amount, status) VALUES (?,?,?,?)",
            (customer_id, sale_id, total, "pending")
        )

    db.commit()
    return jsonify({"id": sale_id, "message": "تم حفظ الفاتورة"}), 201


# ==================== الديون ====================

@app.route("/api/debts", methods=["GET"])
def get_debts():
    customer_id = request.args.get("customer_id", type=int)
    status      = request.args.get("status")          # pending / paid

    query  = """
        SELECT d.id, d.amount, d.status, d.created_at, d.paid_at,
               c.name AS customer_name, s.id AS sale_id
        FROM debts d
        JOIN customers c ON d.customer_id = c.id
        JOIN sales s ON d.sale_id = s.id
    """
    params   = []
    clauses  = []
    if customer_id:
        clauses.append("d.customer_id = ?")
        params.append(customer_id)
    if status:
        clauses.append("d.status = ?")
        params.append(status)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY d.created_at DESC"

    db   = get_db()
    rows = db.execute(query, params).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/debts/<int:debt_id>/pay", methods=["POST"])
def pay_debt(debt_id):
    db   = get_db()
    debt = db.execute(
        "SELECT * FROM debts WHERE id=?", (debt_id,)
    ).fetchone()

    if not debt:
        return jsonify({"error": "الدين غير موجود"}), 404
    if debt["status"] == "paid":
        return jsonify({"error": "هذا الدين مُسدَّد مسبقًا"}), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "UPDATE debts SET status='paid', paid_at=? WHERE id=?",
        (now, debt_id)
    )
    db.execute(
        "UPDATE customers SET balance = balance - ? WHERE id=?",
        (debt["amount"], debt["customer_id"])
    )
    db.commit()
    return jsonify({"message": "تم تسجيل السداد"})


# ==================== التقارير ====================

@app.route("/api/reports/summary", methods=["GET"])
def summary():
    db = get_db()

    total_sales = db.execute(
        "SELECT COALESCE(SUM(total),0) AS v FROM sales"
    ).fetchone()["v"]

    cash_sales = db.execute(
        "SELECT COALESCE(SUM(total),0) AS v FROM sales WHERE payment_method='كاش'"
    ).fetchone()["v"]

    total_debts = db.execute(
        "SELECT COALESCE(SUM(amount),0) AS v FROM debts WHERE status='pending'"
    ).fetchone()["v"]

    total_customers = db.execute(
        "SELECT COUNT(*) AS v FROM customers"
    ).fetchone()["v"]

    return jsonify({
        "total_sales":     total_sales,
        "cash_sales":      cash_sales,
        "total_debts":     total_debts,
        "total_customers": total_customers
    })


# ==================== الواجهة الأمامية ====================

@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True)