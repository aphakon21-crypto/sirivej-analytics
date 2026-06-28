# src/dashboard/app.py
# -*- coding: utf-8 -*-

# ============================== IMPORTS ==============================

from __future__ import annotations
import os
from pathlib import Path
from datetime import datetime

import hashlib
import pandas as pd
import plotly.express as px
import streamlit as st



import sys, os
from pathlib import Path
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import base64

import requests

def fetch_facebook_comments(post_url: str) -> list[str]:
    """
    ดึงคอมเมนต์จาก Facebook Post
    (ตอนนี้เป็น mock เพื่อทดสอบระบบ)
    """
    # TODO: เชื่อม Facebook Graph API จริงในอนาคต
    return [
        "สินค้าคุณภาพแย่มาก",
        "บริการดี ประทับใจ",
        "เฉย ๆ ยังไม่แน่ใจ",
        "ส่งของช้า ไม่โอเคเลย",
    ]

def export_df_to_gsheet(df, spreadsheet_id: str, worksheet_name: str, clear_first=True):
    # 1. ตั้งค่า scope
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]

    # 2. ดึงข้อมูลจาก st.secrets มาแปลงเป็น Dictionary
    secret_dict = dict(st.secrets["gcp_service_account"])
    
    # บังคับแปลงอักขระ \n ที่อาจจะเพี้ยน ให้กลายเป็นการขึ้นบรรทัดใหม่ที่ถูกต้อง
    if "\\n" in secret_dict["private_key"]:
        secret_dict["private_key"] = secret_dict["private_key"].replace("\\n", "\n")
        
    # นำข้อมูลที่คลีนแล้วไปยืนยันตัวตน
    creds = ServiceAccountCredentials.from_json_keyfile_dict(
        secret_dict, 
        scope
    )
    
    # 3. ทำการเชื่อมต่อและส่งออกข้อมูล
    client = gspread.authorize(creds)
    sh = client.open_by_key(spreadsheet_id)

    try:
        worksheet = sh.worksheet(worksheet_name)
        if clear_first:
           worksheet.clear()
    except gspread.exceptions.WorksheetNotFound:
        worksheet = sh.add_worksheet(title=worksheet_name, rows="100", cols="20")

    # 4. เคลียร์ค่าว่าง (nan) ก่อนส่ง เพื่อไม่ให้ Google Sheets Error
    df_clean = df.fillna("") 
    values = [df_clean.columns.values.tolist()] + df_clean.values.tolist()
    worksheet.update(values)

    return True

def test_gsheet_connection(spreadsheet_url_or_id, worksheet_name=None):
    try:
        # ถ้าเป็น URL → ดึง ID ออกมา
        if "docs.google.com" in spreadsheet_url_or_id:
            spreadsheet_id = spreadsheet_url_or_id.split("/d/")[1].split("/")[0]
        else:
            spreadsheet_id = spreadsheet_url_or_id

        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive"
        ]

        # --- ใช้ st.secrets และดักจับ Error \n (Base64) ---
        secret_dict = dict(st.secrets["gcp_service_account"])
        
        # บังคับแปลงอักขระ \n ให้กลายเป็นการขึ้นบรรทัดใหม่
        if "\\n" in secret_dict["private_key"]:
            secret_dict["private_key"] = secret_dict["private_key"].replace("\\n", "\n")
            
        creds = ServiceAccountCredentials.from_json_keyfile_dict(
            secret_dict, 
            scope
        )
        # -----------------------------------------------------------

        client = gspread.authorize(creds)
        client.open_by_key(spreadsheet_id)

        return True, "เชื่อมต่อ Google Sheets สำเร็จ ✅"

    except Exception as e:
        return False, f"เชื่อมต่อไม่สำเร็จ ❌ : {e}"



# บังคับให้ Python เห็น root ของโปรเจกต์
ROOT = Path(__file__).resolve().parents[2]   # 2 ขั้นเพราะไฟล์อยู่ใน src/dashboard/app.py
sys.path.append(str(ROOT))

# โหลดตัวทำนาย (โมเดลไฮบริด / rule / ML / LLM ได้หมด ตามไฟล์ของเรา)
from src.infer.predictor import predict_smart


# ============================== PAGE CONFIG ==============================
st.set_page_config(
    page_title="Retail Sentiment",
    page_icon="🛍️",
    layout="wide",
)

# เตรียม path หลัก + โฟลเดอร์ข้อมูล
ROOT = Path(__file__).resolve().parents[2]   # project root
# เปลี่ยนการอ้างอิงตำแหน่ง ให้ระบุว่าเอาไว้ในโฟลเดอร์เดียวกับไฟล์ app.py
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# คำสั่งสร้างโฟลเดอร์ (จะทำงานได้ปกติเพราะอยู่ในพื้นที่ที่ได้รับอนุญาตแล้ว)
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH = DATA_DIR / "log.csv"


# ============================== LOAD CSS (UTF-8) ==============================
ddef inject_css(relative_path: str):
    """
    โหลดไฟล์ CSS โดยอิงตำแหน่งจากไฟล์ app.py เป็นหลัก
    """
    # ใช้ Path ปัจจุบันของ app.py เลย ไม่ต้องถอยหลัง 2 ชั้น
    here = Path(__file__).resolve().parent
    css_path = here / relative_path
    
    if not css_path.exists():
        st.warning(f"⚠️ ไม่พบไฟล์ CSS ที่ตำแหน่ง: {css_path}")
        return
        
    css = css_path.read_text(encoding="utf-8", errors="ignore")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

# เรียกใช้ (ตรวจสอบให้แน่ใจว่าโฟลเดอร์ assets อยู่ในระดับเดียวกับ app.py)
inject_css("assets/style.css")

