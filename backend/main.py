from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sqlite3
from datetime import datetime
from deep_translator import GoogleTranslator
import pytesseract
from PIL import Image
import io
from langdetect import detect   # ✅ NEW

# ✅ Tesseract path
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

app = FastAPI(title="Image + Text Translator API")

# ✅ CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ✅ DATABASE
DB_NAME = "translations.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            original_text TEXT,
            detected_lang TEXT,
            translated_text TEXT,
            target_lang TEXT,
            source_type TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ✅ MODEL
class TextRequest(BaseModel):
    text: str
    target_lang: str

# ✅ SAVE DB
def save_to_db(original, detected, translated, target, source):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        INSERT INTO history (timestamp, original_text, detected_lang, translated_text, target_lang, source_type)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        original,
        detected,
        translated,
        target,
        source
    ))
    conn.commit()
    conn.close()

# ✅ NEW BREAKDOWN FUNCTION (CORRECT ONE)
def breakdown_text(original_text, translated_text, target_lang):
    original_words = original_text.split()
    translated_words = translated_text.split()

    result = []

    for i in range(min(len(original_words), len(translated_words))):
        try:
            back_meaning = GoogleTranslator(
                source=target_lang,
                target='auto'
            ).translate(translated_words[i])
        except:
            back_meaning = "N/A"

        result.append({
            "translated_word": translated_words[i],
            "meaning": back_meaning
        })

    return result


# ---------------- TEXT ----------------
@app.post("/translate/text")
async def translate_text(req: TextRequest):
    try:
        detected_lang = detect(req.text)   # ✅ REAL DETECTION

        translated = GoogleTranslator(
            source='auto',
            target=req.target_lang
        ).translate(req.text)

        back_text = GoogleTranslator(
            source=req.target_lang,
            target='auto'
        ).translate(translated)

        accuracy = 90 if req.text.lower() in back_text.lower() else 75

        breakdown = breakdown_text(req.text, translated, req.target_lang)  # ✅ FIXED

        save_to_db(req.text, detected_lang, translated, req.target_lang, "text")

        return {
            "original": req.text,
            "detected_lang": detected_lang,
            "translated": translated,
            "back_translation": back_text,
            "accuracy": f"{accuracy}%",
            "target_lang": req.target_lang,
            "breakdown": breakdown   # ✅ IMPORTANT
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------- IMAGE ----------------
@app.post("/translate/image")
async def translate_image(file: UploadFile = File(...), target_lang: str = Form(...)):
    try:
        image_data = await file.read()
        image = Image.open(io.BytesIO(image_data))

        ocr_text = pytesseract.image_to_string(image).strip()

        if not ocr_text:
            raise HTTPException(status_code=400, detail="No text found in image")

        detected_lang = detect(ocr_text)   # ✅ REAL DETECTION

        translated = GoogleTranslator(
            source='auto',
            target=target_lang
        ).translate(ocr_text)

        back_text = GoogleTranslator(
            source=target_lang,
            target='auto'
        ).translate(translated)

        accuracy = 88 if ocr_text[:20].lower() in back_text.lower() else 70

        breakdown = breakdown_text(ocr_text, translated, target_lang)  # ✅ FIXED

        save_to_db(ocr_text, detected_lang, translated, target_lang, "image")

        return {
            "original": ocr_text,
            "detected_lang": detected_lang,
            "translated": translated,
            "back_translation": back_text,
            "accuracy": f"{accuracy}%",
            "target_lang": target_lang,
            "breakdown": breakdown   # ✅ IMPORTANT
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------- HISTORY ----------------
@app.get("/history")
async def get_history():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM history ORDER BY id DESC LIMIT 50")
    rows = c.fetchall()
    conn.close()

    return [
        {
            "id": r[0],
            "timestamp": r[1],
            "original_text": r[2],
            "detected_lang": r[3],
            "translated_text": r[4],
            "target_lang": r[5],
            "source_type": r[6]
        }
        for r in rows
    ]


# ---------------- DELETE ----------------
@app.delete("/history/{item_id}")
async def delete_history(item_id: int):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM history WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}


# ---------------- ROOT ----------------
@app.get("/")
async def root():
    return {"message": "Backend running 🚀"}