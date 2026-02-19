"""
Forex Signal Bot - Telegram Sender
Sends plain-text signals to a Telegram chat/channel via Bot API.
"""
from __future__ import annotations

import asyncio
import logging

import aiohttp

import config

logger = logging.getLogger(__name__)

_API_BASE = "https://api.telegram.org/bot{token}/sendMessage"


async def send_signal(text: str) -> bool:
    """
    POST the formatted signal text to Telegram.

    Returns ``True`` on success, ``False`` on failure.
    Token and chat_id are read from ``config``.
    """
    if not config.BOT_TOKEN:
        logger.error("BOT_TOKEN is not set — cannot send signal")
        return False
    if not config.CHAT_ID:
        logger.error("CHAT_ID is not set — cannot send signal")
        return False

    url = _API_BASE.format(token=config.BOT_TOKEN)
    payload = {
        "chat_id": config.CHAT_ID,
        "text": text,
        "parse_mode": None,  # plain text, no markdown
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status == 200:
                    logger.info("Signal sent to Telegram (chat=%s)", config.CHAT_ID)
                    return True
                body = await resp.text()
                logger.error(
                    "Telegram API error %s: %s", resp.status, body
                )
                return False
    except asyncio.TimeoutError:
        logger.error("Telegram send timed out")
        return False
    except Exception as exc:
        logger.error("Telegram send failed: %s", exc)
        return False
