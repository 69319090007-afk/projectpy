# -*- coding: utf-8 -*-
"""แท็บยอดขายรายวัน: บันทึกยอดจริง และดูว่ายอดเพิ่มหรือตก"""
from datetime import date, timedelta

import altair as alt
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


CSS = """<style>
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:.8rem; margin:.4rem 0 .8rem; }
.kpi { background:#fff; border:1px solid #E3E7F0; border-radius:14px; padding:1rem 1.1rem; }
.kpi.main { background:#1F2A44; border-color:#1F2A44; color:#fff; }
.kpi b { display:block; font-size:1.9rem; font-weight:600; line-height:1.3; }
.kpi span { font-size:.9rem; }
.kpi em { display:inline-block; font-style:normal; font-size:.82rem; border-radius:99px; padding:.1rem .6rem;
  background:#EEF0F6; color:#475069; }
.kpi em.up { background:#DCFCE7; color:#166534; } .kpi em.down { background:#FEE2E2; color:#991B1B; }
</style>"""


def shift_day(step):
    st.session_state.day += timedelta(days=step)


def card(label, value, unit, before, main=False):
    if before is None:
        tone, text = "", "ยังไม่มีข้อมูลเมื่อวาน"
    elif value == before:
        tone, text = "", "เท่ากับเมื่อวาน"
    else:
        tone = "up" if value > before else "down"
        text = ("▲ " if value > before else "▼ ") + change_text(value, before) + " จากเมื่อวาน"
    return (f'<div class="kpi{" main" if main else ""}"><span>{label}</span>'
            f'<b>{value:,.0f} {unit}</b><em class="{tone}">{text}</em></div>')


def render(products):
    st.session_state.setdefault("sales", [])
    st.session_state.setdefault("sales_saved", True)
    st.session_state.setdefault("sales_ver", 0)
    st.session_state.setdefault("day", date.today())
    st.markdown(CSS, unsafe_allow_html=True)

    left, mid, right = st.columns([1, 3, 1], vertical_alignment="bottom")
    left.button("◀ วันก่อน", on_click=shift_day, args=(-1,), width="stretch")
    day = mid.date_input("วันที่", key="day", format="DD/MM/YYYY")
    right.button("วันถัดไป ▶", on_click=shift_day, args=(1,), width="stretch")

    if st.session_state.sales:
        show_summary(st.session_state.sales, day)
    entry_table(products, day)
    if st.session_state.sales:
        show_chart(st.session_state.sales, day)
    backup()


def entry_table(products, day):
    sales = st.session_state.sales
    saved = {s["ชื่อสินค้า"]: s for s in sales if s["วันที่"] == day}
    items = {p["ชื่อสินค้า"]: p for p in products}
    items.update(saved)  # รายการที่บันทึกแล้วใช้ราคาของวันนั้น
    with st.container(border=True):
        st.markdown(f"**✏️ กรอกยอดขายวันที่ {day:%d/%m/%Y}**")
        if not items:
            st.info("เริ่มจากเพิ่มสินค้าในแท็บ “สินค้าทั้งร้าน” หรือกู้คืนไฟล์ด้านล่าง")
            return
        table = pd.DataFrame({
            "สินค้า": list(items),
            "ราคาขาย": [float(i["ราคาขาย"]) for i in items.values()],
            "จำนวนที่ขาย": pd.array([saved[n]["จำนวน"] if n in saved else None for n in items], dtype="Int64"),
        })
        with st.form("day_form", border=False):
            edited = st.data_editor(
                table, hide_index=True, width="stretch", disabled=["สินค้า", "ราคาขาย"],
                key=f"ed_{day}_{st.session_state.sales_ver}",
                column_config={"จำนวนที่ขาย": st.column_config.NumberColumn(
                    "✍️ จำนวนที่ขาย (ชิ้น)", min_value=0, step=1)})
            st.caption("แตะช่องจำนวนเพื่อกรอก ใส่ 0 ถ้าขายไม่ได้ เว้นว่างถ้าไม่ต้องการบันทึก")
            if st.form_submit_button("บันทึกยอดของวันนี้", type="primary", width="stretch"):
                rows = [{"วันที่": day, "ชื่อสินค้า": n, "จำนวน": int(q),
                         "ราคาขาย": items[n]["ราคาขาย"], "ต้นทุนรวม": items[n]["ต้นทุนรวม"]}
                        for n, q in zip(edited["สินค้า"], edited["จำนวนที่ขาย"]) if pd.notna(q)]
                st.session_state.sales = [s for s in sales if s["วันที่"] != day] + rows
                st.session_state.sales_saved = False
                st.session_state.sales_ver += 1
                st.toast("บันทึกยอดแล้ว อย่าลืมดาวน์โหลดไฟล์เก็บไว้", icon="✅")
                st.rerun()


def show_chart(sales, day):
    totals = daily_totals(sales)
    with st.container(border=True):
        st.markdown("**📊 ยอดขายและกำไรรายวัน**")
        days = st.radio("ช่วงกราฟ", [7, 14, 30], horizontal=True, label_visibility="collapsed",
                        format_func=lambda d: f"{d} วัน")
        span = [day - timedelta(days=i) for i in range(days - 1, -1, -1)]
        labels = [f"{d:%d/%m}" for d in span]
        data = totals[["ยอดขาย", "กำไร"]].reindex(span)
        data["วัน"] = labels
        data = data.melt("วัน", var_name="ประเภท", value_name="บาท").dropna()
        chart = alt.Chart(data).mark_bar(cornerRadiusEnd=4).encode(
            x=alt.X("วัน:N", scale=alt.Scale(domain=labels), title=None),
            xOffset=alt.XOffset("ประเภท:N", sort=["ยอดขาย", "กำไร"]),
            y=alt.Y("บาท:Q", title="บาท"),
            color=alt.Color("ประเภท:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=["ยอดขาย", "กำไร"], range=["#F97316", "#0F766E"])),
            tooltip=["วัน", "ประเภท", alt.Tooltip("บาท:Q", format=",.0f")])
        st.altair_chart(chart, width="stretch")


def backup():
    sales = st.session_state.sales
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
    if day not in totals.index:
        st.info("วันนี้ยังไม่มีข้อมูล กรอกจำนวนที่ขายในตารางด้านล่าง")
    else:
        prev_day = day - timedelta(days=1)
        prev = totals.loc[prev_day] if prev_day in totals.index else None
        cards = "".join(
            card(k, totals.at[day, k], u, None if prev is None else prev[k], k == "ยอดขาย")
            for k, u in (("ยอดขาย", "บาท"), ("กำไร", "บาท"), ("จำนวน", "ชิ้น")))
        st.markdown(f'<div class="kpis">{cards}</div>', unsafe_allow_html=True)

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
