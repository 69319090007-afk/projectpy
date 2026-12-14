# -*- coding: utf-8 -*-
"""
โปรแกรมคำนวณต้นทุนและกำไรร้านค้าออนไลน์
รายวิชา: การเขียนโปรแกรมภาษา Python (ปวส.1)
รันด้วยคำสั่ง:  streamlit run app.py
"""

import streamlit as st
import pandas as pd

# ---------------------------------------------------------------
# ส่วนที่ 1: ค่าคงที่ (ปรับแก้ได้ตามความเป็นจริง)
# ---------------------------------------------------------------

# ค่าธรรมเนียมรวมโดยประมาณของแต่ละแพลตฟอร์ม (% ของราคาขาย)
# หมายเหตุ: แพลตฟอร์มปรับอัตราบ่อย ควรตรวจสอบกับของจริงอีกครั้ง
PLATFORMS = {
    "Shopee": 8.0,
    "Lazada": 7.0,
    "TikTok Shop": 6.0,
    "Facebook / LINE (ขายเอง)": 0.0,
}

# ตารางค่าส่งตามน้ำหนัก (น้ำหนักสูงสุดเป็นกรัม, ค่าส่งเป็นบาท)
# เป็นอัตราตัวอย่าง แก้ไขให้ตรงกับขนส่งที่ใช้จริงได้
SHIPPING_RATES = [
    (500, 30),
    (1000, 45),
    (2000, 60),
    (5000, 100),
    (10000, 160),
]


# ---------------------------------------------------------------
# ส่วนที่ 2: ฟังก์ชันประมวลผล
# ---------------------------------------------------------------

def find_shipping_rate(weight_g):
    """หาค่าส่งจากน้ำหนัก โดยวนลูปตรวจสอบตารางทีละแถว
    คืนค่า None ถ้าน้ำหนักเกินตาราง"""
    for max_weight, price in SHIPPING_RATES:
        if weight_g <= max_weight:
            return price
    return None


def calculate_profit(price, cost, pack, ship, ad, fee_percent):
    """คำนวณกำไรต่อชิ้นจากราคาขายที่กำหนด"""
    fee = price * fee_percent / 100
    total_cost = cost + pack + ship + ad + fee
    profit = price - total_cost
    margin = (profit / price * 100) if price > 0 else 0
    return {
        "fee": fee,
        "total_cost": total_cost,
        "profit": profit,
        "margin": margin,
    }


def recommend_price(cost, pack, ship, ad, fee_percent, target_margin):
    """คำนวณราคาขายที่ควรตั้ง เพื่อให้ได้กำไรตามเป้า (% ของราคาขาย)
    สูตร: ราคา = ต้นทุนคงที่ / (1 - ค่าธรรมเนียม% - กำไรเป้าหมาย%)
    คืนค่า None ถ้าตั้งเป้าสูงเกินไปจนคำนวณไม่ได้"""
    fixed_cost = cost + pack + ship + ad
    rate = 1 - fee_percent / 100 - target_margin / 100
    if rate <= 0:
        return None
    return fixed_cost / rate


def validate_product(name, price, cost, existing_names):
    """ตรวจสอบข้อมูลสินค้า คืนค่าเป็นรายการข้อความผิดพลาด"""
    errors = []
    if name.strip() == "":
        errors.append("กรุณากรอกชื่อสินค้า")
    elif name.strip() in existing_names:
        errors.append(f"มีสินค้าชื่อ '{name.strip()}' อยู่ในรายการแล้ว")
    if price <= 0:
        errors.append("ราคาขายต้องมากกว่า 0")
    if cost <= 0:
        errors.append("ต้นทุนสินค้าต้องมากกว่า 0")
    return errors


def show_result(result, price):
    """แสดงผลลัพธ์กำไร พร้อมแปลผลด้วยเงื่อนไข"""
    c1, c2, c3 = st.columns(3)
    c1.metric("ต้นทุนรวมต่อชิ้น", f"{result['total_cost']:,.2f} บาท")
    c2.metric("กำไรต่อชิ้น", f"{result['profit']:,.2f} บาท")
    c3.metric("อัตรากำไร", f"{result['margin']:.1f} %")

    if result["profit"] < 0:
        st.error("❌ ขาดทุน! ราคาขายต่ำกว่าต้นทุนรวม ควรปรับราคาหรือลดค่าใช้จ่าย")
    elif result["margin"] < 10:
        st.warning("⚠️ กำไรน้อยมาก (ต่ำกว่า 10%) เสี่ยงขาดทุนถ้ามีค่าใช้จ่ายเพิ่ม")
    elif result["margin"] < 30:
        st.info("🙂 กำไรอยู่ในเกณฑ์พอใช้")
    else:
        st.success("✅ กำไรดีมาก (30% ขึ้นไป)")


