import os
import uuid

import streamlit as st

from db import execute, get_conn, query

UPLOADS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
os.makedirs(UPLOADS, exist_ok=True)
OWNER_PIN = os.getenv("OWNER_PIN", "")        # change this
IMG_TYPES = ["png", "jpg", "jpeg", "webp"]
CATEGORIES = ["Beverages", "Snacks", "Foods"]
st.set_page_config(page_title="Mini Order System", page_icon="🍽️", layout="wide")
st.markdown("""
<style>
.fname{font-size:15px;font-weight:600;margin:6px 0 2px 0;line-height:1.3}
.tag{font-size:11px;padding:2px 9px;border-radius:10px;color:#fff;display:inline-block;margin-bottom:6px}
.tag.ok{background:#2f9e44}.tag.low{background:#e8890c}.tag.out{background:#868e96}
div[data-testid="stImage"]{width:100% !important}
div[data-testid="stImage"] img{width:100% !important;height:125px;object-fit:cover;border-radius:8px}
div[data-testid="stVerticalBlockBorderWrapper"] p{font-size:13px}
.stButton button, .stNumberInput input{font-size:13px}
</style>
""", unsafe_allow_html=True)


# ---------------- helpers ----------------
def save_image(file):
    if file is None:
        return None
    ext = file.name.rsplit(".", 1)[-1].lower()
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(UPLOADS, name), "wb") as f:
        f.write(file.getvalue())
    return name


def remove_image(name):
    if name:
        try:
            os.remove(os.path.join(UPLOADS, name))
        except OSError:
            pass

def show_image(name, width=None):
    path = os.path.join(UPLOADS, name) if name else None
    if path and os.path.exists(path):
        st.image(path)
    else:
        st.markdown("<div style='font-size:45px;text-align:center;height:125px;line-height:125px'>🍽️</div>",
                    unsafe_allow_html=True)


def place_order(customer, contact, wanted):
    """Returns (order_id, total) or (None, 0) if something ran out of stock."""
    conn = get_conn()
    cur = conn.cursor(dictionary=True)
    try:
        lines, total = [], 0
        for fid, qty in wanted.items():
            # check stock and reduce it in ONE query (no double-selling)
            cur.execute(
                "UPDATE foods SET stock = stock - %s "
                "WHERE id = %s AND available = 1 AND stock >= %s",
                (qty, fid, qty))
            if cur.rowcount == 0:
                raise ValueError("out of stock")
            cur.execute("SELECT name, price FROM foods WHERE id = %s", (fid,))
            f = cur.fetchone()
            lines.append((fid, f["name"], f["price"], qty))
            total += f["price"] * qty

        cur.execute(
            "INSERT INTO orders (customer, contact, total) VALUES (%s, %s, %s)",
            (customer, contact, total))
        order_id = cur.lastrowid
        for fid, name, price, qty in lines:
            cur.execute(
                "INSERT INTO order_items (order_id, food_id, name, price, qty) "
                "VALUES (%s, %s, %s, %s, %s)",
                (order_id, fid, name, price, qty))
        conn.commit()
        return order_id, total
    except ValueError:
        conn.rollback()
        return None, 0
    finally:
        cur.close()
        conn.close()


# ---------------- customer page ----------------

def add_to_cart(fid, stock):
    cart = st.session_state["cart"]
    if cart.get(fid, 0) < stock:
        cart[fid] = cart.get(fid, 0) + 1
    else:
        st.session_state["msg"] = ("err", "No more stock available for that item.")


def remove_one(fid):
    cart = st.session_state["cart"]
    cart[fid] = cart.get(fid, 0) - 1
    if cart[fid] <= 0:
        del cart[fid]


def remove_item(fid):
    st.session_state["cart"].pop(fid, None)


def clear_cart_now():
    st.session_state["cart"].clear()


