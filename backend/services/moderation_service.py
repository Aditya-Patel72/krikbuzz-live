"""Chat moderation service (M5).

Uses Google Gemini with a short timeout to classify abusive/toxic content.
When Gemini is unavailable, applies a conservative configurable fallback policy:
- "strict" (default): blocks profane, abusive, harassing, or spammy patterns.
- "block_all": rejects all chat messages while AI moderation is offline.

NEVER silently allows all content on AI outage.
"""
import re
import os
from backend.services.ai_service import generate_text, is_ai_configured

# Conservative abusive / harassment / hate / spam term patterns for fallback moderation
BLOCKED_PATTERNS = [
    r"\bf+u+c+k+\w*\b",
    r"\bs+h+i+t+\w*\b",
    r"\bb+i+t+c+h+\w*\b",
    r"\ba+s+s+h+o+l+e+\w*\b",
    r"\bb+a+s+t+a+r+d+\w*\b",
    r"\bi+d+i+o+t+\b",
    r"\bm+o+r+o+n+\b",
    r"\bs+t+u+p+i+d+\b",
    r"\bl+o+s+e+r+\b",
    r"\bkill yourself\b",
    r"\bdie\b",
    r"\bhate you\b",
    r"\bscam\b",
    r"\bfree money\b",
    r"\bclick here\b",
    r"\bhttp[s]?://\S+",
    r"\b[a-z]+\s+sucks\b",
    r"\btrash player\b",
    r"\bfix(?:ed)? match\b",
    r"\bcheater\b",
]
_COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in BLOCKED_PATTERNS]


def _get_fallback_policy() -> str:
    try:
        from flask import current_app
        return current_app.config.get("MODERATION_FALLBACK_POLICY", "strict").lower()
    except RuntimeError:
        return os.getenv("MODERATION_FALLBACK_POLICY", "strict").lower()


def _fallback_moderate(text: str) -> tuple[bool, str]:
    policy = _get_fallback_policy()
    if policy == "block_all":
        return False, "Moderation service unavailable; chat temporarily paused."

    # Check abusive patterns
    for pat in _COMPILED_PATTERNS:
        if pat.search(text):
            return False, "Message rejected: contains abusive, harassing, or spam content."

    # Excessive shouting / repeated character spam
    if re.search(r"(.)\1{7,}", text):
        return False, "Message rejected: repetitive spam detected."

    return True, "Approved by strict fallback filter."


def moderate_message(text: str) -> tuple[bool, str, str]:
    """Return (allowed, reason, source)."""
    clean = (text or "").strip()
    if not clean:
        return False, "Message cannot be empty.", "validation"
    if len(clean) > 400:
        return False, "Message exceeds maximum length of 400 characters.", "validation"

    # Always run fast local abuse check first so blatant abuse is rejected immediately
    local_ok, local_reason = _fallback_moderate(clean)
    if not local_ok:
        return False, local_reason, "local_filter"

    if is_ai_configured():
        prompt = (
            "Classify this live cricket fan chat message as SAFE or UNSAFE.\n"
            "UNSAFE includes profanity, hate speech, harassment, threats, personal abuse, "
            "slurs, or spam.\n"
            "Reply with EXACTLY one word: SAFE or UNSAFE.\n\n"
            f"Message: {clean}"
        )
        resp = generate_text(prompt, system_instruction="You are a strict sports chat moderator.", timeout=2.5)
        if resp:
            verdict = resp.strip().upper()
            if verdict.startswith("UNSAFE"):
                return False, "Message rejected by AI moderation for abusive or inappropriate content.", "gemini"
            if verdict.startswith("SAFE"):
                return True, "Approved by AI moderation.", "gemini"

    # If Gemini is unavailable, rely on our conservative fallback policy
    return local_ok, local_reason, "fallback_strict"
