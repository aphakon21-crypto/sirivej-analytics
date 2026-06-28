import joblib
import os
from typing import Tuple
from pathlib import Path

# ==========================================
# 1. โหลดโมเดลโลคัล (เพิ่มระบบป้องกันแอปพังถ้าหาไฟล์ไม่เจอ)
# ==========================================
ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "models" / "baseline.joblib"

try:
    if os.path.exists(MODEL_PATH):
        _model = joblib.load(MODEL_PATH)
    else:
        _model = None
        print("⚠️ Warning: ไม่พบไฟล์โมเดล baseline.joblib")
except Exception as e:
    _model = None
    print(f"⚠️ Error loading model: {e}")

# ==========================================
# 2. นำเข้าฟังก์ชัน OpenAI (ถ้ามี)
# ==========================================
try:
    from src.providers.openai_sentiment import classify_with_openai
except Exception:
    classify_with_openai = None

# ==========================================
# 3. ฟังก์ชันทำนายผล
# ==========================================
def predict_local_with_conf(text: str) -> Tuple[str, float]:
    """ทำนายด้วยโมเดลโลคัล + คืนความมั่นใจ (max proba)"""
    if not isinstance(text, str) or not text.strip():
        return "neu", 0.0
        
    # ถ้าหาโมเดลไม่เจอ ให้ส่งค่ากลางๆ กลับไปก่อนเพื่อไม่ให้ระบบค้าง
    if _model is None:
        return "unknown", 0.0
        
    try:
        proba = _model.predict_proba([text])[0]
        labels = _model.classes_
        idx = proba.argmax()
        return labels[idx], float(proba[idx])
    except Exception:
        return "unknown", 0.0

def predict_smart(text: str, threshold: float = 0.65) -> str:
    """
    1) ให้โมเดลโลคัลทำนายก่อน
    2) ถ้า confidence ต่ำกว่า threshold และตั้งค่า OpenAI ไว้ → ขอความเห็นจาก ChatGPT
    """
    label, conf = predict_local_with_conf(text)
    
    # ถ้าความมั่นใจสูงพอ หรือไม่ได้อัปโหลดไฟล์ OpenAI ไว้ ให้ใช้ผลจาก local เลย
    if conf >= threshold or classify_with_openai is None:
        return label
        
    # fallback ไปถาม ChatGPT
    try:
        gpt = classify_with_openai(text)
        return gpt.label
    except Exception:
        return label  # ถ้าเรียก GPT ล้มเหลว ก็ใช้ผลโลคัล

def predict_sentiment(text: str) -> str:
    """ฟังก์ชันรองรับระบบเก่า (เผื่อมีการเรียกใช้งาน)"""
    label, _ = predict_local_with_conf(text)
    return label
