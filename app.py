# -*- coding: utf-8 -*-
"""
โปรแกรมคำนวณต้นทุนและกำไรร้านค้าออนไลน์ (เวอร์ชัน 2)
รายวิชา: การเขียนโปรแกรมภาษา Python (ปวส.1)
รันด้วยคำสั่ง:  streamlit run app.py

สิ่งที่เพิ่มจากเวอร์ชัน 1
  - บันทึกรายการสินค้าเป็นไฟล์ CSV และกู้คืนกลับมาได้ (ข้อมูลไม่หายเมื่อรีเฟรช)
  - ปรับหน้าตา UI/UX ให้ใช้งานง่ายและสวยงามขึ้น
"""

import io
import math
from datetime import date

import streamlit as st
import pandas as pd

import daily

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

# คอลัมน์ของไฟล์บันทึกข้อมูลสินค้า
PRODUCT_COLUMNS = ["ชื่อสินค้า", "ราคาขาย", "ต้นทุนรวม", "กำไร/ชิ้น", "จำนวน/เดือน", "กำไร/เดือน"]
REQUIRED_COLUMNS = ["ชื่อสินค้า", "ราคาขาย", "ต้นทุนรวม", "จำนวน/เดือน"]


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
    return math.ceil(fixed_cost / rate * 100 - 1e-6) / 100  # ปัดขึ้น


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


def get_status(result):
    """แปลผลกำไรเป็นระดับ (ใช้เลือกสีและข้อความของการ์ดผลลัพธ์)"""
    margin = round(result["margin"], 6)
    if result["profit"] < 0:
        return "bad", "❌", "ขาดทุน!", "ราคาขายต่ำกว่าต้นทุนรวม ควรปรับราคาหรือลดค่าใช้จ่าย"
    elif margin < 10:
        return "warn", "⚠️", "กำไรน้อยมาก", "ต่ำกว่า 10% เสี่ยงขาดทุนถ้ามีค่าใช้จ่ายเพิ่ม"
    elif margin < 30:
        return "ok", "🙂", "กำไรพอใช้", "อยู่ในเกณฑ์ปานกลาง (10–30%)"
    else:
        return "good", "✅", "กำไรดีมาก", "อัตรากำไร 30% ขึ้นไป"


def cost_bar_html(price, items, profit):
    """สร้างแถบสีแสดงสัดส่วนว่าราคาขายถูกแบ่งไปที่ไหนบ้าง"""
    total_cost = sum(amount for _, amount, _ in items)
    base = max(price, total_cost)
    segments = list(items)
    if profit > 0:
        segments.append(("กำไร", profit, "#22c55e"))

    bar = ""
    legend = ""
    for label, amount, color in segments:
        if amount <= 0:
            continue
        width = amount / base * 100
        bar += (f'<div style="width:{width:.2f}%;background:{color}" '
                f'title="{label}: {amount:,.2f} บาท"></div>')
        legend += (f'<span class="legend-item"><i style="background:{color}"></i>'
                   f'{label} {amount:,.2f}</span>')
    return f'<div class="cost-bar">{bar}</div><div class="legend">{legend}</div>'


