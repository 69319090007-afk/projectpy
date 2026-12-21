"""สรุปรายเดือน และค่าใช้จ่ายรายเดือน"""
import pandas as pd
import streamlit as st

import daily
import store


def render():
    sales, expenses = st.session_state.sales, st.session_state.expenses
    months = sorted({f"{s['วันที่']:%Y-%m}" for s in sales} | {e["month"] for e in expenses}
                    | {f"{pd.Timestamp.today():%Y-%m}"}, reverse=True)
    month = st.selectbox("เดือน", months, format_func=lambda m: f"{m[5:]}/{m[:4]}")

    st.markdown("**🧾 ค่าใช้จ่ายรายเดือน** (ค่าเช่า ค่าเน็ต ฯลฯ ไม่ต้องใส่ค่าที่คิดต่อชิ้นแล้ว)")
    table = pd.DataFrame([{"รายการ": e["name"], "บาท": float(e["amount"])} for e in expenses if e["month"] == month],
                         columns=["รายการ", "บาท"]).astype({"รายการ": "str", "บาท": "float"})
    edited = st.data_editor(table, num_rows="dynamic", hide_index=True, width="stretch", key=f"exp_{month}",
                            column_config={"บาท": st.column_config.NumberColumn(min_value=0)})
    if st.button("บันทึกค่าใช้จ่าย"):
        store.save_expenses(month, {str(n).strip(): float(a) for n, a in zip(edited["รายการ"], edited["บาท"])
                                 if pd.notna(n) and str(n).strip() and pd.notna(a)})
        st.rerun()

    spent = sum(float(e["amount"]) for e in expenses if e["month"] == month)
    rows = [s for s in sales if f"{s['วันที่']:%Y-%m}" == month]
    totals = daily.daily_totals(rows) if rows else None
    revenue = totals["ยอดขาย"].sum() if rows else 0
    gross = totals["กำไร"].sum() if rows else 0
    a, b, c = st.columns(3)
    a.metric("ยอดขาย", f"{revenue:,.0f} บาท")
    b.metric("กำไรจากสินค้า", f"{gross:,.0f} บาท")
    c.metric("กำไรหลังหักค่าใช้จ่าย", f"{gross - spent:,.0f} บาท")
    if not rows:
        st.info("เดือนนี้ยังไม่มียอดขาย")
        return
    prev = f"{pd.Period(month, 'M') - 1}"
    old = [s for s in sales if f"{s['วันที่']:%Y-%m}" == prev]
    st.caption(f"บันทึกไว้ {len(totals)} วัน")
    if old:
        before = daily.daily_totals(old)
        st.write(f"ยอดขายเฉลี่ยต่อวันที่บันทึก เทียบเดือนก่อน: "
                 f"**{daily.change_text(totals['ยอดขาย'].mean(), before['ยอดขาย'].mean())} บาท**")
    st.markdown("**🏆 สินค้าขายดี**")
    best = pd.DataFrame(rows).groupby("ชื่อสินค้า")["จำนวน"].sum().sort_values(ascending=False).head(10)
    st.dataframe(best.reset_index(), hide_index=True, width="stretch")