def customer_page():
    st.title("🍽️ Our Menu")
    cart = st.session_state.setdefault("cart", {})

    # after a successful order: empty the cart and the form
    if st.session_state.pop("clear_cart", False):
        cart.clear()
        st.session_state["cust_name"] = ""
        st.session_state["cust_contact"] = ""

    if "msg" in st.session_state:
        kind, text = st.session_state.pop("msg")
        (st.success if kind == "ok" else st.error)(text)

    foods = query("SELECT * FROM foods WHERE available = 1 ORDER BY stock = 0, name")
    if not foods:
        st.info("The menu is empty. Please check back soon.")
        return

    by_id = {f["id"]: f for f in foods}
    for fid in list(cart):                       # drop items removed from the menu
        if fid not in by_id:
            del cart[fid]

    menu_col, cart_col = st.columns([3, 1.3], gap="large")

    # ================= LEFT: menu =================
    with menu_col:
        search = st.text_input("🔍 Search food", placeholder="Type a dish name...")
        category = st.radio("Category", ["All"] + CATEGORIES, horizontal=True)

        shown = [
            f for f in foods
            if (category == "All" or f["category"] == category)
            and search.strip().lower() in f["name"].lower()
        ]
        if not shown:
            st.warning("No items match your search.")

        cols = st.columns(3)
        for i, f in enumerate(shown):
            with cols[i % 3].container(border=True):
                show_image(f["image"])
                st.markdown(f"<div class='fname'>{f['name']}</div>", unsafe_allow_html=True)
                st.caption(f"{f['category']}  ·  **₹{f['price']}**")
                if f["stock"] <= 0:
                    st.markdown("<span class='tag out'>Sold out</span>", unsafe_allow_html=True)
                else:
                    if f["stock"] <= 5:
                        st.markdown(f"<span class='tag low'>Only {f['stock']} left</span>", unsafe_allow_html=True)
                    else:
                        st.markdown("<span class='tag ok'>Available</span>", unsafe_allow_html=True)
                    in_cart = cart.get(f["id"], 0)
                    label = "➕ Add to cart" + (f"  ({in_cart})" if in_cart else "")
                    st.button(label, key=f"add_{f['id']}", on_click=add_to_cart,
                              args=(f["id"], f["stock"]), use_container_width=True)

    # ================= RIGHT: cart =================
    with cart_col:
        with st.container(border=True):
            st.subheader(f"🛒 Your cart ({sum(cart.values())})")

            if not cart:
                st.caption("Your cart is empty. Add items from the menu.")
            else:
                total = 0
                for fid, q in cart.items():
                    f = by_id[fid]
                    line = f["price"] * q
                    total += line
                    st.markdown(f"**{f['name']}**")
                    c1, c2, c3, c4 = st.columns(4)
                    c1.button("➖", key=f"minus_{fid}", on_click=remove_one, args=(fid,))
                    c2.markdown(f"<div style='text-align:center;padding-top:6px'>{q}</div>",
                                unsafe_allow_html=True)
                    c3.button("➕", key=f"plus_{fid}", on_click=add_to_cart, args=(fid, f["stock"]))
                    c4.button("🗑️", key=f"del_{fid}", on_click=remove_item, args=(fid,))
                    st.caption(f"₹{f['price']} × {q} = ₹{line}")

                st.divider()
                st.markdown(f"### Total: ₹{total}")

                customer = st.text_input("Your name", key="cust_name")
                contact = st.text_input("Table number / phone", key="cust_contact")

                if st.button("✅ Place order", type="primary", use_container_width=True):
                    if not customer.strip():
                        st.session_state["msg"] = ("err", "Please enter your name.")
                    else:
                        order_id, final_total = place_order(customer.strip(), contact.strip(), dict(cart))
                        if order_id:
                            st.session_state["msg"] = (
                                "ok", f"Order #{order_id} placed. Total ₹{final_total}. Thank you, {customer}!")
                            st.session_state["clear_cart"] = True
                        else:
                            st.session_state["msg"] = (
                                "err", "Sorry, an item just ran out. Please check your cart.")
                    st.rerun()

                st.button("Clear cart", on_click=clear_cart_now, use_container_width=True)