def show_result(result, price):
    """แสดงผลลัพธ์กำไร พร้อมแปลผลด้วยเงื่อนไข"""
    level, icon, title, note = get_status(result)
    st.markdown(
        f'<div class="result-card {level}">'
        f'<div class="result-label">กำไรต่อชิ้น</div>'
        f'<div class="result-value">{result["profit"]:,.2f} <small>บาท</small></div>'
        f'<div class="result-note">{icon} <b>{title}</b> — {note}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ----- ฟังก์ชันบันทึก / กู้คืนข้อมูล -----

def products_to_csv(products):
    """แปลงรายการสินค้าเป็นข้อความ CSV (คืนค่าว่างถ้าไม่มีสินค้า)"""
    if len(products) == 0:
        return ""
    return pd.DataFrame(products, columns=PRODUCT_COLUMNS).to_csv(index=False)


def read_csv_bytes(data):
    """อ่านไฟล์ CSV โดยลองหลาย encoding (Excel ไทยบางเครื่องเซฟเป็น cp874)"""
    for enc in ("utf-8-sig", "cp874"):
        try:
            return pd.read_csv(io.BytesIO(data), encoding=enc, dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            continue
    return None


def parse_products(df, existing_names):
    """ตรวจสอบข้อมูลจากไฟล์ทีละแถว คืนค่า (สินค้าที่ถูกต้อง, ข้อความผิดพลาด)"""
    valid = []
    errors = []

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        errors.append("ไฟล์ไม่มีคอลัมน์: " + ", ".join(missing))
        return valid, errors

    seen = list(existing_names)
    for i, row in df.iterrows():
        line = i + 2  # แถวที่ 1 คือหัวตาราง
        name = str(row["ชื่อสินค้า"]).strip() if pd.notna(row["ชื่อสินค้า"]) else ""
        price = pd.to_numeric(str(row["ราคาขาย"]).replace(",", ""), errors="coerce")
        cost = pd.to_numeric(str(row["ต้นทุนรวม"]).replace(",", ""), errors="coerce")
        qty = pd.to_numeric(str(row["จำนวน/เดือน"]).replace(",", ""), errors="coerce")

        if name == "":
            errors.append(f"แถว {line}: ชื่อสินค้าว่าง")
        elif name in seen:
            errors.append(f"แถว {line}: ชื่อ '{name}' ซ้ำ จึงข้ามไป")
        elif not math.isfinite(price) or price <= 0:
            errors.append(f"แถว {line}: ราคาขายไม่ถูกต้อง")
        elif not math.isfinite(cost) or cost <= 0:
            errors.append(f"แถว {line}: ต้นทุนรวมไม่ถูกต้อง")
        elif not math.isfinite(qty) or qty < 1 or qty % 1 != 0:
            errors.append(f"แถว {line}: จำนวน/เดือนไม่ถูกต้อง")
        else:
            profit = float(price) - float(cost)
            valid.append({
                "ชื่อสินค้า": name,
                "ราคาขาย": float(price),
                "ต้นทุนรวม": round(float(cost), 2),
                "กำไร/ชิ้น": round(profit, 2),
                "จำนวน/เดือน": int(qty),
                "กำไร/เดือน": round(profit * int(qty), 2),
            })
            seen.append(name)
    return valid, errors


def mark_saved(csv_text):
    """เรียกเมื่อกดปุ่มดาวน์โหลด เพื่อจำว่าข้อมูลล่าสุดถูกบันทึกแล้ว"""
    st.session_state.last_saved = csv_text


# ---------------------------------------------------------------
# ส่วนที่ 3: หน้าเว็บ (Streamlit)
# ---------------------------------------------------------------

st.set_page_config(page_title="คำนวณต้นทุนร้านออนไลน์", page_icon="🛒")

# ----- ตกแต่งหน้าตา (CSS) ใช้ได้ทั้งโหมดสว่างและโหมดมืด -----
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Prompt:wght@400;500;600&display=swap');
.stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5,
.stApp button, .stApp input, .stApp textarea, .stApp li { font-family: 'Prompt', sans-serif; }
.block-container { max-width: 760px; padding-top: 2rem; }

.hero { color: #fff;
  padding: 1.6rem 1.5rem; border-radius: 18px; margin-bottom: 1.2rem;
 }
.hero-title { font-size: 1.7rem; font-weight: 600; line-height: 1.3; }
.hero-sub { opacity: .95; margin-top: .3rem; font-size: .98rem; }

div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
.section-title { font-weight: 600; font-size: 1.05rem; margin-bottom: .2rem; }

.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  border-radius: 10px; font-weight: 500; padding: .5rem 1.2rem; }
.stButton > button[kind="primary"] { width: 100%; padding: .7rem; font-size: 1.05rem; }

div[data-testid="stMetric"] { background: rgba(128,128,128,.09); border: 1px solid rgba(128,128,128,.22);
  padding: .8rem 1rem; border-radius: 12px; }

.result-card { border-radius: 16px; padding: 1.2rem 1.4rem; margin: .4rem 0 1rem 0;
  background: rgba(128,128,128,.09); border-left: 8px solid #999; }
.result-card.good { border-left-color: #16a34a; background: rgba(34,197,94,.12); }
.result-card.ok   { border-left-color: #2563eb; background: rgba(59,130,246,.12); }
.result-card.warn { border-left-color: #d97706; background: rgba(245,158,11,.14); }
.result-card.bad  { border-left-color: #dc2626; background: rgba(239,68,68,.14); }
.result-label { font-size: .9rem; opacity: .75; }
.result-value { font-size: 2.4rem; font-weight: 600; line-height: 1.2; }
.result-value small { font-size: 1rem; font-weight: 400; opacity: .75; }
.result-note { margin-top: .3rem; }

.cost-bar { display: flex; height: 18px; border-radius: 9px; overflow: hidden;
  background: rgba(128,128,128,.2); margin: .4rem 0 .6rem 0; }
.legend { display: flex; flex-wrap: wrap; gap: .4rem 1rem; font-size: .88rem; }
.legend-item i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }

.chip { display: inline-block; padding: .35rem .8rem; border-radius: 999px; font-size: .92rem; font-weight: 500; }
.chip.saved   { background: rgba(34,197,94,.18);  color: #16a34a; }
.chip.unsaved { background: rgba(245,158,11,.20); color: #d97706; }
.chip.empty   { background: rgba(128,128,128,.15); }
.footer { text-align:center; opacity:.55; font-size:.85rem; margin-top:2rem; }
.stTabs [role="tablist"] { gap:.4rem; }
.stTabs [role="tab"] { padding:.5rem .9rem; }
div[data-testid="stVerticalBlockBorderWrapper"] { background:#fff; }
.hero { background:#1F2A44; border-bottom:6px solid #F97316; box-shadow:none; }
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="hero">'
    '<div class="hero-title">🛒 คำนวณต้นทุนและกำไรร้านออนไลน์</div>'
    '<div class="hero-sub">ช่วยให้แม่ค้า-พ่อค้าออนไลน์รู้ว่า ขายแล้วได้กำไรจริงหรือไม่ '
    'และควรตั้งราคาเท่าไร</div></div>',
    unsafe_allow_html=True,
)

# ค่าเริ่มต้นของ session_state
if "products" not in st.session_state:
    st.session_state.products = []
if "last_saved" not in st.session_state:
    st.session_state.last_saved = ""      # ข้อมูลล่าสุดที่ผู้ใช้บันทึกเป็นไฟล์แล้ว
if "calculated" not in st.session_state:
    st.session_state.calculated = False
if "uploader_ver" not in st.session_state:
    st.session_state.uploader_ver = 0
if "flash" not in st.session_state:
    st.session_state.flash = None

tab3, tab1, tab2 = st.tabs(["📅 ยอดขายรายวัน", "💰 คำนวณราคา", "📦 สินค้าทั้งร้าน"])

# ================= แท็บที่ 1: คำนวณสินค้าชิ้นเดียว =================
with tab1:
    with st.container(border=True):
        st.markdown('<div class="section-title">🏪 ช่องทางขาย</div>', unsafe_allow_html=True)
        platform = st.selectbox("ช่องทางขาย", list(PLATFORMS.keys()), label_visibility="collapsed")
        fee_percent = st.number_input(
            "ค่าธรรมเนียมแพลตฟอร์ม (% ของราคาขาย)",
            min_value=0.0, max_value=50.0,
            value=PLATFORMS[platform], step=0.5,
            key=f"fee_{platform}",
            help="แก้ตัวเลขได้ตามที่แพลตฟอร์มเก็บจริง",
        )

    with st.container(border=True):
        st.markdown('<div class="section-title">📦 ต้นทุนและราคาสินค้า</div>', unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            cost = st.number_input("ต้นทุนสินค้า (บาท/ชิ้น)", min_value=0.0, value=100.0, step=1.0, key="cost")
            pack = st.number_input("ค่าแพ็คของ (บาท/ชิ้น)", min_value=0.0, value=5.0, step=1.0, key="pack")
        with col2:
            ad = st.number_input("ค่าโฆษณาเฉลี่ย (บาท/ชิ้น)", min_value=0.0, value=0.0, step=1.0, key="ad")
            price = st.number_input("ราคาขายที่ตั้งไว้ (บาท)", min_value=0.0, value=200.0, step=1.0, key="price")

    with st.container(border=True):
        st.markdown('<div class="section-title">🚚 ค่าส่งที่ร้านเป็นผู้จ่าย</div>', unsafe_allow_html=True)
        ship_mode = st.radio(
            "วิธีใส่ค่าส่ง",
            ["กรอกเอง", "คำนวณจากน้ำหนักพัสดุ"],
            horizontal=True,
            label_visibility="collapsed",
        )

        ship = 0.0
        ship_ok = True
        if ship_mode == "กรอกเอง":
            ship = st.number_input("ค่าส่ง (บาท)", min_value=0.0, value=st.session_state.get("ship_keep", 0.0), step=1.0, key="ship")
            st.session_state.ship_keep = ship
        else:
            weight = st.number_input("น้ำหนักพัสดุ (กรัม)", min_value=1, value=300, step=50, key="weight")
            rate = find_shipping_rate(weight)
            if rate is None:
                ship_ok = False
                max_w = SHIPPING_RATES[-1][0]
                st.error(f"น้ำหนักเกิน {max_w:,} กรัม ไม่มีในตารางค่าส่ง")
            else:
                ship = float(rate)
                st.info(f"ค่าส่งตามตาราง: {ship:,.0f} บาท")
            with st.expander("ดูตารางค่าส่งทั้งหมด"):
                rate_rows = []
                for max_weight, rate_price in SHIPPING_RATES:
                    rate_rows.append({"น้ำหนักไม่เกิน (กรัม)": max_weight, "ค่าส่ง (บาท)": rate_price})
                st.dataframe(pd.DataFrame(rate_rows), hide_index=True, width="stretch")

    target = st.slider("🎯 กำไรที่ต้องการ (% ของราคาขาย)", 5, 60, 30, key="target")

    if st.button("คำนวณ", type="primary", key="calc_btn"):
        st.session_state.calculated = True

    # หลังกดคำนวณแล้ว ผลลัพธ์จะอัปเดตทันทีเมื่อแก้ตัวเลข ไม่ต้องกดซ้ำ
    if st.session_state.calculated:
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

            breakeven = recommend_price(cost, pack, ship, ad, fee_percent, 0)
            m1, m2, m3 = st.columns(3)
            m1.metric("ต้นทุนรวมต่อชิ้น", f"{result['total_cost']:,.2f} บาท")
            m2.metric("อัตรากำไร", f"{result['margin']:.1f} %")
            if breakeven is not None:
                m3.metric("ราคาคุ้มทุน", f"{breakeven:,.2f} บาท", help="ขายต่ำกว่านี้เริ่มขาดทุน")

            suggest = recommend_price(cost, pack, ship, ad, fee_percent, target)
            if suggest is None:
                st.error("เป้ากำไรสูงเกินไป เมื่อรวมค่าธรรมเนียมแล้วเกิน 100% ลองลดเป้ากำไรลง")
            else:
                st.success(f"💡 ถ้าต้องการกำไร {target}% ควรตั้งราคาขายอย่างน้อย **{suggest:,.2f} บาท**")

            st.markdown("**ราคาขายถูกแบ่งไปที่ไหนบ้าง**")
            st.markdown(
                cost_bar_html(price, [
                    ("ต้นทุนสินค้า", cost, "#6366f1"),
                    ("ค่าแพ็ค", pack, "#14b8a6"),
                    ("ค่าส่ง", ship, "#f59e0b"),
                    ("ค่าโฆษณา", ad, "#ec4899"),
                    ("ค่าธรรมเนียม", result["fee"], "#94a3b8"),
                ], result["profit"]),
                unsafe_allow_html=True,
            )

            with st.expander("ดูรายละเอียดต้นทุนต่อชิ้น"):
                detail = pd.DataFrame({
                    "รายการ": ["ต้นทุนสินค้า", "ค่าแพ็ค", "ค่าส่ง", "ค่าโฆษณา", "ค่าธรรมเนียมแพลตฟอร์ม"],
                    "จำนวนเงิน (บาท)": [cost, pack, ship, ad, result["fee"]],
                })
                st.dataframe(detail, hide_index=True, width="stretch")

# ================= แท็บที่ 2: รายการสินค้าทั้งร้าน =================
with tab2:
    # ข้อความแจ้งผลจากการนำเข้าไฟล์ (แสดงครั้งเดียว)
    if st.session_state.flash is not None:
        level, text = st.session_state.flash
        if level == "success":
            st.success(text)
        else:
            st.warning(text)
        st.session_state.flash = None

    # ----- แผงบันทึก / กู้คืนข้อมูล -----
    csv_text = products_to_csv(st.session_state.products)
    has_data = csv_text != ""
    is_saved = csv_text == st.session_state.last_saved

    with st.container(border=True):
        st.markdown('<div class="section-title">💾 บันทึกและกู้คืนข้อมูล</div>', unsafe_allow_html=True)
        s1, s2 = st.columns([3, 2], vertical_alignment="center")
        with s1:
            if not has_data:
                st.markdown('<span class="chip empty">ยังไม่มีข้อมูลสินค้า</span>', unsafe_allow_html=True)
            elif is_saved:
                st.markdown('<span class="chip saved">✓ บันทึกไฟล์ล่าสุดแล้ว</span>', unsafe_allow_html=True)
            else:
                st.markdown('<span class="chip unsaved">● ยังไม่ได้บันทึกไฟล์</span>', unsafe_allow_html=True)
        with s2:
            st.download_button(
                "⬇️ บันทึกเป็นไฟล์",
                data=csv_text.encode("utf-8-sig"),
                file_name=f"shop_products_{date.today().isoformat()}.csv",
                mime="text/csv",
                disabled=not has_data,
                on_click=mark_saved,
                args=(csv_text,),
                width="stretch",
            )
        if has_data and not is_saved:
            st.caption("⚠️ ข้อมูลอยู่ในหน้านี้เท่านั้น ถ้ารีเฟรชหรือปิดหน้าเว็บ ข้อมูลจะหาย "
                       "กด “บันทึกเป็นไฟล์” เก็บไว้ก่อน แล้วนำกลับมาใส่ใหม่ได้ภายหลัง")
        elif not has_data:
            st.caption("เคยบันทึกไฟล์ไว้แล้ว? เปิดหัวข้อด้านล่างเพื่อนำข้อมูลกลับมา")

        with st.expander("📂 กู้คืนข้อมูลจากไฟล์ที่เคยบันทึก"):
            uploaded = st.file_uploader(
                "เลือกไฟล์ .csv",
                type=["csv"],
                key=f"uploader_{st.session_state.uploader_ver}",
            )
            import_mode = st.radio(
                "วิธีนำเข้า",
                ["รวมกับรายการที่มีอยู่ (ข้ามชื่อซ้ำ)", "แทนที่รายการทั้งหมด"],
                key="import_mode",
            )
            if st.button("นำเข้าข้อมูล", disabled=uploaded is None, key="import_btn"):
                try:
                    df_in = read_csv_bytes(uploaded.getvalue())
                except (pd.errors.EmptyDataError, pd.errors.ParserError):
                    df_in = None

                if df_in is None:
                    st.error("อ่านไฟล์ไม่ได้ กรุณาเลือกไฟล์ .csv ที่บันทึกจากโปรแกรมนี้")
                else:
                    replace_all = import_mode == "แทนที่รายการทั้งหมด"
                    had_old = bool(st.session_state.products) and not replace_all
                    existing = [] if replace_all else [p["ชื่อสินค้า"] for p in st.session_state.products]
                    valid, errors = parse_products(df_in, existing)

                    if len(valid) == 0:
                        st.error("ไม่พบข้อมูลที่นำเข้าได้")
                        for e in errors[:5]:
                            st.write("- " + e)
                    else:
                        if replace_all:
                            st.session_state.products = valid
                        else:
                            st.session_state.products = st.session_state.products + valid
                        # ข้อมูลที่เพิ่งนำเข้ามาตรงกับไฟล์ จึงถือว่าบันทึกแล้ว
                        if not had_old:
                            st.session_state.last_saved = products_to_csv(st.session_state.products)

                        msg = f"นำเข้าสำเร็จ {len(valid)} รายการ"
                        if errors:
                            msg += f" (ข้าม {len(errors)} แถว)\n\n" + "\n".join("- " + e for e in errors[:5])
                        st.session_state.flash = ("warning" if errors else "success", msg)
                        st.session_state.uploader_ver += 1
                        st.rerun()

    # ----- ฟอร์มเพิ่มสินค้า -----
    with st.container(border=True):
        st.markdown('<div class="section-title">➕ เพิ่มสินค้าเข้ารายการ</div>', unsafe_allow_html=True)
        st.caption(f"ใช้ค่าธรรมเนียม {fee_percent:.1f}% ({platform}) จากแท็บแรก")

        with st.form("add_form", clear_on_submit=True):
            name = st.text_input("ชื่อสินค้า")
            f1, f2 = st.columns(2)
            with f1:
                p_price = st.number_input("ราคาขาย (บาท)", min_value=0.0, step=1.0)
                p_cost = st.number_input("ต้นทุนสินค้า (บาท)", min_value=0.0, step=1.0)
            with f2:
                p_other = st.number_input("ค่าแพ็ค+ค่าส่ง+โฆษณา รวม (บาท/ชิ้น)", min_value=0.0, step=1.0)
                p_qty = st.number_input("จำนวนที่ขายได้ต่อเดือน (ชิ้น)", min_value=1, value=10, step=1)
            submitted = st.form_submit_button("เพิ่มสินค้า", type="primary")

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
                st.rerun()

    # ----- สรุปทั้งร้าน -----
    st.subheader("สรุปทั้งร้าน")

    if len(st.session_state.products) == 0:
        st.info("🛍️ ยังไม่มีสินค้าในรายการ เริ่มต้นด้วยการเพิ่มสินค้าด้านบน หรือกู้คืนจากไฟล์ที่เคยบันทึก")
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

        m1, m2, m3 = st.columns(3)
        m1.metric("ยอดขายรวม/เดือน", f"{total_sales:,.0f} บาท")
        m2.metric("กำไรรวม/เดือน", f"{total_profit:,.0f} บาท")
        m3.metric("จำนวนสินค้า", f"{len(df)} รายการ")

        if loss_items:
            st.error("⚠️ สินค้าที่ขาดทุน: " + ", ".join(loss_items))
        else:
            st.success("สินค้าทุกชิ้นมีกำไร 🎉")

        st.dataframe(
            df,
            hide_index=True,
            width="stretch",
            column_config={
                "ราคาขาย": st.column_config.NumberColumn(format="%.2f"),
                "ต้นทุนรวม": st.column_config.NumberColumn(format="%.2f"),
                "กำไร/ชิ้น": st.column_config.NumberColumn(format="%.2f"),
                "กำไร/เดือน": st.column_config.NumberColumn(format="%.2f"),
            },
        )

        st.markdown("**กราฟกำไรต่อเดือนของแต่ละสินค้า**")
        st.bar_chart(df.set_index("ชื่อสินค้า")["กำไร/เดือน"], color="#F97316")

        # ลบสินค้า
        with st.container(border=True):
            st.markdown('<div class="section-title">🗑️ จัดการรายการ</div>', unsafe_allow_html=True)
            del_name = st.selectbox("เลือกสินค้าที่ต้องการลบ", df["ชื่อสินค้า"].tolist())
            if st.button("ลบสินค้านี้", key="del_btn"):
                st.session_state.products = [
                    p for p in st.session_state.products if p["ชื่อสินค้า"] != del_name
                ]
                st.rerun()

            confirm_clear = st.checkbox("ยืนยันว่าต้องการล้างรายการทั้งหมด", key="confirm_clear")
            if st.button("ล้างรายการทั้งหมด", disabled=not confirm_clear, key="clear_btn"):
                st.session_state.products = []
                st.rerun()

with tab3:
    daily.render(st.session_state.products)

st.markdown('<div class="footer">โปรเจครายวิชาการเขียนโปรแกรมภาษา Python • ปวส.1</div>',
            unsafe_allow_html=True)
