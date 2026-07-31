"""Tamper-evident, hash-chained append-only audit log.

Each entry stores the SHA-256 hash of the previous entry's canonical
serialization alongside its own payload, forming a hash chain analogous to a
minimal append-only ledger. Entries are written as JSON Lines (one JSON
object per line) so the log file can be tailed, shipped, and diffed with
standard tooling. :func:`verify_chain_integrity` walks the chain and
detects any entry that was edited, removed, or reordered after the fact.

This module intentionally has no external dependencies beyond the standard
library, so it can be dropped into any Python service without pulling in a
ledger/blockchain framework.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS_HASH = "0" * 64


@dataclass(frozen=True)
class AuditEntry:
    """A single hash-chained audit log entry."""

    seq: int
    timestamp: str
    event_type: str
    actor: str
    payload: dict[str, Any]
    prev_hash: str
    entry_hash: str

    def to_json_line(self) -> str:
        """Serialize this entry to a single JSON line."""
        return json.dumps(
            {
                "seq": self.seq,
                "timestamp": self.timestamp,
                "event_type": self.event_type,
                "actor": self.actor,
                "payload": self.payload,
                "prev_hash": self.prev_hash,
                "entry_hash": self.entry_hash,
            },
            sort_keys=True,
        )

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "AuditEntry":
        return AuditEntry(
            seq=data["seq"],
            timestamp=data["timestamp"],
            event_type=data["event_type"],
            actor=data["actor"],
            payload=data["payload"],
            prev_hash=data["prev_hash"],
            entry_hash=data["entry_hash"],
        )


def _compute_entry_hash(
    seq: int,
    timestamp: str,
    event_type: str,
    actor: str,
    payload: dict[str, Any],
    prev_hash: str,
) -> str:
    """Compute the SHA-256 hash binding an entry's content to its predecessor."""
    canonical = json.dumps(
        {
            "seq": seq,
            "timestamp": timestamp,
            "event_type": event_type,
            "actor": actor,
            "payload": payload,
            "prev_hash": prev_hash,
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class ChainVerificationResult:
    """Result of :func:`verify_chain_integrity`."""

    is_valid: bool
    entry_count: int
    first_invalid_seq: int | None = None
    error: str | None = None


class AuditLog:
    """An append-only, hash-chained audit log backed by a JSON Lines file."""

    def __init__(self, log_path: Path | str) -> None:
        """Open (or create) the audit log file at ``log_path``.

        Args:
            log_path: Path to the JSON Lines log file. Parent directories
                are created if they do not exist. If the file already
                exists, new entries continue its existing hash chain.
        """
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.log_path.exists():
            self.log_path.touch()

    def _last_entry(self) -> AuditEntry | None:
        entries = self.read_entries()
        return entries[-1] if entries else None

    def append(
        self, event_type: str, actor: str, payload: dict[str, Any] | None = None
    ) -> AuditEntry:
        """Append a new event to the log, chained to the previous entry.

        Args:
            event_type: A short label for the kind of event, e.g.
                ``"policy_decision"`` or ``"approval_granted"``.
            actor: Identifier for who/what triggered the event (agent role,
                user id, or system component name).
            payload: Arbitrary JSON-serializable event details.

        Returns:
            The newly written :class:`AuditEntry`.
        """
        payload = payload or {}
        last = self._last_entry()
        seq = (last.seq + 1) if last else 1
        prev_hash = last.entry_hash if last else GENESIS_HASH
        timestamp = datetime.now(timezone.utc).isoformat()

        entry_hash = _compute_entry_hash(seq, timestamp, event_type, actor, payload, prev_hash)
        entry = AuditEntry(
            seq=seq,
            timestamp=timestamp,
            event_type=event_type,
            actor=actor,
            payload=payload,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )

        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(entry.to_json_line() + "\n")

        return entry

    def read_entries(self) -> list[AuditEntry]:
        """Read and parse every entry currently in the log file, in order."""
        entries: list[AuditEntry] = []
        with self.log_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                entries.append(AuditEntry.from_dict(json.loads(line)))
        return entries

    def verify_chain_integrity(self) -> ChainVerificationResult:
        """Walk the hash chain and verify no entry has been tampered with.

        Recomputes each entry's hash from its stored fields and checks that
        it matches both the stored ``entry_hash`` and the ``prev_hash``
        recorded by the following entry. Any mismatch -- from an edited
        payload, a deleted entry, or reordered lines -- is detected.

        Returns:
            A :class:`ChainVerificationResult` describing whether the chain
            is valid and, if not, the sequence number where it first breaks.
        """
        entries = self.read_entries()
        expected_prev_hash = GENESIS_HASH

        for entry in entries:
            if entry.prev_hash != expected_prev_hash:
                return ChainVerificationResult(
                    is_valid=False,
                    entry_count=len(entries),
                    first_invalid_seq=entry.seq,
                    error=(
                        f"Entry seq={entry.seq} has prev_hash={entry.prev_hash!r}, "
                        f"expected {expected_prev_hash!r}."
                    ),
                )

            recomputed = _compute_entry_hash(
                entry.seq,
                entry.timestamp,
                entry.event_type,
                entry.actor,
                entry.payload,
                entry.prev_hash,
            )
            if recomputed != entry.entry_hash:
                return ChainVerificationResult(
                    is_valid=False,
                    entry_count=len(entries),
                    first_invalid_seq=entry.seq,
                    error=(
                        f"Entry seq={entry.seq} hash mismatch: stored={entry.entry_hash!r}, "
                        f"recomputed={recomputed!r}. Payload may have been altered."
                    ),
                )

            expected_prev_hash = entry.entry_hash

        return ChainVerificationResult(is_valid=True, entry_count=len(entries))