# ---------------- owner page ----------------
def owner_page():
    if not st.session_state.get("owner"):
        st.title("Owner login")
        pin = st.text_input("Owner PIN", type="password")
        if st.button("Login", type="primary"):
            if pin == OWNER_PIN:
                st.session_state["owner"] = True
                st.rerun()
            else:
                st.error("Wrong PIN.")
        return

    st.title("📊 Owner dashboard")
    if st.button("Logout"):
        st.session_state["owner"] = False
        st.rerun()

    stats = query(
        "SELECT COUNT(*) AS total, "
        "COALESCE(SUM(status = 'New'), 0) AS new, "
        "COALESCE(SUM(total), 0) AS revenue FROM orders", one=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("New orders", int(stats["new"]))
    c2.metric("Total orders", int(stats["total"]))
    c3.metric("Revenue", f"₹{int(stats['revenue'])}")

    tab_orders, tab_menu, tab_add = st.tabs(["Orders", "Manage menu", "Add food"])

    # ----- orders -----
    with tab_orders:
        if st.button("🔄 Refresh"):
            st.rerun()
        for o in query("SELECT * FROM orders ORDER BY id DESC LIMIT 50"):
            with st.container(border=True):
                st.markdown(f"**#{o['id']} · {o['customer']}** — `{o['status']}`")
                st.caption(f"{o['contact']} · {o['created_at']}")
                for it in query("SELECT name, qty FROM order_items WHERE order_id = %s", (o["id"],)):
                    st.write(f"{it['name']} × {it['qty']}")
                st.write(f"**₹{o['total']}**")
                if o["status"] != "Done":
                    nxt = "Preparing" if o["status"] == "New" else "Done"
                    if st.button(f"Mark {nxt.lower()}", key=f"st_{o['id']}"):
                        execute("UPDATE orders SET status = %s WHERE id = %s", (nxt, o["id"]))
                        st.rerun()

    # ----- manage menu -----
    with tab_menu:
        for f in query("SELECT * FROM foods ORDER BY name"):
            with st.container(border=True):
                left, right = st.columns([1, 2])
                with left:
                    show_image(f["image"], 150)
                with right:
                    with st.form(f"edit_{f['id']}"):
                        st.markdown(f"**{f['name']}**")
                        price = st.number_input("Price (₹)", min_value=0, value=int(f["price"]), key=f"p_{f['id']}")
                        stock = st.number_input("Stock", min_value=0, value=int(f["stock"]), key=f"s_{f['id']}")
                        cat = st.selectbox(
                            "Category", CATEGORIES, key=f"c_{f['id']}",
                            index=CATEGORIES.index(f["category"]) if f["category"] in CATEGORIES else 2)
                        avail = st.checkbox("Show on menu", value=bool(f["available"]), key=f"a_{f['id']}")
                        img = st.file_uploader("Replace picture", type=IMG_TYPES, key=f"i_{f['id']}")
                        b1, b2 = st.columns(2)
                        save = b1.form_submit_button("Save")
                        delete = b2.form_submit_button("Delete")
                if save:
                    image = f["image"]
                    new_image = save_image(img)
                    if new_image:
                        remove_image(image)
                        image = new_image
                    execute(
                        "UPDATE foods SET price=%s, stock=%s, available=%s, image=%s, category=%s WHERE id=%s",
                        (price, stock, 1 if avail else 0, image, cat, f["id"]))
                    st.rerun()
                if delete:
                    remove_image(f["image"])
                    execute("DELETE FROM foods WHERE id = %s", (f["id"],))
                    st.rerun()

    # ----- add food -----
    with tab_add:
        with st.form("add_food", clear_on_submit=True):
            name = st.text_input("Food name")
            category = st.selectbox("Category", CATEGORIES)
            price = st.number_input("Price (₹)", min_value=0, value=100)
            stock = st.number_input("Quantity available today", min_value=0, value=10)
            img = st.file_uploader("Food picture", type=IMG_TYPES)
            if st.form_submit_button("Add to menu", type="primary"):
                if name.strip():
                    execute(
                        "INSERT INTO foods (name, price, stock, image, category) VALUES (%s, %s, %s, %s, %s)",
                        (name.strip(), price, stock, save_image(img), category))
                    st.success(f"{name} added to the menu.")
                else:
                    st.error("Food name is required.")


# ---------------- navigation ----------------
page = st.sidebar.radio("Go to", ["Customer menu", "Owner dashboard"])
if page == "Customer menu":
    customer_page()
else:
    owner_page()