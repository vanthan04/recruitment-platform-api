from __future__ import annotations

from app.common.constants.application_status_label import application_status_label_vi


def application_status_changed_text(status: str) -> str:
    """The line posted into a conversation when its application changes status —
    the same label as the status badge and the notification."""
    return f'Đơn ứng tuyển đã chuyển sang trạng thái "{application_status_label_vi(status)}".'


def application_status_system_message_key(application_id: str, status: str) -> str:
    """Deterministic idempotency key for that line: an application reaches a given
    status once, so a redelivered event collides on (conversationId, clientMessageId)."""
    return f"system:application-status:{application_id}:{status}"