# ---------------------------------------------------------------
# ส่วนที่ 3: หน้าเว็บ (Streamlit)
# ---------------------------------------------------------------

st.set_page_config(page_title="คำนวณต้นทุนร้านออนไลน์", page_icon="🛒")
st.title("🛒 โปรแกรมคำนวณต้นทุนและกำไรร้านออนไลน์")
st.caption("ช่วยให้แม่ค้า-พ่อค้าออนไลน์รู้ว่า ขายแล้วได้กำไรจริงหรือไม่ และควรตั้งราคาเท่าไร")

# รายการสินค้าเก็บไว้ใน session_state เพื่อไม่ให้หายเมื่อกดปุ่ม
if "products" not in st.session_state:
    st.session_state.products = []

tab1, tab2 = st.tabs(["💰 คำนวณสินค้าชิ้นเดียว", "📦 รายการสินค้าทั้งร้าน"])

# ================= แท็บที่ 1: คำนวณสินค้าชิ้นเดียว =================
with tab1:
    st.subheader("กรอกข้อมูลสินค้า")

    platform = st.selectbox("ช่องทางขาย", list(PLATFORMS.keys()))
    fee_percent = st.number_input(
        "ค่าธรรมเนียมแพลตฟอร์ม (% ของราคาขาย)",
        min_value=0.0, max_value=50.0,
        value=PLATFORMS[platform], step=0.5,
        key=f"fee_{platform}",
    )

    col1, col2 = st.columns(2)
    with col1:
        cost = st.number_input("ต้นทุนสินค้า (บาท/ชิ้น)", min_value=0.0, value=100.0, step=1.0)
        pack = st.number_input("ค่าแพ็คของ (บาท/ชิ้น)", min_value=0.0, value=5.0, step=1.0)
    with col2:
        ad = st.number_input("ค่าโฆษณาเฉลี่ย (บาท/ชิ้น)", min_value=0.0, value=0.0, step=1.0)
        price = st.number_input("ราคาขายที่ตั้งไว้ (บาท)", min_value=0.0, value=200.0, step=1.0)

    st.markdown("**ค่าส่งที่ร้านเป็นผู้จ่าย**")
    ship_mode = st.radio(
        "วิธีใส่ค่าส่ง",
        ["กรอกเอง", "คำนวณจากน้ำหนักพัสดุ"],
        horizontal=True,
    )

    ship = 0.0
    ship_ok = True
    if ship_mode == "กรอกเอง":
        ship = st.number_input("ค่าส่ง (บาท)", min_value=0.0, value=0.0, step=1.0)
    else:
        weight = st.number_input("น้ำหนักพัสดุ (กรัม)", min_value=1, value=300, step=50)
        rate = find_shipping_rate(weight)
        if rate is None:
            ship_ok = False
            max_w = SHIPPING_RATES[-1][0]
            st.error(f"น้ำหนักเกิน {max_w:,} กรัม ไม่มีในตารางค่าส่ง")
        else:
            ship = float(rate)
            st.info(f"ค่าส่งตามตาราง: {ship:,.0f} บาท")

    target = st.slider("กำไรที่ต้องการ (% ของราคาขาย)", 5, 60, 30)

    if st.button("คำนวณ", type="primary"):
        # ตรวจสอบความถูกต้องของข้อมูลก่อนคำนวณ
        if cost <= 0 or price <= 0:
            st.error("กรุณากรอกต้นทุนและราคาขายให้มากกว่า 0")
        elif not ship_ok:
            st.error("กรุณาแก้ไขน้ำหนักพัสดุก่อนคำนวณ")
        else:
            st.divider()
            st.subheader("ผลการคำนวณ")
            result = calculate_profit(price, cost, pack, ship, ad, fee_percent)
            show_result(result, price)

            suggest = recommend_price(cost, pack, ship, ad, fee_percent, target)
            if suggest is None:
                st.error("เป้ากำไรสูงเกินไป เมื่อรวมค่าธรรมเนียมแล้วเกิน 100% ลองลดเป้ากำไรลง")
            else:
                st.success(f"💡 ถ้าต้องการกำไร {target}% ควรตั้งราคาขายอย่างน้อย **{suggest:,.2f} บาท**")

            st.markdown("**รายละเอียดต้นทุนต่อชิ้น**")
            detail = pd.DataFrame({
                "รายการ": ["ต้นทุนสินค้า", "ค่าแพ็ค", "ค่าส่ง", "ค่าโฆษณา", "ค่าธรรมเนียมแพลตฟอร์ม"],
                "จำนวนเงิน (บาท)": [cost, pack, ship, ad, result["fee"]],
            })
            st.dataframe(detail, hide_index=True, width="stretch")

