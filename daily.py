# -*- coding: utf-8 -*-
"""แท็บยอดขายรายวัน: บันทึกยอดจริง และดูว่ายอดเพิ่มหรือตก"""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

COLS = ["วันที่", "ชื่อสินค้า", "จำนวน", "ราคาขาย", "ต้นทุนรวม"]


def read_sales(file):
    """อ่าน CSV ยอดขาย คืนค่า None ถ้าไฟล์ไม่ถูกต้อง"""
    for enc in ("utf-8-sig", "cp874"):
        try:
            file.seek(0)
            df = pd.read_csv(file, encoding=enc, dtype=str, keep_default_na=False)
            df = df[COLS].copy()
            df["วันที่"] = pd.to_datetime(df["วันที่"], format="%Y-%m-%d").dt.date
            for c in COLS[2:]:
                df[c] = pd.to_numeric(df[c].str.replace(",", ""))
                if not df[c].between(0, 1e12).all():
                    return None
            if (df["จำนวน"] % 1 != 0).any():
                return None
            return df.drop_duplicates(["วันที่", "ชื่อสินค้า"], keep="last").to_dict("records")
        except UnicodeDecodeError:
            continue
        except (ValueError, KeyError):
            return None
    return None


def daily_totals(sales):
    df = pd.DataFrame(sales)
    df["ยอดขาย"] = df["จำนวน"] * df["ราคาขาย"]
    df["กำไร"] = df["จำนวน"] * (df["ราคาขาย"] - df["ต้นทุนรวม"])
    return df.groupby("วันที่")[["ยอดขาย", "กำไร", "จำนวน"]].sum()


def change_text(now, before):
    """ข้อความส่วนต่าง พร้อมเปอร์เซ็นต์ (ถ้าฐานเป็น 0 จะไม่คิดเปอร์เซ็นต์)"""
    if before is None:
        return None
    diff = now - before
    pct = f" ({diff / abs(before):+.0%})" if before != 0 else ""
    return f"{diff:+,.0f}{pct}"


def render(products):
    st.session_state.setdefault("sales", [])
    st.session_state.setdefault("sales_saved", True)
    st.session_state.setdefault("sales_ver", 0)
    sales = st.session_state.sales

    day = st.date_input("📅 เลือกวันที่", value=date.today(), format="DD/MM/YYYY")

    with st.container(border=True):
        st.markdown("**➕ บันทึกยอดขาย**")
        if not products:
            st.info("เพิ่มหรือกู้คืนสินค้าในแท็บ “สินค้าทั้งร้าน” ก่อน")
        else:
            lookup = {p["ชื่อสินค้า"]: p for p in products}
            with st.form("sale_form", clear_on_submit=True):
                name = st.selectbox("สินค้า", list(lookup))
                qty = st.number_input("จำนวนที่ขายได้ (ชิ้น)", min_value=0, value=1, step=1)
                if st.form_submit_button("บันทึกยอด", type="primary"):
                    # สินค้าเดิมในวันเดิม = แก้ตัวเลขทับ
                    sales[:] = [s for s in sales if (s["วันที่"], s["ชื่อสินค้า"]) != (day, name)]
                    sales.append({"วันที่": day, "ชื่อสินค้า": name, "จำนวน": int(qty),
                                  "ราคาขาย": lookup[name]["ราคาขาย"],
                                  "ต้นทุนรวม": lookup[name]["ต้นทุนรวม"]})
                    st.session_state.sales_saved = False
            st.caption("กรอกสินค้าเดิมในวันเดิมอีกครั้ง จะเป็นการแก้ตัวเลข")

    if sales:
        show_summary(sales, day)

    with st.expander("💾 บันทึก / กู้คืนยอดขายรายวัน", expanded=not sales):
        if sales and not st.session_state.sales_saved:
            st.warning("ยังไม่ได้บันทึกไฟล์ ถ้ารีเฟรชหน้าเว็บ ข้อมูลจะหาย")
        st.download_button(
            "⬇️ บันทึกยอดขายเป็นไฟล์",
            data=pd.DataFrame(sales, columns=COLS).to_csv(index=False).encode("utf-8-sig"),
            file_name=f"daily_sales_{date.today().isoformat()}.csv",
            mime="text/csv", disabled=not sales,
            on_click=lambda: st.session_state.update(sales_saved=True))
        up = st.file_uploader("กู้คืนจากไฟล์ (จะแทนที่ยอดขายทั้งหมด)", type=["csv"],
                              key=f"sales_up_{st.session_state.sales_ver}")
        if st.button("นำเข้ายอดขาย", disabled=up is None):
            rows = read_sales(up)
            if not rows:
                st.error("ไฟล์ไม่ถูกต้อง กรุณาใช้ไฟล์ยอดขายรายวันที่บันทึกจากโปรแกรมนี้")
            else:
                st.session_state.sales = rows
                st.session_state.sales_saved = True
                st.session_state.sales_ver += 1
                st.rerun()


