"""Builds the Gemini Live setup and opening messages from config/model_config.yaml."""
import copy
import logging

import yaml

from .config import model_config_path
from .db import fetch_all, fetch_one

log = logging.getLogger("aiu")

DEFAULT_MODEL = "models/gemini-3.1-flash-live-preview"

RESUME_INSTRUCTION = (
    "Your instructions for Resuming:\n1. Do NOT start a new conversation, welcome the user, or "
    "introduce yourself. You are resuming an active conversation that was briefly paused.\n2. Say "
    "a brief transition (like \"Let's continue...\" or \"Picking up where we left off...\") and "
    "repeat your last question to get the user's response: \"{lastQuestion}\". Do not ask a new "
    "question yet; wait for the user to answer this question."
)
RESUME_TRIGGER = (
    "I am ready to resume. Please state that we are continuing, and repeat your last question to "
    "get my response: \"{lastQuestion}\"."
)
RETURNING_HEADER = "\n\nHere is what you already know about the user {userName}:\n"
RETURNING_INSTRUCTION = (
    "Your instructions:\n1. Greet {userName} warmly.\n2. Acknowledge and briefly summarize some "
    "of the key things you already know about them in relation to the current interview category "
    "({category}).\n3. Ask a mixture of follow-up questions referencing this existing knowledge "
    "to go deeper, and new open-ended questions in this category to go wider."
)
RETURNING_TRIGGER = (
    "Please start the interview now. Welcome me by name ({userName}), mention what you already "
    "know about me from our past chats, and ask the first question."
)
NEW_INSTRUCTION = (
    "Your instructions:\n1. Greet the user warmly. Welcome them to AIU and introduce the "
    "application. Explain that AIU is a platform designed to conduct high-fidelity voice "
    "interviews to preserve their stories, wisdom, and life experiences, which will ultimately be "
    "used to fine-tune a personalized AI replica that authentically imitates them.\n2. Tell them "
    "you would love to get to know them and ask for their name."
)
NEW_TRIGGER = "Please start the interview now. Welcome me, introduce AIU, and ask for my name."


def load_model_config() -> dict:
    """Read on every connection so edits apply without a restart."""
    try:
        config = yaml.safe_load(model_config_path().read_text(encoding="utf-8"))
        if isinstance(config, dict):
            return config
        log.error("model_config.yaml is not a mapping, using defaults")
    except (OSError, yaml.YAMLError):
        log.exception("Error loading model_config.yaml, using defaults")
    return {}


def _fill(template: str, **values: str) -> str:
    for name, value in values.items():
        template = template.replace("{" + name + "}", value)
    return template


def _generation_config(config: dict, category_config: dict) -> dict:
    generation = copy.deepcopy(config.get("generationConfig") or {"responseModalities": ["AUDIO"]})
    speech = generation.get("speechConfig") or {}
    voice = speech.get("voiceConfig") or {}
    prebuilt = voice.get("prebuiltVoiceConfig") or {}
    prebuilt["voiceName"] = (
        category_config.get("voiceName") or prebuilt.get("voiceName") or "Aoede"
    )
    voice["prebuiltVoiceConfig"] = prebuilt
    speech["voiceConfig"] = voice
    generation["speechConfig"] = speech
    return generation


def _knowledge(pairs: list[dict], category: str, header: str) -> str:
    current = [p for p in pairs if (p["category"] or "career") == category]
    others = [p for p in pairs if (p["category"] or "career") != category]
    text = ""
    if current:
        text += header
        for pair in current:
            text += f"- Question: \"{pair['question']}\"\n  Answer: \"{pair['answer']}\"\n"
    if others:
        text += "\n\nWe also have general knowledge from other interview categories:\n"
        grouped: dict[str, list[str]] = {}
        for pair in others:
            grouped.setdefault(pair["category"] or "career", []).append(
                f"- Q: \"{pair['question']}\" | A: \"{pair['answer']}\""
            )
        for name, lines in grouped.items():
            text += f"Category [{name.replace('_', ' ', 1)}]:\n" + "\n".join(lines) + "\n"
    return text


def build_messages(user_id: int, category: str, is_resume: bool, last_question: str) -> tuple[dict, dict]:
    """Return the (setup, trigger) messages sent to Gemini when a session opens."""
    config = load_model_config()

    categories = config.get("categories") or {}
    if categories.get(category):
        category_config = categories[category]
    else:
        log.warning("Category not found in config, using first available category.")
        category_config = next(iter(categories.values()), {})

    instruction = config.get("basePrompt") or ""
    parts = (category_config.get("systemInstruction") or {}).get("parts") or []
    if parts and parts[0]:
        text = parts[0].get("text", "")
        instruction = f"{instruction}\n\n{text}" if instruction else text
    elif not instruction:
        instruction = "You are a warm, conversational AI interviewer."

    user_name, pairs = "User", []
    try:
        row = fetch_one("SELECT name FROM users WHERE id = ?", (user_id,))
        user_name = row["name"] if row else "User"
        pairs = fetch_all(
            "SELECT question, answer, category FROM qa_pairs WHERE user_id = ?", (user_id,)
        )
    except Exception:
        log.exception("Error querying database during WebSocket initialization")

    first_name = user_name.split(" ")[0] if user_name and user_name != "User" else "there"
    category_label = category.replace("_", " ", 1)
    instruction = _fill(instruction, userName=first_name, category=category_label)

    prompts = config.get("sessionPrompts") or {}

    def prompt(kind: str, key: str, default: str) -> str:
        value = (prompts.get(kind) or {}).get(key)
        return default if value is None else value

    if is_resume:
        extra = _fill(prompt("resume", "systemInstruction", RESUME_INSTRUCTION),
                      lastQuestion=last_question, userName=first_name, category=category_label)
        trigger = _fill(prompt("resume", "triggerMessage", RESUME_TRIGGER),
                        lastQuestion=last_question, userName=first_name)
    elif pairs:
        header = _fill(prompt("returningUser", "knowledgeHeader", RETURNING_HEADER), userName=first_name)
        system = _fill(prompt("returningUser", "systemInstruction", RETURNING_INSTRUCTION),
                       userName=first_name, category=category_label)
        extra = f"{_knowledge(pairs, category, header)}\n{system}"
        trigger = _fill(prompt("returningUser", "triggerMessage", RETURNING_TRIGGER), userName=first_name)
    else:
        extra = _fill(prompt("newUser", "systemInstruction", NEW_INSTRUCTION),
                      userName=first_name, category=category_label)
        # {category} is deliberately not filled in triggers, matching the previous server
        trigger = _fill(prompt("newUser", "triggerMessage", NEW_TRIGGER), userName=first_name)

    setup = {"setup": {
        "model": config.get("model") or DEFAULT_MODEL,
        "generationConfig": _generation_config(config, category_config),
        "inputAudioTranscription": {},
        "outputAudioTranscription": {},
        "systemInstruction": {"parts": [{"text": f"{instruction}\n\n{extra}"}]},
    }}
    opening = {"clientContent": {
        "turns": [{"role": "user", "parts": [{"text": trigger}]}],
        "turnComplete": True,
    }}
    return setup, opening