# ================= แท็บที่ 2: รายการสินค้าทั้งร้าน =================
with tab2:
    st.subheader("เพิ่มสินค้าเข้ารายการ")
    st.caption("ใช้ค่าธรรมเนียมและช่องทางขายจากแท็บแรก")

    with st.form("add_form", clear_on_submit=True):
        name = st.text_input("ชื่อสินค้า")
        f1, f2 = st.columns(2)
        with f1:
            p_price = st.number_input("ราคาขาย (บาท)", min_value=0.0, step=1.0)
            p_cost = st.number_input("ต้นทุนสินค้า (บาท)", min_value=0.0, step=1.0)
        with f2:
            p_other = st.number_input("ค่าแพ็ค+ค่าส่ง+โฆษณา รวม (บาท/ชิ้น)", min_value=0.0, step=1.0)
            p_qty = st.number_input("จำนวนที่ขายได้ต่อเดือน (ชิ้น)", min_value=1, value=10, step=1)
        submitted = st.form_submit_button("➕ เพิ่มสินค้า")

    if submitted:
        existing = [p["ชื่อสินค้า"] for p in st.session_state.products]
        errors = validate_product(name, p_price, p_cost, existing)
        if errors:
            for e in errors:
                st.error(e)
        else:
            r = calculate_profit(p_price, p_cost, p_other, 0, 0, fee_percent)
            st.session_state.products.append({
                "ชื่อสินค้า": name.strip(),
                "ราคาขาย": p_price,
                "ต้นทุนรวม": round(r["total_cost"], 2),
                "กำไร/ชิ้น": round(r["profit"], 2),
                "จำนวน/เดือน": int(p_qty),
                "กำไร/เดือน": round(r["profit"] * p_qty, 2),
            })
            st.success(f"เพิ่ม '{name.strip()}' เรียบร้อย")

    st.divider()
    st.subheader("สรุปทั้งร้าน")

    if len(st.session_state.products) == 0:
        st.info("ยังไม่มีสินค้าในรายการ")
    else:
        # วนลูปรวมยอดและหาสินค้าที่ขาดทุน
        total_profit = 0
        total_sales = 0
        loss_items = []
        for p in st.session_state.products:
            total_profit += p["กำไร/เดือน"]
            total_sales += p["ราคาขาย"] * p["จำนวน/เดือน"]
            if p["กำไร/ชิ้น"] < 0:
                loss_items.append(p["ชื่อสินค้า"])

        df = pd.DataFrame(st.session_state.products)
        st.dataframe(df, hide_index=True, width="stretch")

        m1, m2, m3 = st.columns(3)
        m1.metric("ยอดขายรวม/เดือน", f"{total_sales:,.0f} บาท")
        m2.metric("กำไรรวม/เดือน", f"{total_profit:,.0f} บาท")
        m3.metric("จำนวนสินค้า", f"{len(df)} รายการ")

        if loss_items:
            st.error("⚠️ สินค้าที่ขาดทุน: " + ", ".join(loss_items))
        else:
            st.success("สินค้าทุกชิ้นมีกำไร 🎉")

        st.markdown("**กราฟกำไรต่อเดือนของแต่ละสินค้า**")
        st.bar_chart(df.set_index("ชื่อสินค้า")["กำไร/เดือน"])

        # ลบสินค้า
        del_name = st.selectbox("เลือกสินค้าที่ต้องการลบ", df["ชื่อสินค้า"].tolist())
        d1, d2 = st.columns(2)
        if d1.button("🗑️ ลบสินค้านี้"):
            st.session_state.products = [
                p for p in st.session_state.products if p["ชื่อสินค้า"] != del_name
            ]
            st.rerun()
        if d2.button("ล้างรายการทั้งหมด"):
            st.session_state.products = []
            st.rerun()
