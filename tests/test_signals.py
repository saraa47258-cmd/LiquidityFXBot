"""
Unit tests for: parser, validator, signal_id, deduplication
Run: python -m pytest tests/ -v
"""
from __future__ import annotations

import hashlib
import os
import sys
import sqlite3
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

import pytest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config
from parser import parse_signal, Signal, entry_as_float
from validator import validate_signal, ValidationResult
from signal_id import generate_signal_id
import storage
from deduplication import check_duplicate


# ════════════════════════════════════════════════
#  PARSER TESTS
# ════════════════════════════════════════════════
class TestParser:
    def test_valid_buy_signal(self):
        sig = parse_signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert sig is not None
        assert sig.pair == "EURUSD"
        assert sig.direction == "BUY"
        assert sig.entry == "1.0845"

    def test_valid_sell_signal(self):
        sig = parse_signal("GBPUSD", "SELL", "1.2710", "1.2760", "1.2680", "1.2650", "1.2620")
        assert sig is not None
        assert sig.direction == "SELL"

    def test_entry_range(self):
        sig = parse_signal("GBPUSD", "SELL", "1.2710-1.2720", "1.2760", "1.2680", "1.2650", "1.2620")
        assert sig is not None
        assert sig.entry == "1.2710-1.2720"

    def test_entry_as_float_single(self):
        assert entry_as_float("1.0845") == 1.0845

    def test_entry_as_float_range(self):
        mid = entry_as_float("1.2710-1.2720")
        assert abs(mid - 1.2715) < 1e-6

    def test_rejected_pair(self):
        sig = parse_signal("XAUUSD", "BUY", "2000.0", "1990.0", "2010.0", "2020.0", "2030.0")
        assert sig is None

    def test_rejected_direction(self):
        sig = parse_signal("EURUSD", "HOLD", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert sig is None

    def test_invalid_price_format(self):
        sig = parse_signal("EURUSD", "BUY", "abc", "1.0815", "1.0870", "1.0890", "1.0920")
        assert sig is None

    def test_invalid_tp_format(self):
        sig = parse_signal("EURUSD", "BUY", "1.0845", "1.0815", "bad", "1.0890", "1.0920")
        assert sig is None

    def test_case_insensitive_pair(self):
        sig = parse_signal("eurusd", "buy", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert sig is not None
        assert sig.pair == "EURUSD"
        assert sig.direction == "BUY"

    def test_whitespace_trimming(self):
        sig = parse_signal("  EURUSD  ", " BUY ", " 1.0845 ", " 1.0815 ", " 1.0870 ", " 1.0890 ", " 1.0920 ")
        assert sig is not None
        assert sig.pair == "EURUSD"

    def test_format_message(self):
        sig = Signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        msg = sig.format_message()
        assert "EURUSD | BUY" in msg
        assert "Entry: 1.0845" in msg
        assert "SL: 1.0815" in msg
        assert "TP1: 1.0870" in msg
        assert "TP2: 1.0890" in msg
        assert "TP3: 1.0920" in msg
        # No emojis
        for ch in "🏆⚡📊📈🏦👇🔹💰":
            assert ch not in msg

    def test_format_message_range_entry(self):
        sig = Signal("GBPUSD", "SELL", "1.2710-1.2720", "1.2760", "1.2680", "1.2650", "1.2620")
        msg = sig.format_message()
        assert "Entry: 1.2710-1.2720" in msg


# ════════════════════════════════════════════════
#  VALIDATOR TESTS
# ════════════════════════════════════════════════
class TestValidator:
    def test_valid_buy(self):
        sig = Signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        r = validate_signal(sig)
        assert r.valid is True

    def test_invalid_buy_sl_above_entry(self):
        sig = Signal("EURUSD", "BUY", "1.0845", "1.0900", "1.0870", "1.0890", "1.0920")
        r = validate_signal(sig)
        assert r.valid is False
        assert "SL" in r.reason

    def test_invalid_buy_tp_below_entry(self):
        sig = Signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0800", "1.0890", "1.0920")
        r = validate_signal(sig)
        assert r.valid is False
        assert "TP1" in r.reason

    def test_valid_sell(self):
        sig = Signal("GBPUSD", "SELL", "1.2710", "1.2760", "1.2680", "1.2650", "1.2620")
        r = validate_signal(sig)
        assert r.valid is True

    def test_invalid_sell_sl_below_entry(self):
        sig = Signal("GBPUSD", "SELL", "1.2710", "1.2600", "1.2680", "1.2650", "1.2620")
        r = validate_signal(sig)
        assert r.valid is False
        assert "SL" in r.reason

    def test_invalid_sell_tp_above_entry(self):
        sig = Signal("GBPUSD", "SELL", "1.2710", "1.2760", "1.2750", "1.2650", "1.2620")
        r = validate_signal(sig)
        assert r.valid is False
        assert "TP1" in r.reason

    def test_buy_with_range_entry(self):
        sig = Signal("EURUSD", "BUY", "1.0840-1.0850", "1.0815", "1.0870", "1.0890", "1.0920")
        r = validate_signal(sig)
        assert r.valid is True

    def test_sell_with_range_entry(self):
        sig = Signal("GBPUSD", "SELL", "1.2710-1.2720", "1.2760", "1.2680", "1.2650", "1.2620")
        r = validate_signal(sig)
        assert r.valid is True


# ════════════════════════════════════════════════
#  SIGNAL ID TESTS
# ════════════════════════════════════════════════
class TestSignalId:
    def test_format(self):
        sid = generate_signal_id("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert sid.startswith("SIG-")
        assert len(sid) == 20  # "SIG-" + 16 hex chars

    def test_deterministic(self):
        args = ("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert generate_signal_id(*args) == generate_signal_id(*args)

    def test_different_pair_different_id(self):
        a = generate_signal_id("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        b = generate_signal_id("GBPUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert a != b

    def test_different_direction_different_id(self):
        a = generate_signal_id("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        b = generate_signal_id("EURUSD", "SELL", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert a != b

    def test_hex_characters(self):
        sid = generate_signal_id("USDJPY", "SELL", "150.00", "150.50", "149.50", "149.00", "148.50")
        hex_part = sid[4:]
        assert all(c in "0123456789abcdef" for c in hex_part)


# ════════════════════════════════════════════════
#  DEDUPLICATION TESTS (with temp SQLite DB)
# ════════════════════════════════════════════════
@pytest.fixture(autouse=False)
def temp_db(tmp_path, monkeypatch):
    """Use a temporary SQLite database for each test."""
    db_path = str(tmp_path / "test_signals.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    storage.init_db()
    return db_path


class TestDeduplication:
    def test_first_signal_passes(self, temp_db):
        sig = Signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        sid = generate_signal_id(sig.pair, sig.direction, sig.entry, sig.sl, sig.tp1, sig.tp2, sig.tp3)
        assert check_duplicate(sig, sid) is None

    def test_exact_duplicate_blocked(self, temp_db):
        sig = Signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        sid = generate_signal_id(sig.pair, sig.direction, sig.entry, sig.sl, sig.tp1, sig.tp2, sig.tp3)
        storage.insert_signal(sid, sig.pair, sig.direction, sig.entry, sig.sl, sig.tp1, sig.tp2, sig.tp3)
        reason = check_duplicate(sig, sid)
        assert reason is not None
        assert "already exists" in reason

    def test_recent_same_entry_blocked(self, temp_db, monkeypatch):
        monkeypatch.setattr(config, "DUPLICATE_WINDOW_MINUTES", 60)
        sig = Signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        # Store with a different signal_id but same pair+dir+entry
        storage.insert_signal("SIG-0000000000000001", sig.pair, sig.direction, sig.entry, sig.sl, sig.tp1, sig.tp2, sig.tp3)
        new_sid = "SIG-0000000000000002"
        reason = check_duplicate(sig, new_sid)
        assert reason is not None
        assert "sent within" in reason

    def test_pair_cooldown_blocked(self, temp_db, monkeypatch):
        monkeypatch.setattr(config, "PAIR_COOLDOWN_MINUTES", 10)
        monkeypatch.setattr(config, "DUPLICATE_WINDOW_MINUTES", 0)  # disable window check
        sig1 = Signal("EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        storage.insert_signal("SIG-aaa0000000000001", sig1.pair, sig1.direction, sig1.entry, sig1.sl, sig1.tp1, sig1.tp2, sig1.tp3)
        # Different signal same pair
        sig2 = Signal("EURUSD", "SELL", "1.0900", "1.0950", "1.0880", "1.0860", "1.0830")
        sid2 = "SIG-bbb0000000000002"
        reason = check_duplicate(sig2, sid2)
        assert reason is not None
        assert "cooldown" in reason

    def test_daily_cap_blocked(self, temp_db, monkeypatch):
        monkeypatch.setattr(config, "MAX_SIGNALS_PER_DAY", 2)
        monkeypatch.setattr(config, "PAIR_COOLDOWN_MINUTES", 0)
        monkeypatch.setattr(config, "DUPLICATE_WINDOW_MINUTES", 0)
        # Insert 2 signals
        storage.insert_signal("SIG-cap0000000000001", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        storage.insert_signal("SIG-cap0000000000002", "GBPUSD", "SELL", "1.2710", "1.2760", "1.2680", "1.2650", "1.2620")
        sig = Signal("USDJPY", "BUY", "150.00", "149.50", "150.50", "151.00", "151.50")
        reason = check_duplicate(sig, "SIG-cap0000000000003")
        assert reason is not None
        assert "Daily cap" in reason

    def test_different_pair_passes_after_first(self, temp_db, monkeypatch):
        monkeypatch.setattr(config, "PAIR_COOLDOWN_MINUTES", 0)
        monkeypatch.setattr(config, "DUPLICATE_WINDOW_MINUTES", 0)
        storage.insert_signal("SIG-diff000000000001", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        sig2 = Signal("GBPUSD", "SELL", "1.2710", "1.2760", "1.2680", "1.2650", "1.2620")
        reason = check_duplicate(sig2, "SIG-diff000000000002")
        assert reason is None


# ════════════════════════════════════════════════
#  STORAGE TESTS
# ════════════════════════════════════════════════
class TestStorage:
    def test_init_and_insert(self, temp_db):
        ok = storage.insert_signal("SIG-st00000000000001", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert ok is True

    def test_duplicate_insert_fails(self, temp_db):
        storage.insert_signal("SIG-st00000000000002", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        ok = storage.insert_signal("SIG-st00000000000002", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert ok is False

    def test_signal_exists(self, temp_db):
        assert storage.signal_exists("SIG-nope0000000000") is False
        storage.insert_signal("SIG-nope0000000000", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert storage.signal_exists("SIG-nope0000000000") is True

    def test_signals_today_count(self, temp_db):
        assert storage.get_signals_today() == 0
        storage.insert_signal("SIG-cnt0000000000001", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        assert storage.get_signals_today() == 1

    def test_mark_sent(self, temp_db):
        storage.insert_signal("SIG-sent000000000001", "EURUSD", "BUY", "1.0845", "1.0815", "1.0870", "1.0890", "1.0920")
        storage.mark_sent("SIG-sent000000000001")
        # No exception means success; verify via raw query
        conn = sqlite3.connect(temp_db)
        row = conn.execute("SELECT sent FROM signals WHERE signal_id = ?", ("SIG-sent000000000001",)).fetchone()
        assert row[0] == 1
        conn.close()
