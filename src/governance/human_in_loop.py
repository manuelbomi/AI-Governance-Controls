"""Human-in-the-loop approval workflow for high-risk AI actions.

Implements a small state machine for actions flagged ``REQUIRE_APPROVAL`` by
the policy engine:

    PENDING -> APPROVED -> EXECUTED
    PENDING -> REJECTED
    PENDING -> EXPIRED  (if not resolved before the request's expiry time)

Each approval request records who requested it, who approved/rejected it,
when, and why -- forming the human-oversight evidence trail referenced by
the audit log and evidence generator.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum


class ApprovalStatus(str, Enum):
    """Lifecycle states of an approval request."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    EXECUTED = "EXECUTED"


class ApprovalError(Exception):
    """Raised when an approval request transition is not permitted."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class ApprovalRequest:
    """A single human-in-the-loop approval request and its resolution history.

    Attributes:
        request_id: Unique identifier for this request.
        agent_role: The AI agent role that requested the action.
        action: The action/tool the agent wants to perform.
        requested_by: Identifier for the requesting agent/system.
        reason: Why approval is required (typically the policy engine's
            reason string).
        created_at: When the request was created (UTC).
        expires_at: When the request expires if left unresolved.
        status: Current lifecycle status.
        resolved_by: Who approved/rejected the request, once resolved.
        resolved_at: When the request was resolved.
        resolution_reason: Free-text reason given by the approver.
    """

    agent_role: str
    action: str
    requested_by: str
    reason: str
    ttl: timedelta = field(default=timedelta(hours=24))
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=_utcnow)
    status: ApprovalStatus = field(default=ApprovalStatus.PENDING)
    resolved_by: str | None = None
    resolved_at: datetime | None = None
    resolution_reason: str | None = None

    @property
    def expires_at(self) -> datetime:
        return self.created_at + self.ttl

    def _refresh_expiry(self) -> None:
        """Transition PENDING -> EXPIRED in place if the TTL has elapsed."""
        if self.status == ApprovalStatus.PENDING and _utcnow() > self.expires_at:
            self.status = ApprovalStatus.EXPIRED

    def approve(self, approved_by: str, reason: str = "") -> None:
        """Approve a pending request.

        Raises:
            ApprovalError: If the request is not currently PENDING (including
                the case where it has just expired).
        """
        self._refresh_expiry()
        if self.status != ApprovalStatus.PENDING:
            raise ApprovalError(
                f"Cannot approve request {self.request_id} in status {self.status.value}."
            )
        self.status = ApprovalStatus.APPROVED
        self.resolved_by = approved_by
        self.resolved_at = _utcnow()
        self.resolution_reason = reason

    def reject(self, rejected_by: str, reason: str = "") -> None:
        """Reject a pending request.

        Raises:
            ApprovalError: If the request is not currently PENDING.
        """
        self._refresh_expiry()
        if self.status != ApprovalStatus.PENDING:
            raise ApprovalError(
                f"Cannot reject request {self.request_id} in status {self.status.value}."
            )
        self.status = ApprovalStatus.REJECTED
        self.resolved_by = rejected_by
        self.resolved_at = _utcnow()
        self.resolution_reason = reason

    def mark_executed(self) -> None:
        """Mark an approved request as executed, completing the workflow.

        Raises:
            ApprovalError: If the request has not been APPROVED.
        """
        if self.status != ApprovalStatus.APPROVED:
            raise ApprovalError(
                f"Cannot execute request {self.request_id} in status {self.status.value}; "
                "it must be APPROVED first."
            )
        self.status = ApprovalStatus.EXECUTED

    def is_expired(self) -> bool:
        """Return True if this request is PENDING but past its TTL."""
        self._refresh_expiry()
        return self.status == ApprovalStatus.EXPIRED


class ApprovalQueue:
    """An in-memory queue of approval requests, keyed by request id."""

    def __init__(self) -> None:
        self._requests: dict[str, ApprovalRequest] = {}

    def submit(
        self,
        agent_role: str,
        action: str,
        requested_by: str,
        reason: str,
        ttl: timedelta = timedelta(hours=24),
    ) -> ApprovalRequest:
        """Create and enqueue a new approval request in PENDING status."""
        request = ApprovalRequest(
            agent_role=agent_role,
            action=action,
            requested_by=requested_by,
            reason=reason,
            ttl=ttl,
        )
        self._requests[request.request_id] = request
        return request

    def get(self, request_id: str) -> ApprovalRequest:
        """Look up a request by id.

        Raises:
            KeyError: If no request with that id exists.
        """
        return self._requests[request_id]

    def pending(self) -> list[ApprovalRequest]:
        """Return all requests currently in PENDING status (after expiry refresh)."""
        result = []
        for request in self._requests.values():
            request._refresh_expiry()
            if request.status == ApprovalStatus.PENDING:
                result.append(request)
        return result

    def all_requests(self) -> list[ApprovalRequest]:
        """Return every request ever submitted to this queue."""
        return list(self._requests.values())
