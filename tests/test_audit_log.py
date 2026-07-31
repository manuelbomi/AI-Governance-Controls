"""Tests for governance.audit_log."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from governance.audit_log import GENESIS_HASH, AuditLog


@pytest.fixture()
def log_path(tmp_path: Path) -> Path:
    return tmp_path / "audit.jsonl"


def test_first_entry_chains_to_genesis_hash(log_path: Path):
    log = AuditLog(log_path)
    entry = log.append("test_event", "tester", {"detail": "first"})
    assert entry.prev_hash == GENESIS_HASH
    assert entry.seq == 1


def test_sequential_entries_chain_together(log_path: Path):
    log = AuditLog(log_path)
    e1 = log.append("event_a", "tester", {})
    e2 = log.append("event_b", "tester", {})
    e3 = log.append("event_c", "tester", {})
    assert e2.prev_hash == e1.entry_hash
    assert e3.prev_hash == e2.entry_hash
    assert (e1.seq, e2.seq, e3.seq) == (1, 2, 3)


def test_verify_chain_integrity_passes_on_untampered_log(log_path: Path):
    log = AuditLog(log_path)
    for i in range(5):
        log.append("event", "tester", {"i": i})
    result = log.verify_chain_integrity()
    assert result.is_valid
    assert result.entry_count == 5
    assert result.first_invalid_seq is None


def test_verify_chain_integrity_detects_payload_tampering(log_path: Path):
    log = AuditLog(log_path)
    log.append("event", "tester", {"amount": 100})
    log.append("event", "tester", {"amount": 200})

    lines = log_path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[0])
    tampered["payload"]["amount"] = 999999  # tamper without recomputing hash
    lines[0] = json.dumps(tampered, sort_keys=True)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    result = log.verify_chain_integrity()
    assert not result.is_valid
    assert result.first_invalid_seq == 1
    assert "hash mismatch" in result.error


def test_verify_chain_integrity_detects_deleted_entry(log_path: Path):
    log = AuditLog(log_path)
    log.append("event_a", "tester", {})
    log.append("event_b", "tester", {})
    log.append("event_c", "tester", {})

    lines = log_path.read_text(encoding="utf-8").splitlines()
    del lines[1]  # remove the middle entry
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    result = log.verify_chain_integrity()
    assert not result.is_valid
    assert result.first_invalid_seq == 3


def test_reopening_existing_log_continues_chain(log_path: Path):
    log1 = AuditLog(log_path)
    log1.append("event_a", "tester", {})

    log2 = AuditLog(log_path)
    entry = log2.append("event_b", "tester", {})
    assert entry.seq == 2

    result = log2.verify_chain_integrity()
    assert result.is_valid
    assert result.entry_count == 2


def test_entries_are_valid_json_lines(log_path: Path):
    log = AuditLog(log_path)
    log.append("event", "tester", {"nested": {"a": 1, "b": [1, 2, 3]}})
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed["event_type"] == "event"
    assert parsed["payload"]["nested"]["b"] == [1, 2, 3]
