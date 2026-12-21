"""เก็บข้อมูลในหน้าเว็บ และสำรอง/กู้คืนทั้งหมดด้วยไฟล์ .json ไฟล์เดียว"""
import json
import math
from datetime import date

import streamlit as st


def product(name, price, cost, qty):
    profit = price - cost
    return {"ชื่อสินค้า": name, "ราคาขาย": price, "ต้นทุนรวม": cost, "กำไร/ชิ้น": round(profit, 2),
            "จำนวน/เดือน": qty, "กำไร/เดือน": round(profit * qty, 2)}


def init():
    for key in ("products", "sales", "expenses"):
        st.session_state.setdefault(key, [])
    st.session_state.setdefault("saved", snapshot())
    st.session_state.setdefault("restore_ver", 0)


def snapshot():
    s = st.session_state
    return json.dumps({"products": s.products, "sales": s.sales, "expenses": s.expenses},
                      ensure_ascii=False, default=str)


def num(x):
    x = float(x)
    if not math.isfinite(x) or x < 0:
        raise ValueError("ตัวเลขไม่ถูกต้อง")
    return x


def parse(data):
    d = json.loads(data.decode("utf-8-sig"))
    return (
        [product(str(p["ชื่อสินค้า"]), num(p["ราคาขาย"]), num(p["ต้นทุนรวม"]), int(num(p["จำนวน/เดือน"])))
         for p in d["products"]],
        [{"วันที่": date.fromisoformat(r["วันที่"]), "ชื่อสินค้า": str(r["ชื่อสินค้า"]), "จำนวน": int(num(r["จำนวน"])),
          "ราคาขาย": num(r["ราคาขาย"]), "ต้นทุนรวม": num(r["ต้นทุนรวม"])} for r in d["sales"]],
        [{"month": str(e["month"]), "name": str(e["name"]), "amount": num(e["amount"])} for e in d["expenses"]])


def save_expenses(month, rows):
    st.session_state.expenses = [e for e in st.session_state.expenses if e["month"] != month] + [
        {"month": month, "name": n, "amount": a} for n, a in rows.items()]


def backup_panel():
    s = st.session_state
    now = snapshot()
    dirty = now != s.saved
    if dirty:
        st.warning("มีข้อมูลที่ยังไม่ได้สำรอง กดดาวน์โหลดก่อนปิดหน้าเว็บ")
    st.download_button("⬇️ สำรองข้อมูลทั้งหมด", now.encode("utf-8"), f"shop_backup_{date.today()}.json",
                       "application/json", type="primary" if dirty else "secondary",
                       on_click=lambda: s.update(saved=now), width="stretch")
    with st.expander("📂 กู้คืนข้อมูล (จะแทนที่ข้อมูลปัจจุบันทั้งหมด)"):
        up = st.file_uploader("ไฟล์สำรอง .json", type=["json"], key=f"restore_{s.restore_ver}")
        if st.button("กู้คืน", disabled=up is None):
            try:
                s.products, s.sales, s.expenses = parse(up.getvalue())
            except (ValueError, KeyError, TypeError):
                st.error("ไฟล์ไม่ถูกต้อง")
            else:
                s.saved = snapshot()
                s.restore_ver += 1
                s.sales_ver = s.get("sales_ver", 0) + 1
                for k in [k for k in s if str(k).startswith("exp_")]:
                    del s[k]
                st.rerun()
