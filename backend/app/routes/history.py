import httpx
from fastapi import APIRouter, Depends

from ..config import GEMINI_REST_URL, settings
from ..db import execute, fetch_all, fetch_one
from ..errors import ApiError
from ..security import current_user
from .common import blank, fields, guard, json_body, text_value

router = APIRouter(prefix="/api", tags=["history"])

PAIR_COLUMNS = "id, user_id, question, answer, category, timestamp"

TRANSCRIBE_PROMPT = (
    "Please transcribe the following audio recording. If you cannot hear anything, "
    "return an empty string. Only return the transcription, nothing else."
)


@router.get("/history")
def get_history(user: dict = Depends(current_user)):
    with guard("Error fetching history"):
        return fetch_all(
            f"SELECT {PAIR_COLUMNS} FROM qa_pairs WHERE user_id = ? ORDER BY timestamp ASC",
            (user["id"],),
        )


@router.post("/pair", status_code=201)
def save_pair(user: dict = Depends(current_user), body=Depends(json_body)):
    with guard("Error saving QA pair"):
        question, answer, category = fields(body, "question", "answer", "category")
        if blank(question) or blank(answer):
            raise ApiError(400, "Question and answer are required")
        pair_id, _ = execute(
            "INSERT INTO qa_pairs (user_id, question, answer, category) VALUES (?, ?, ?, ?)",
            (user["id"], text_value(question), text_value(answer),
             None if blank(category) else text_value(category)),
        )
        return fetch_one(f"SELECT {PAIR_COLUMNS} FROM qa_pairs WHERE id = ?", (pair_id,))


@router.delete("/pair/{pair_id}")
def delete_pair(pair_id: str, user: dict = Depends(current_user)):
    with guard("Error deleting QA pair"):
        execute("DELETE FROM qa_pairs WHERE id = ? AND user_id = ?", (pair_id, user["id"]))
        return {"success": True}


@router.delete("/history")
def clear_history(user: dict = Depends(current_user)):
    with guard("Error clearing history"):
        execute("DELETE FROM qa_pairs WHERE user_id = ?", (user["id"],))
        return {"success": True}


@router.post("/transcribe")
def transcribe(user: dict = Depends(current_user), body=Depends(json_body)):
    with guard("Transcription error", "Failed to transcribe audio"):
        (audio,) = fields(body, "audio")
        if blank(audio):
            raise ApiError(400, "Audio data is required")

        # The key goes in a header so it never appears in a logged URL
        response = httpx.post(
            GEMINI_REST_URL,
            headers={"x-goog-api-key": settings.gemini_api_key},
            json={"contents": [{"parts": [
                {"inlineData": {"mimeType": "audio/mp4", "data": audio}},
                {"text": TRANSCRIBE_PROMPT},
            ]}]},
            timeout=120,
        )
        data = response.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError):
            text = ""
        return {"text": (text or "").strip()}