# Tab Animation (เพิ่มคลาสให้คอนเทนเนอร์หลักเพื่อช่วยให้เกิด effect เวลาเปลี่ยนแท็บ)
st.markdown(
    """
    <style>
      .tab-fade-in { animation: tabfade .35s ease both; }
      @keyframes tabfade { from {opacity:0; transform: translateY(6px);} to {opacity:1; transform:none;} }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================== USER AUTH (SHA-256 + SALT) ==============================
def _get_users_from_secrets() -> dict[str, dict]:
    """
    โครงสร้าง .streamlit/secrets.toml ที่คาดหวัง:

    [users.alice]
    display_name = "Alice"
    role  = "admin"
    salt  = "Z3N8Q9"
    hash  = "2e4128bb-7051-40b3-a29b-d1f6699569e8"  # <== sha256((salt + password).encode()).hexdigest()

    [users.bob]
    display_name = "Bob"
    role  = "user"
    salt  = "A1B2C3"
    hash  = "....."
    """
    users = st.secrets.get("users", {})
    return users


def _verify_password(password_plain: str, salt: str, hash_hex: str) -> bool:
    return hashlib.sha256((salt + password_plain).encode("utf-8")).hexdigest() == hash_hex


# ============================== USER AUTH (ปรับโฉมใหม่) ==============================
def login_form():
    # 1. ปรับแต่ง CSS: พื้นหลังภาพ Abstract + กล่องกระจกใส (Glassmorphism)
    st.markdown("""
    <style>
    /* ซ่อนเมนูซ้าย */
    [data-testid="collapsedControl"] { display: none; }
    header { visibility: hidden; }
    
    /* ใส่ภาพพื้นหลัง Abstract โทนสีฟ้า-ขาว */
    [data-testid="stAppViewContainer"] {
        /* คุณสามารถเปลี่ยน URL รูปภาพในวงเล็บด้านล่างนี้เป็นภาพที่คุณต้องการได้ */
        background-image: url("https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=2564&auto=format&fit=crop");
        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }

    /* กล่องฟอร์มแบบกระจก (Glassmorphism) ให้ทะลุเห็นพื้นหลังแบบเบลอๆ */
    [data-testid="stForm"] {
        background: rgba(255, 255, 255, 0.35) !important; /* ปรับความโปร่งใสของกล่อง */
        backdrop-filter: blur(24px) saturate(180%) !important; /* เพิ่มความเบลอของกระจก */
        -webkit-backdrop-filter: blur(24px) saturate(180%) !important;
        border: 1px solid rgba(255, 255, 255, 0.6) !important;
        border-radius: 24px !important;
        padding: 40px !important;
        box-shadow: 0 10px 40px 0 rgba(31, 38, 135, 0.2) !important; /* เพิ่มเงาให้กล่องดูลอยขึ้น */
    }

    /* ตกแต่งปุ่ม Login */
    [data-testid="stFormSubmitButton"] > button {
        background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%) !important;
        color: white !important;
        border-radius: 12px !important;
        border: none !important;
        padding: 10px !important;
        font-weight: 600 !important;
        font-size: 16px !important;
        letter-spacing: 0.5px;
        transition: all 0.3s ease !important;
        margin-top: 15px;
    }
    [data-testid="stFormSubmitButton"] > button:hover {
        transform: translateY(-3px) !important;
        box-shadow: 0 10px 20px rgba(37, 99, 235, 0.4) !important;
        background: linear-gradient(135deg, #0369a1 0%, #1d4ed8 100%) !important;
    }
    
    /* ตกแต่งช่องกรอกข้อความ */
    .stTextInput input {
        border-radius: 10px !important;
        border: 1px solid rgba(255, 255, 255, 0.8) !important;
        background: rgba(255, 255, 255, 0.75) !important;
        padding: 12px 15px !important;
        color: #1e293b !important;
        transition: all 0.3s ease;
    }
    .stTextInput input:focus {
        border-color: #3b82f6 !important;
        background: #ffffff !important;
        box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.2) !important;
    }
    
    /* สีของข้อความด้านในและ Label */
    .stTextInput label, p {
        color: #1e293b !important;
        font-weight: 500 !important;
    }
    </style>
    """, unsafe_allow_html=True)

    # 2. จัดวางเลย์เอาต์ให้อยู่ตรงกลางหน้าจอ
    _, center_col, _ = st.columns([0.25, 0.5, 0.25])
    
    with center_col:
        # ส่วนหัว (โลโก้ + ชื่อระบบ)
        st.markdown("""
        <div style='text-align: center; margin-bottom: 25px; margin-top: 4vh;'>
            <div style='font-size: 60px; margin-bottom: 10px;'>🏥</div>
            <h1 style='color: #0f172a; font-family: "Prompt", sans-serif; font-weight: 800; font-size: 34px; margin-bottom: 5px;'>
                Sirivej Analytics
            </h1>
            <p style='color: #334155; font-size: 15px; font-weight: 400;'>ระบบวิเคราะห์ความคิดเห็นและข้อมูลลูกค้า</p>
        </div>
        """, unsafe_allow_html=True)

        # 3. กล่องฟอร์มกรอกข้อมูล
        with st.form("login_form_modern", clear_on_submit=False):
            st.markdown("<h4 style='text-align: center; margin-bottom: 20px; color: #1e293b; font-weight: 700;'>เข้าสู่ระบบ</h4>", unsafe_allow_html=True)
            
            username = st.text_input("ชื่อผู้ใช้", placeholder="กรอกชื่อผู้ใช้")
            password = st.text_input("รหัสผ่าน", type="password", placeholder="••••••••")
            
            st.markdown("<br>", unsafe_allow_html=True)
            submit = st.form_submit_button("เข้าสู่ระบบ", use_container_width=True)

        # ส่วนท้าย
        st.markdown("""
        <div style='text-align: center; margin-top: 25px;'>
            <p style='color: #475569; font-size: 12px; font-weight: 400;'>© 2026 Customer Sentiment Analysis System</p>
        </div>
        """, unsafe_allow_html=True)

        # 4. ตรวจสอบการ Login
        if submit:
            users = _get_users_from_secrets()
            u = users.get(username)

            if not u:
                st.error("❌ ไม่พบผู้ใช้นี้")
            elif _verify_password(password, u["salt"], u["hash"]):
                st.session_state.auth = {
                    "logged_in": True,
                    "username": username,
                    "display_name": u.get("display_name", username),
                    "role": u.get("role", "user"),
                }
                st.success("✅ เข้าสู่ระบบสำเร็จ! กำลังเข้าสู่หน้าหลัก...")
                st.rerun()
            else:
                st.error("❌ รหัสผ่านไม่ถูกต้อง")

    return False

# ==========================================================
# 📌 เพิ่มฟังก์ชันนี้ต่อท้ายลงไป เพื่อให้ระบบเช็คสถานะการล็อกอิน
# ==========================================================
def require_login():
    if "auth" not in st.session_state or not st.session_state.auth.get("logged_in"):
        login_form()
        st.stop()




# ============================== LOGGING HELPERS ==============================
# ============================== LOGGING HELPERS ==============================
def append_log(text: str, label: str, category: str = "ทั่วไป"):
    row = {"timestamp": datetime.now().isoformat(timespec="seconds"), "text": text, "label": label, "category": category}
    if LOG_PATH.exists():
        df = pd.read_csv(LOG_PATH)
        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    else:
        df = pd.DataFrame([row])
    df.to_csv(LOG_PATH, index=False, encoding="utf-8-sig")

# [เพิ่มใหม่] ฟังก์ชันสำหรับบันทึกข้อมูลจากไฟล์อัปโหลดทีละเยอะๆ เข้าสู่ระบบ
def append_bulk_log(df_bulk: pd.DataFrame):
    if LOG_PATH.exists():
        df = pd.read_csv(LOG_PATH)
        df = pd.concat([df, df_bulk], ignore_index=True)
    else:
        df = df_bulk
    df.to_csv(LOG_PATH, index=False, encoding="utf-8-sig")

def load_log() -> pd.DataFrame:
    if LOG_PATH.exists():
        df = pd.read_csv(LOG_PATH)
        if "date" not in df.columns and "timestamp" in df.columns:
            df["date"] = pd.to_datetime(df["timestamp"]).dt.date.astype(str)
        # ป้องกัน Error หากเปิดอ่านไฟล์ log เก่าที่ยังไม่มีคอลัมน์หมวดหมู่
        if "category" not in df.columns:
            df["category"] = "ทั่วไป"
        return df
    return pd.DataFrame(columns=["timestamp", "text", "label", "category", "date"])

def make_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame({"label": ["pos", "neu", "neg"], "count": [0, 0, 0]})
    cnt = df["label"].value_counts().reindex(["pos", "neu", "neg"], fill_value=0)
    return pd.DataFrame({"label": cnt.index, "count": cnt.values})


# ============================== NAV / HERO ==============================
def banner(page_name):

    banner_map = {
        "analyze": "banner_analyze.png",
        "summary": "banner_summary.png",
        "settings": "banner_settings.png",
        "profile": "banner_profile.png",
    }

    filename = banner_map.get(page_name, "banner.png")

    banner_path = ROOT / "assets" / filename

    if not banner_path.exists():
        return

    encoded = base64.b64encode(banner_path.read_bytes()).decode()

    st.markdown(
        f"""
        <div style="margin-bottom:20px;">
            <img src="data:image/png;base64,{encoded}"
                 style="
                    width:100%;
                    max-height:360px;
                    object-fit:cover;
                    border-radius:18px;
                    box-shadow:0 10px 30px rgba(0,0,0,.08);
                 ">
        </div>
        """,
        unsafe_allow_html=True
    )


def navbar():
    with st.container():
        st.markdown(
            """
            <div class="navbar">
              <div class="brand">
                <span class="dot"></span>
                <span>Retail Sentiment</span>
              </div>
              <div class="nav-actions">
                <a href="#" onclick="window.location.reload()">Refresh</a>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def hero():
    # ดึงรูปภาพ Banner มาแสดงผลที่ด้านบนสุดของเว็บไซต์
    # (สามารถเปลี่ยนชื่อไฟล์ "banner_analyze.png" เป็นแบนเนอร์รูปอื่นได้ตามต้องการ)
    st.image("assets/Header.jpg", use_container_width=True)
    
    # เว้นระยะห่างลงมานิดหน่อยก่อนถึงแถบ Tab เมนู
    st.markdown("<div style='margin-bottom: 20px;'></div>", unsafe_allow_html=True)

