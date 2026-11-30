"""Minimal IndicConformer ASR service (separate deployment; never inside the main app or on Vercel).

POST /transcribe  multipart: audio (WAV), language (ISO code, e.g. kn, te)  ->  {"text": "..."}
Optional bearer auth with INDIC_ASR_TOKEN.
"""
from __future__ import annotations

import io
import os

import torch
import torchaudio
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from transformers import AutoModel

MODEL_ID = os.environ.get("INDIC_MODEL_ID", "ai4bharat/indic-conformer-600m-multilingual")
TOKEN = os.environ.get("INDIC_ASR_TOKEN", "")
DECODER = os.environ.get("INDIC_DECODER", "ctc")  # ctc | rnnt

app = FastAPI(title="indic-asr")
_model = None


def model():
    global _model
    if _model is None:
        _model = AutoModel.from_pretrained(MODEL_ID, trust_remote_code=True, token=os.environ.get("HF_TOKEN"))
    return _model


@app.on_event("startup")
def _load() -> None:
    model()


@app.get("/healthz")
def healthz():
    return {"ok": True, "loaded": _model is not None}


@app.post("/transcribe")
async def transcribe(audio: UploadFile = File(...), language: str = Form(...), authorization: str | None = Header(None)):
    if TOKEN and authorization != f"Bearer {TOKEN}":
        raise HTTPException(401, "bad token")
    wav, sr = torchaudio.load(io.BytesIO(await audio.read()))
    wav = torch.mean(wav, dim=0, keepdim=True)
    if sr != 16000:
        wav = torchaudio.transforms.Resample(sr, 16000)(wav)
    with torch.inference_mode():
        text = model()(wav, language, DECODER)
    return {"text": text if isinstance(text, str) else str(text)}
