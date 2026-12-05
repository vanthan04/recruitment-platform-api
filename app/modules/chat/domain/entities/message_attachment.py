from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from app.common.utils.time import utcnow


@dataclass(kw_only=True)
class MessageAttachment:
    file_name: str
    # Holds a private storage key until MessageAttachmentUrlResolver turns it
    # into a signed URL at read time (the field name is historical).
    file_url: str
    mime_type: str
    file_size: int
    message_id: str = ""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=utcnow)
