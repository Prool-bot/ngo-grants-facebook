"""Publish exactly one approved Telegram thank-you to NGO Grants subscribers.

No pinned edits, no private messages, no catalog replay and no retries.
The durable GitHub receipt is reserved *before* sending to avoid duplicates.
"""
from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import html
import json
import os
from pathlib import Path
import re

from mini_app_public_preflight import telegram
from mini_app_public_launch import bot_write, github_api

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "launches" / "thanks_catalog_subscribers_2026-12-05.html"
RECORD = "launches/thanks_catalog_subscribers_2026-12-05.json"
CHANNEL = "@ngo_grants"
APPROVAL = "YES_PUBLISH_APPROVED_CATALOG_THANKS_20261205_ONCE"


def payload():
    article = ARTICLE.read_text(encoding="utf-8").strip()
    stripped = re.sub(r"</?b>", "", article)
    plain = html.unescape(stripped)
    length = len(plain.encode("utf-16-le")) // 2
    assert 1 <= length <= 4096, "Telegram text limit"
    assert "\n" not in article and "\r" not in article, "One paragraph only"
    assert article.count("<b>") == 2 and article.count("</b>") == 2, "Formatting mismatch"
    assert "<" not in stripped and ">" not in stripped, "Unexpected HTML markup"
    assert plain.startswith("💙💛 ДЯКУЄМО ВСІМ, ХТО ЗАМОВЛЯЄ ГРАНТОВІ КАТАЛОГИ")
    assert plain.endswith("кориснішим для кожного!")
    assert "пошуком за хештегами" in plain
    return {
        "chat_id": CHANNEL, "text": article, "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": True},
    }, plain


def main():
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REF") != "refs/heads/main"
            or os.getenv("GITHUB_REPOSITORY") != "Prool-bot/ngo-grants-facebook"
            or os.getenv("NGO_CATALOG_THANKS_APPROVED") != APPROVAL):
        raise RuntimeError("No approval for subscriber-facing publication")
    data, plain = payload()
    token = os.environ["NGO_GRANTS_AI_BOT_TOKEN"].strip()
    if not token:
        raise RuntimeError("Bot credentials unavailable")
    bot = telegram("getMe", token=token)
    chat = telegram("getChat", {"chat_id": CHANNEL}, token=token)
    if (bot.get("username") != "ngogratsAI_bot"
            or chat.get("username") != "ngo_grants"
            or chat.get("type") != "channel"):
        raise RuntimeError("Target channel or bot mismatch")
    rights = telegram(
        "getChatMember", {"chat_id": CHANNEL, "user_id": bot["id"]},
        token=token,
    )
    if rights.get("status") != "creator" and not (
            rights.get("status") == "administrator"
            and rights.get("can_post_messages") is True):
        raise RuntimeError("Bot is not permitted to post to channel")
    if github_api("GET", "contents/" + RECORD + "?ref=main")[0] != 404:
        raise RuntimeError("Previously attempted; will not post again")

    recorded = {
        "status": "attempted",
        "channel": CHANNEL,
        "run_id": os.getenv("GITHUB_RUN_ID"),
        "characters": len(plain),
        "utf16": len(plain.encode("utf-16-le")) // 2,
        "sha256": hashlib.sha256(plain.encode("utf-8")).hexdigest(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    def encoded():
        return base64.b64encode(
            json.dumps(recorded, ensure_ascii=False, indent=2).encode("utf-8")
        ).decode("ascii")

    code, result = github_api(
        "PUT", "contents/" + RECORD,
        {
            "branch": "main",
            "message": "Reserve one-time approved catalog thank-you publication",
            "content": encoded(),
        }
    )
    sha = (result.get("content") or {}).get("sha")
    if code != 201 or not sha:
        raise RuntimeError("Durable one-time publication lock failed; no send")

    result = bot_write("sendMessage", data, token=token)
    mid = result.get("message_id") if isinstance(result, dict) else None
    if (not isinstance(mid, int) or mid < 1
            or result.get("chat", {}).get("username") != "ngo_grants"):
        raise RuntimeError("Telegram send result unknown; no automated retry")

    recorded.update({
        "status": "posted", "message_id": mid,
        "url": f"https://t.me/ngo_grants/{mid}",
        "published_at": datetime.now(timezone.utc).isoformat(),
        "text_verified": result.get("text") == plain,
        "bold_entities": sum(
            entity.get("type") == "bold" for entity in result.get("entities", [])
        ),
    })
    # Log the URL before the receipt write: even if GitHub conflicts, the
    # actual Telegram receipt can be found without blindly sending again.
    print("CATALOG_THANKS_POSTED=" + recorded["url"])
    code, _ = github_api(
        "PUT", "contents/" + RECORD,
        {
            "branch": "main", "sha": sha,
            "message": "Record published subscriber thank-you and Telegram ID",
            "content": encoded(),
        }
    )
    if code != 200:
        raise RuntimeError("Sent, but Git receipt update failed; no retry")
    if not recorded["text_verified"] or recorded["bold_entities"] != 2:
        raise RuntimeError("Sent, but Telegram text or bold formatting differs")
    print("CATALOG_THANKS_VERIFIED=True")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, AssertionError) as exc:
        raise SystemExit(str(exc)) from None