def show_summary(sales, day):
    totals = daily_totals(sales)
    st.subheader(f"สรุปวันที่ {day:%d/%m/%Y}")
    if day not in totals.index:
        st.info("วันนี้ยังไม่มีข้อมูล")
    else:
        prev_day = day - timedelta(days=1)
        prev = totals.loc[prev_day] if prev_day in totals.index else None
        for col, key, unit in zip(st.columns(3), ["ยอดขาย", "กำไร", "จำนวน"], ["บาท", "บาท", "ชิ้น"]):
            now = totals.at[day, key]
            col.metric(key, f"{now:,.0f} {unit}",
                       change_text(now, None if prev is None else prev[key]))
        if prev is None:
            st.caption("ไม่มีข้อมูลเมื่อวาน จึงยังเทียบไม่ได้")
        else:
            st.caption("ลูกศรเทียบกับเมื่อวาน (รวมเฉพาะรายการที่บันทึกไว้)")

        week = totals[(totals.index < day) & (totals.index >= day - timedelta(days=7))]
        if len(week):
            avg = week["ยอดขาย"].mean()
            st.write(f"เทียบค่าเฉลี่ย {len(week)} วันที่มีข้อมูลในช่วง 7 วันก่อนหน้า: "
                     f"ยอดขาย **{change_text(totals.at[day, 'ยอดขาย'], avg)} บาท**")

        # เทียบรายสินค้า เฉพาะตัวที่บันทึกทั้งสองวัน
        now_q = {s["ชื่อสินค้า"]: s["จำนวน"] for s in sales if s["วันที่"] == day}
        old_q = {s["ชื่อสินค้า"]: s["จำนวน"] for s in sales if s["วันที่"] == prev_day}
        diffs = {n: now_q[n] - old_q[n] for n in now_q if n in old_q}
        up = [f"{n} +{d}" for n, d in sorted(diffs.items(), key=lambda x: -x[1]) if d > 0]
        down = [f"{n} {d}" for n, d in sorted(diffs.items(), key=lambda x: x[1]) if d < 0]
        if up:
            st.success("📈 ขายดีขึ้น: " + ", ".join(up))
        if down:
            st.error("📉 ขายลดลง: " + ", ".join(down))

    days = st.radio("ช่วงกราฟ", [7, 30], horizontal=True, format_func=lambda d: f"{d} วัน")
    span = [day - timedelta(days=i) for i in range(days - 1, -1, -1)]
    chart = totals[["ยอดขาย", "กำไร"]].reindex(span)  # วันไม่มีข้อมูลเว้นว่าง ไม่นับเป็น 0
    chart.index = pd.to_datetime(chart.index)
    st.bar_chart(chart, stack=False)

    with st.expander("รายการของวันนี้ / ลบรายการ"):
        rows = [s for s in sales if s["วันที่"] == day]
        if rows:
            st.dataframe(pd.DataFrame(rows, columns=COLS), hide_index=True)
            target = st.selectbox("รายการที่จะลบ", [s["ชื่อสินค้า"] for s in rows])
            if st.button("ลบรายการนี้"):
                st.session_state.sales = [
                    s for s in sales if (s["วันที่"], s["ชื่อสินค้า"]) != (day, target)]
                st.session_state.sales_saved = False
                st.rerun()