@st.dialog("✨ ผลการวิเคราะห์ (Analysis Result)")
def result_popup(text: str, label: str):
    # กำหนดสีตามคลาส
    color_map = {"pos": "#2bd576", "neu": "#9aa0a6", "neg": "#ff6b6b"}
    color = color_map.get(label, "#ffffff")
    
    st.markdown(
        f"""
        <div class="glass-popup">
            <p style="color:var(--muted); margin-bottom:8px;">ข้อความของคุณ:</p>
            <div style="font-size:16px; margin-bottom:16px;">"{text}"</div>
            <p style="color:var(--muted); margin-bottom:4px;">ผลลัพธ์:</p>
            <div style="font-size:24px; font-weight:800; color:{color};">
                {label.upper()}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )
    if st.button("ตกลง", use_container_width=True):
        st.rerun()
# ============================== PAGES ==============================
import streamlit as st
import pandas as pd
import io

def page_analyze():
    st.markdown("""
    <h2 style='text-align: center; font-family: "Prompt", sans-serif; font-weight: 700; background: linear-gradient(135deg, #005b9f, #0284c7); -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin-bottom: 20px;'>
        วิเคราะห์ความคิดเห็นของลูกค้า <br>
        <span style='font-size: 0.65em; font-weight: 500; color: #64748b; -webkit-text-fill-color: initial;'>Customer Sentiment Analysis</span>
    </h2>
    """, unsafe_allow_html=True)
    
    # === [ส่วนที่เพิ่มใหม่] ช่องเลือกประเภทงาน ===
    st.markdown("<div class='premium-card' style='padding: 15px 30px; margin-bottom: 20px;'>", unsafe_allow_html=True)
    category = st.selectbox(
        "📌 เลือกประเภทงาน / บริการของข้อมูลที่จะวิเคราะห์:",
        [
            "บริการทั่วไปของโรงพยาบาล", 
            "งานวิชาการมะเร็ง", 
            "แพ็กเกจตรวจสุขภาพ", 
            "แผนกผู้ป่วยนอก (OPD)", 
            "แผนกผู้ป่วยใน (IPD)", 
            "แผนกฉุกเฉิน (ER)",
            "แผนกศัลยกรรม",
            "แผนกสูตินรีเวช",
            "แผนกกายภาพบำบัด",
            "แผนกทันตกรรม",
            "แผนกจักษุ",
            "แผนกอายุรกรรม",
            "แผนกออร์โธปิดิกส์"
        ]
    )
    st.markdown("</div>", unsafe_allow_html=True)

    tab1, tab2 = st.tabs(["✍️ พิมพ์ข้อความ (Manual)", "📁 อัปโหลดไฟล์ (Bulk Analysis)"])
    
    # ================= แท็บที่ 1: พิมพ์ข้อความ =================
    with tab1:
        st.markdown("<div class='premium-card'>", unsafe_allow_html=True)
        txt = st.text_area("กรอกข้อความที่ต้องการวิเคราะห์:", height=120, placeholder="ตัวอย่าง: บริการดีมากเลยค่ะ ประทับใจ...")
        
        c1, c2 = st.columns([0.25, 0.75])
        if c1.button("วิเคราะห์ข้อความ", use_container_width=True, key="btn_manual"):
            if not txt.strip():
                st.toast("⚠️ กรุณาพิมพ์ข้อความก่อน", icon="🚨")
            else:
                label = predict_smart(txt)
                # ส่ง category ไปบันทึกด้วย
                append_log(txt, label, category) 
                
                color = "#10b981" if label == "pos" else "#ef4444" if label == "neg" else "#94a3b8"
                st.markdown(f"""
                <div style='padding:15px; border-radius:10px; border-left: 5px solid {color}; background-color: #f8fafc; margin-top:15px;'>
                    <span style='color: #64748b;'>ผลการวิเคราะห์:</span> <strong style='font-size:18px; color: {color};'>{label.upper()}</strong><br>
                    <span style='color: #64748b; font-size: 13px;'>เก็บบันทึกในหมวดหมู่: <b>{category}</b></span>
                </div>
                """, unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # ================= แท็บที่ 2: อัปโหลดไฟล์ =================
    with tab2:
        st.markdown("<div class='premium-card'>", unsafe_allow_html=True)
        st.markdown(f"<p style='color: #475569;'>ระบบจะวิเคราะห์และบันทึกข้อมูลเข้าสู่หมวดหมู่: <b>{category}</b></p>", unsafe_allow_html=True)
        
        uploaded_file = st.file_uploader("ลากไฟล์มาวาง หรือคลิกเพื่อเลือกไฟล์ (.csv, .xlsx, .txt)", type=['csv', 'xlsx', 'txt'])
        
        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith('.csv'):
                    df = pd.read_csv(uploaded_file)
                elif uploaded_file.name.endswith('.xlsx'):
                    df = pd.read_excel(uploaded_file)
                elif uploaded_file.name.endswith('.txt'):
                    lines = uploaded_file.getvalue().decode("utf-8").splitlines()
                    df = pd.DataFrame({"Text": lines})

                st.write("📋 **ตัวอย่างข้อมูลที่อ่านได้:**")
                st.dataframe(df.head(3), use_container_width=True)
                
                text_column = st.selectbox("เลือกคอลัมน์ที่บรรจุข้อความ:", df.columns)
                
                if st.button("🚀 เริ่มวิเคราะห์และบันทึก", use_container_width=True, type="primary"):
                    with st.spinner(f"กำลังวิเคราะห์ข้อมูลลงหมวดหมู่ {category}..."):
                        results = []
                        logs_to_append = []
                        
                        for text in df[text_column]:
                            text_str = str(text)
                            res = predict_smart(text_str)
                            results.append(res)
                            
                            # เตรียมข้อมูลเพื่อบันทึกลงระบบ Summary
                            logs_to_append.append({
                                "timestamp": datetime.now().isoformat(timespec="seconds"),
                                "text": text_str,
                                "label": res,
                                "category": category
                            })
                            
                        df['Sentiment_Result'] = results
                        df['Category'] = category
                        
                        # บันทึกข้อมูลแบบเหมาเข้า Log
                        append_bulk_log(pd.DataFrame(logs_to_append))
                        
                        st.success(f"วิเคราะห์และบันทึก {len(df)} รายการ เสร็จสิ้น! 🎉")
                        st.dataframe(df, use_container_width=True)
                        
                        csv = df.to_csv(index=False).encode('utf-8-sig')
                        st.download_button(
                            label=f"📥 ดาวน์โหลดผลลัพธ์ ({category})",
                            data=csv,
                            file_name=f'sentiment_result_{category}.csv',
                            mime='text/csv',
                        )
            except Exception as e:
                st.error(f"เกิดข้อผิดพลาดในการอ่านไฟล์: {e}")
                
        st.markdown("</div>", unsafe_allow_html=True)

    # (โค้ด Logo Slider ด้านล่าง ปล่อยไว้เหมือนเดิมได้เลยครับ)
    # ...

    # ===================== MODE 2: Facebook Post =====================
    st.subheader("🔗 วิเคราะห์จากลิงก์ Facebook Post")
    post_url = st.text_input(
        "วางลิงก์โพสต์ Facebook",
        placeholder="https://www.facebook.com/...",
    )

    if st.button("ดึงคอมเมนต์และวิเคราะห์", use_container_width=True):
        if not post_url.strip():
            st.warning("กรุณาใส่ลิงก์โพสต์")
        else:
            with st.spinner("กำลังดึงคอมเมนต์จากโพสต์..."):
                comments = fetch_facebook_comments(post_url)

            if not comments:
                st.info("ไม่พบคอมเมนต์ในโพสต์นี้")
            else:
                results = []
                for c in comments:
                    label = predict_smart(c)
                    append_log(c, label)
                    results.append({
                        "comment": c,
                        "label": label
                    })

                df = pd.DataFrame(results)

                st.toast(f"วิเคราะห์เสร็จสิ้น {len(df)} คอมเมนต์ ✅", icon="🎉")
                st.dataframe(df, use_container_width=True)

    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<br><br><hr style='border-top: 1px solid #e2e8f0; margin-bottom: 40px;'>", unsafe_allow_html=True)
    
    



def page_summary():
    st.markdown("<div class='tab-fade-in'>", unsafe_allow_html=True)
    st.markdown("<h3 class='section-title' style='font-family: \"Prompt\", sans-serif;'>📊 สรุปภาพรวมสถิติ</h3>", unsafe_allow_html=True)

    df_log = load_log()
    df_sum_all = make_summary(df_log)

    # === [ส่วนที่แก้ไข] Filters แบบใหม่ 4 คอลัมน์ ===
    st.markdown("<div class='premium-card' style='padding: 20px; margin-bottom: 20px;'>", unsafe_allow_html=True)
    colF1, colF2, colF3, colF4 = st.columns([0.2, 0.2, 0.3, 0.3])
    
    if not df_log.empty:
        dmin = pd.to_datetime(df_log["timestamp"]).min().date()
        dmax = pd.to_datetime(df_log["timestamp"]).max().date()
        cat_options = df_log["category"].unique().tolist()
    else:
        dmin = dmax = datetime.now().date()
        cat_options = ["ทั่วไป"]

    with colF1:
        date_from = st.date_input("จากวันที่", value=dmin, min_value=dmin, max_value=dmax)
    with colF2:
        date_to = st.date_input("ถึงวันที่", value=dmax, min_value=dmin, max_value=dmax)
    with colF3:
        label_filter = st.multiselect("อารมณ์ (Sentiment)", ["pos", "neu", "neg"], default=["pos", "neu", "neg"])
    with colF4:
        category_filter = st.multiselect("ประเภทงาน/บริการ", cat_options, default=cat_options)
    st.markdown("</div>", unsafe_allow_html=True)

    # === [ส่วนที่แก้ไข] การกรองข้อมูลนำ Category มาร่วมด้วย ===
    if not df_log.empty:
        dfl = df_log.copy()
        dfl["dt"] = pd.to_datetime(dfl["timestamp"]).dt.date
        dfl = dfl[
            (dfl["dt"] >= date_from) & 
            (dfl["dt"] <= date_to) & 
            (dfl["label"].isin(label_filter)) &
            (dfl["category"].isin(category_filter)) # กรองด้วยหมวดหมู่
        ]
    else:
        dfl = df_log

    # โค้ดสร้าง KPI Cards, Charts และปุ่มดาวน์โหลด ปล่อยไว้เหมือนเดิมได้เลยครับ...

    # KPI Cards
    df_sum_f = make_summary(dfl)
    total = len(dfl)
    pos = int(df_sum_f.loc[df_sum_f["label"] == "pos", "count"].values[0]) if not df_sum_f.empty else 0
    neu = int(df_sum_f.loc[df_sum_f["label"] == "neu", "count"].values[0]) if not df_sum_f.empty else 0
    neg = int(df_sum_f.loc[df_sum_f["label"] == "neg", "count"].values[0]) if not df_sum_f.empty else 0

    c1, c2, c3, c4 = st.columns(4)
    for c, t, v in [(c1, "ทั้งหมด", total), (c2, "บวก (pos)", pos), (c3, "กลาง (neu)", neu), (c4, "ลบ (neg)", neg)]:
        with c:
            st.markdown(
                f"""
                <div class="card">
                  <div style="color:var(--muted)">{t}</div>
                  <div style="font-size:30px;font-weight:800;margin-top:2px;">{v}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Charts
    colG1, colG2 = st.columns([0.55, 0.45])

    with colG1:
        st.caption("สัดส่วนแต่ละคลาส (Bar)")
        if df_sum_f["count"].sum() == 0:
            st.info("ยังไม่มีข้อมูลในช่วงที่เลือก")
        else:
            fig_bar = px.bar(
                df_sum_f, x="label", y="count", text="count", height=360,
                color="label",
                color_discrete_map={"pos": "#2bd576", "neu": "#9aa0a6", "neg": "#ff6b6b"},
            )
            fig_bar.update_traces(textposition="outside")
            st.plotly_chart(fig_bar, use_container_width=True)

    with colG2:
        st.caption("สัดส่วนแต่ละคลาส (Pie)")
        if df_sum_f["count"].sum() == 0:
            st.info("ยังไม่มีข้อมูลในช่วงที่เลือก")
        else:
            fig_pie = px.pie(
                df_sum_f, names="label", values="count", height=360,
                color="label",
                color_discrete_map={"pos": "#2bd576", "neu": "#9aa0a6", "neg": "#ff6b6b"},
                hole=0.35,
            )
            fig_pie.update_traces(textposition="inside")
            st.plotly_chart(fig_pie, use_container_width=True)

    st.caption("แนวโน้มรายวัน (Daily Trend)")
    if dfl.empty:
        st.info("ยังไม่มีข้อมูลในช่วงที่เลือก")
    else:
        daily = (
            dfl.assign(date=pd.to_datetime(dfl["timestamp"]).dt.date)
            .groupby(["date", "label"])
            .size()
            .reset_index(name="count")
        )
        fig_line = px.line(
            daily, x="date", y="count", color="label", markers=True, height=380,
            color_discrete_map={"pos": "#2bd576", "neu": "#9aa0a6", "neg": "#ff6b6b"},
        )
        fig_line.update_layout(xaxis_title="date", yaxis_title="count")
        st.plotly_chart(fig_line, use_container_width=True)

    st.caption("ประวัติ (ตามตัวกรอง)")
    st.dataframe(dfl.sort_values("timestamp").reset_index(drop=True), use_container_width=True)

    st.download_button(
        "⬇️ ดาวน์โหลดข้อมูลที่กรอง (CSV)",
        data=dfl.to_csv(index=False, encoding="utf-8-sig"),
        file_name=f"sentiment_logs_{date_from}_{date_to}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    

    st.markdown("</div>", unsafe_allow_html=True)
import re

def _extract_sheet_id(url: str) -> str:
    """
    Extract Google Sheet ID from URL or return raw input if already ID.
    """
    if not url:
        return None
    
    # Regex หาค่า sheet id
    m = re.search(r"/d/([a-zA-Z0-9-_]+)", url)
    if m:
        return m.group(1)
    return url.strip()

def page_settings():
    # ใช้ st.header ปกติ แทนที่การเรียกใช้ render_glass_header()
    st.header("⚙️ Settings & Export")
    st.write("Google Sheets · ส่งออกข้อมูลไปยังสเปรดชีต")

    # --- โหลดข้อมูลและตัวแปร Session ---
    df_log = load_log()
    s_state = st.session_state
    
    # [ส่วนเพิ่ม] ตัวกรองประเภทงาน (เอาไว้ข้างบนสุดเพื่อให้เลือกก่อน Export)
    st.markdown("### 🔍 กรองข้อมูลก่อน Export")
    if not df_log.empty and "category" in df_log.columns:
        cat_options = df_log["category"].unique().tolist()
        selected_cats = st.multiselect("เลือกประเภทงานที่ต้องการ Export (ไม่เลือกคือทั้งหมด):", cat_options, default=cat_options)
    else:
        selected_cats = []

    st.markdown("---")
    
    # --- ตั้งค่า Google Sheets ---
    default_spreadsheet = s_state.get("gsheet_input", "")
    default_ws_logs = s_state.get("ws_logs", "logs")
    default_ws_summary = s_state.get("ws_summary", "summary")
    default_clear = s_state.get("gs_clear_first", True)

    spreadsheet_input = st.text_input("Spreadsheet URL หรือ ID", value=default_spreadsheet)
    ws_logs = st.text_input("ชื่อ Worksheet สำหรับบันทึก Log", value=default_ws_logs)
    ws_summary = st.text_input("ชื่อ Worksheet สำหรับ Summary", value=default_ws_summary)

    col_btn1, col_chk = st.columns([0.7, 0.3])
    with col_chk:
        clear_first = st.checkbox("ล้างชีตก่อนเขียน (แนะนำ)", value=default_clear)

    # เก็บค่า session
    s_state.update({"gsheet_input": spreadsheet_input, "ws_logs": ws_logs, "ws_summary": ws_summary, "gs_clear_first": clear_first})

    # ===== ปุ่มทดสอบการเชื่อมต่อ =====
    if col_btn1.button("🔗 ทดสอบการเชื่อมต่อ", use_container_width=True):
        try:
            sheet_id = _extract_sheet_id(spreadsheet_input)
            test_gsheet_connection(sheet_id, ws_logs)
            st.success("เชื่อมต่อสำเร็จ ✅")
        except Exception as e:
            st.error(f"ทดสอบล้มเหลว: {e}")

    st.markdown("---")

    # ===== ปุ่มส่งออก (พร้อม Filter) =====
    col_exp1, col_exp2 = st.columns(2)

    with col_exp1:
        if st.button("📤 Export Logs", use_container_width=True):
            if df_log.empty:
                st.info("ยังไม่มี Log ให้ส่งออก")
            else:
                # กรองข้อมูลตาม Category ที่เลือก
                df_to_export = df_log[df_log["category"].isin(selected_cats)] if selected_cats else df_log
                try:
                    sheet_id = _extract_sheet_id(spreadsheet_input)
                    export_df_to_gsheet(df_to_export, sheet_id, ws_logs, clear_first)
                    st.success(f"ส่งออก Logs สำเร็จ ({len(df_to_export)} รายการ) 🚀")
                except Exception as e:
                    st.error(f"ส่งออกล้มเหลว: {e}")

    with col_exp2:
        if st.button("📤 Export Summary", use_container_width=True):
            # กรองข้อมูลก่อนนำไปทำ Summary
            df_filtered = df_log[df_log["category"].isin(selected_cats)] if selected_cats else df_log
            df_sum = make_summary(df_filtered)
            try:
                sheet_id = _extract_sheet_id(spreadsheet_input)
                export_df_to_gsheet(df_sum, sheet_id, ws_summary, clear_first)
                st.success("ส่งออก Summary สำเร็จ 🚀")
            except Exception as e:
                st.error(f"ส่งออกล้มเหลว: {e}")
     
def show_user_page():
        st.header("👤 User Profile")
        auth = st.session_state.auth
        st.markdown(f"**ชื่อผู้ใช้:** {auth.get('display_name', auth.get('username'))}")
        st.markdown(f"**บทบาท:** {auth.get('role', 'user')}")
        if st.button("🚪 ออกจากระบบ", use_container_width=True):
            del st.session_state.auth
            st.success("ออกจากระบบเรียบร้อย")
            st.rerun()
        st.divider()
        if st.button("🗑️ ลบข้อมูลทั้งหมด", type="primary"):
            st.session_state.clear()
            st.warning("ลบข้อมูลทั้งหมดแล้ว")
            st.rerun()
               





# ============================== LAYOUT & SIDEBAR ==============================
def sidebar():
    with st.sidebar:
        st.header("⚙️ Actions")
        if st.button("ล้างประวัติ (ลบเฉพาะไฟล์ในเครื่อง)", use_container_width=True):
            if LOG_PATH.exists():
                LOG_PATH.unlink()
            st.success("ลบประวัติเรียบร้อย")
            st.rerun()

# ==========================================
# ฟังก์ชันสร้างฉากหลัง Motion Graphic
# ==========================================
def animated_medical_background():
    st.markdown("""
    <style>
    /* 1. เปลี่ยนสีพื้นหลัง */
    .stApp {
        background: linear-gradient(135deg, #e0f2fe 0%, #f0fdf4 100%) !important;
    }

    /* 2. ตั้งค่าคอนเทนเนอร์ของไอคอนให้ลอยหน้าสุดแบบทะลุกรอบ */
    .medical-icons-container {
        position: fixed !important;
        top: 0 !important;
        left: 0 !important;
        width: 100vw !important;
        height: 100vh !important;
        z-index: 999999 !important; /* ดันมาหน้าสุดระดับเทพ */
        pointer-events: none !important; /* บังคับให้คลิกทะลุได้เสมอ */
        overflow: hidden !important;
        margin: 0 !important;
        padding: 0 !important;
        background: transparent !important;
    }

    /* 3. ตั้งค่าตัวไอคอน */
    .medical-icons-container span {
        position: absolute !important;
        display: block !important;
        font-size: 45px !important; /* ขนาดใหญ่ขึ้นหน่อยจะได้เห็นชัดๆ */
        bottom: -100px !important;
        animation: floatUp 15s infinite linear !important;
        opacity: 0.6 !important; /* เข้มขึ้นหน่อย จะได้ไม่กลืนกับพื้นหลัง */
    }

    /* 4. กำหนดตำแหน่งให้กระจายกัน */
    .medical-icons-container span:nth-child(1) { left: 10%; animation-delay: 0s; font-size: 55px !important; }
    .medical-icons-container span:nth-child(2) { left: 25%; animation-delay: 2s; animation-duration: 12s !important; font-size: 40px !important; }
    .medical-icons-container span:nth-child(3) { left: 40%; animation-delay: 4s; font-size: 50px !important; }
    .medical-icons-container span:nth-child(4) { left: 55%; animation-delay: 0s; animation-duration: 18s !important; }
    .medical-icons-container span:nth-child(5) { left: 70%; animation-delay: 3s; font-size: 60px !important; }
    .medical-icons-container span:nth-child(6) { left: 85%; animation-delay: 1s; font-size: 35px !important; }
    .medical-icons-container span:nth-child(7) { left: 20%; animation-delay: 6s; animation-duration: 20s !important; }
    .medical-icons-container span:nth-child(8) { left: 80%; animation-delay: 5s; animation-duration: 16s !important; }

    /* 5. คีย์เฟรมการลอย */
    @keyframes floatUp {
        0% { transform: translateY(0) rotate(0deg); opacity: 0; }
        10% { opacity: 0.6; }
        90% { opacity: 0.6; }
        100% { transform: translateY(-110vh) rotate(360deg); opacity: 0; }
    }
    </style>
    
    <div class="medical-icons-container">
        <span>🩺</span>
        <span>💊</span>
        <span>🏥</span>
        <span>🩹</span>
        <span>💉</span>
        <span>🧸</span>
        <span>🚑</span>
        <span>🧬</span>
    </div>
    """, unsafe_allow_html=True)


# ============================== MAIN ==============================
def main():
    # 🌟 1. เรียกใช้งานแอนิเมชันตรงนี้! (ต้องวางเป็นบรรทัดแรก)
    animated_medical_background()

    # ต้องล็อกอินก่อน
    require_login()
    
    sidebar()
    navbar()
    hero() 



    # ==========================================
    # โค้ดสร้าง Tab ของคุณ
    # ==========================================
    tab1, tab2, tab3, tab4 = st.tabs(["🔍 Analyze", "📊 Summary", "⚙️ Settings", "👤 Profile"])
    
    with tab1:
        banner("analyze")
        page_analyze()

    with tab2:
        banner("summary")
        page_summary()

    with tab3:
        banner("settings")
        page_settings()

    with tab4:
        banner("profile")
        show_user_page()

# ==========================================
    # 🏥 ส่วนแสดงการ์ดสรุปข้อมูล
    # ==========================================
    count_checkup = 1250
    count_surgery = 840
    count_obgyn = 620
    count_pt = 430

    st.markdown(f"""
<style>
.neon-blue {{
    font-family: 'Prompt', sans-serif;
    font-size: 36px;
    font-weight: 800;
    color: #ffffff;
    text-align: center;
    margin: 15px 0 0 0;
    text-shadow: 0 0 5px #bae6fd, 0 0 10px #7dd3fc, 0 0 20px #0284c7, 0 0 40px #0284c7, 0 0 80px #0284c7;
    animation: pulsate 1.5s infinite alternate;
}}
.neon-label {{
    font-size: 13px;
    color: #64748b;
    text-align: center;
    display: block;
    margin-bottom: 15px;
    font-weight: 500;
}}
@keyframes pulsate {{
    100% {{ text-shadow: 0 0 4px #bae6fd, 0 0 11px #7dd3fc, 0 0 19px #0284c7, 0 0 40px #0284c7, 0 0 80px #0284c7; }}
    0% {{ text-shadow: 0 0 2px #bae6fd, 0 0 4px #7dd3fc, 0 0 6px #0284c7, 0 0 10px #0284c7, 0 0 20px #0284c7; }}
}}
</style>

<div class='slider-title'>
<h3 style="text-align: center;">🏥 เข้าถึงข้อมูลจำแนกตามแผนกบริการ</h3>
<p style="text-align: center;">สถิติและความคิดเห็นของลูกค้าเชิงลึก</p>
</div>

<div class='logo-slider-container' style="display: flex; justify-content: center; gap: 20px; flex-wrap: wrap; margin-bottom: 30px;">

<div class='logo-slide-card' style="background: white; padding: 20px; border-radius: 15px; width: 250px; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
<div class='icon-wrapper' style='background: #f0f9ff; color: #0284c7; font-size: 24px; text-align: center; border-radius: 50%; width: 50px; height: 50px; line-height: 50px; margin: 0 auto 10px;'>📝</div>
<h4 style="text-align: center;">ตรวจสุขภาพ</h4>
<p style="text-align: center; font-size: 12px; color: #64748b;">สถิติรวมและความพึงพอใจของลูกค้ากลุ่มตรวจสุขภาพ</p>
<div class='neon-blue'>{count_checkup:,}</div>
<span class='neon-label'>รายการบันทึกทั้งหมด</span>
<div style="text-align: center;"><span class='step-badge' style="background: #f1f5f9; padding: 4px 10px; border-radius: 10px; font-size: 11px;">ส่วนงานที่ 1</span></div>
</div>

<div class='logo-slide-card' style="background: white; padding: 20px; border-radius: 15px; width: 250px; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
<div class='icon-wrapper' style='background: #ecfdf5; color: #10b981; font-size: 24px; text-align: center; border-radius: 50%; width: 50px; height: 50px; line-height: 50px; margin: 0 auto 10px;'>🔪</div>
<h4 style="text-align: center;">ศัลยกรรม</h4>
<p style="text-align: center; font-size: 12px; color: #64748b;">วิเคราะห์ผลตอบรับการผ่าตัดและบริการหลังผ่าตัด</p>
<div class='neon-blue'>{count_surgery:,}</div>
<span class='neon-label'>รายการบันทึกทั้งหมด</span>
<div style="text-align: center;"><span class='step-badge' style="background: #f1f5f9; padding: 4px 10px; border-radius: 10px; font-size: 11px;">ส่วนงานที่ 2</span></div>
</div>

<div class='logo-slide-card' style="background: white; padding: 20px; border-radius: 15px; width: 250px; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
<div class='icon-wrapper' style='background: #fef3c7; color: #d97706; font-size: 24px; text-align: center; border-radius: 50%; width: 50px; height: 50px; line-height: 50px; margin: 0 auto 10px;'>🤰</div>
<h4 style="text-align: center;">สูตินรีเวช</h4>
<p style="text-align: center; font-size: 12px; color: #64748b;">ข้อมูลการดูแลแม่และเด็กและแผนกฝากครรภ์</p>
<div class='neon-blue'>{count_obgyn:,}</div>
<span class='neon-label'>รายการบันทึกทั้งหมด</span>
<div style="text-align: center;"><span class='step-badge' style="background: #f1f5f9; padding: 4px 10px; border-radius: 10px; font-size: 11px;">ส่วนงานที่ 3</span></div>
</div>

<div class='logo-slide-card' style="background: white; padding: 20px; border-radius: 15px; width: 250px; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
<div class='icon-wrapper' style='background: #faf5ff; color: #8b5cf6; font-size: 24px; text-align: center; border-radius: 50%; width: 50px; height: 50px; line-height: 50px; margin: 0 auto 10px;'>🚶</div>
<h4 style="text-align: center;">กายภาพบำบัด</h4>
<p style="text-align: center; font-size: 12px; color: #64748b;">ติดตามผลการรักษาและประสิทธิภาพการฟื้นฟู</p>
<div class='neon-blue'>{count_pt:,}</div>
<span class='neon-label'>รายการบันทึกทั้งหมด</span>
<div style="text-align: center;"><span class='step-badge' style="background: #f1f5f9; padding: 4px 10px; border-radius: 10px; font-size: 11px;">ส่วนงานที่ 4</span></div>
</div>

</div>
""", unsafe_allow_html=True)

    # ==========================================
    # 🎨 CSS: เปลี่ยน Tabs เป็นกล่องเมนูเชื่อมต่อกัน
    # ==========================================
    st.markdown("""
    <style>
    /* จัดกลุ่ม Tabs ให้อยู่ตรงกลางและเอาช่องว่างออกให้กล่องติดกัน */
    [data-testid="stTabs"] [data-baseweb="tab-list"] {
        display: flex;
        justify-content: center;
        gap: 0px !important;
        background-color: transparent;
        padding: 0;
        margin-bottom: 25px;
    }

    /* ซ่อนขีดเส้นใต้ของกรอบ Tab และเส้นสีฟ้าที่เลื่อนไปมา */
    [data-testid="stTabs"] [data-baseweb="tab-border"] { display: none; }
    [data-testid="stTabs"] [data-baseweb="tab-highlight"] { display: none; }

    /* ตกแต่งตัวกล่อง Tab แต่ละอัน */
    [data-testid="stTabs"] [data-baseweb="tab"] {
        height: 75px;
        min-width: 180px;
        margin: 0 !important;
        padding: 10px 20px !important;
        border-radius: 0px;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        border: none !important;
        transition: all 0.3s ease;
    }

    /* 🎨 สลับสีพื้นหลังกล่อง (สีกรมท่า/ฟ้าของ Sirivej Analytics) */
    /* กล่องที่ 1 และ 3 */
    [data-testid="stTabs"] [data-baseweb="tab"]:nth-child(odd) {
        background-color: #0f172a !important; 
    }
    /* กล่องที่ 2 และ 4 */
    [data-testid="stTabs"] [data-baseweb="tab"]:nth-child(even) {
        background-color: #1e293b !important;
    }

    /* โค้งมนเฉพาะขอบซ้ายสุดและขวาสุด */
    [data-testid="stTabs"] [data-baseweb="tab"]:first-child {
        border-top-left-radius: 12px;
        border-bottom-left-radius: 12px;
    }
    [data-testid="stTabs"] [data-baseweb="tab"]:last-child {
        border-top-right-radius: 12px;
        border-bottom-right-radius: 12px;
    }

    /* ตกแต่งตัวหนังสือใน Tab */
    [data-testid="stTabs"] [data-baseweb="tab"] p {
        font-family: 'Prompt', sans-serif !important;
        font-size: 16px !important;
        font-weight: 500 !important;
        color: white !important;
        margin: 0 !important;
        text-align: center;
    }

    /* เอฟเฟกต์ตอนเอาเมาส์ชี้ */
    [data-testid="stTabs"] [data-baseweb="tab"]:hover {
        opacity: 0.85;
    }

    /* ✨ เอฟเฟกต์ตอน Tab ถูกคลิกใช้งานอยู่ (Active) */
    [data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] {
        background-color: #0284c7 !important; /* สีฟ้าสว่างเมื่อถูกเลือก */
        box-shadow: 0 8px 20px rgba(2, 132, 199, 0.4);
        z-index: 1;
        transform: scale(1.08); /* กล่องเด้งขยายขึ้น */
        border-radius: 8px; 
    }
    </style>
    """, unsafe_allow_html=True)
if __name__ == "__main__":
    main()
