"""
Lettura screenshot formazioni (fmsReVo) tramite Gemini API.
Include retry automatico su errori temporanei 503 / 429 / timeout.
"""
import io
import json
import re
import time
from typing import Dict, Any
from PIL import Image
from google import genai
from google.genai import types


PROMPT_TEXT = """
Analizza questo screenshot di una partita di fantacalcio (fmsReVo) e restituisci ESCLUSIVAMENTE un oggetto JSON valido (senza markdown ```json) con questa struttura esatta:
{
  "home_name": "Nome Squadra Casa",
  "away_name": "Nome Squadra Trasferta",
  "home_starters": [{"name": "Cognome", "role": "P|D|C|A", "team": "SQU"}],
  "home_bench": [{"name": "Cognome", "role": "P|D|C|A", "team": "SQU"}],
  "away_starters": [{"name": "Cognome", "role": "P|D|C|A", "team": "SQU"}],
  "away_bench": [{"name": "Cognome", "role": "P|D|C|A", "team": "SQU"}]
}
Regole:
- I ruoli devono essere solo "P", "D", "C" o "A".
- Mantieni l'ordine esatto di panchina (dalla prima riserva all'ultima).
- Se un dato non è visibile, usa stringa vuota "".
"""


def parse_lineup_screenshot(uploaded_file, api_key: str) -> Dict[str, Any]:
    key = (api_key or "").strip()
    if not key:
        raise ValueError("Inserisci la tua GEMINI_API_KEY per leggere lo screenshot.")

    raw_bytes = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
    img = Image.open(io.BytesIO(raw_bytes))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=85)
    jpeg_bytes = buf.getvalue()

    client = genai.Client(api_key=key)

    models_to_try = [
        "models/gemini-3.8-flash",
        "gemini-3.8-flash",
    ]

    last_err = None
    response_text = ""

    for attempt in range(3):
        for model_name in models_to_try:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                        PROMPT_TEXT,
                    ],
                )
                response_text = (resp.text or "").strip()
                if response_text:
                    break
            except Exception as e:
                last_err = e
        if response_text:
            break
        if attempt < 2:
            time.sleep(2 * (attempt + 1))

    if not response_text:
        raise RuntimeError(f"Impossibile leggere lo screenshot: {last_err}")

    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", response_text, flags=re.IGNORECASE | re.DOTALL).strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    json_str = match.group(0) if match else cleaned
    return json.loads(json_str)
