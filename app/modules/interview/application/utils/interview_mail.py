"""Booking and reminder emails for interviews (port of interview-mail.util.ts)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Literal

from app.common.utils.time import to_naive_utc

# Asia/Ho_Chi_Minh: UTC+7 with no DST (and none since 1975), so a fixed offset
# gives the same result as the zone database without depending on one being
# installed. Without an explicit zone the time would follow the server's
# (commonly UTC in a container) — an interview at 14:00 in Vietnam rendered as
# "07:00" with no hint anything was converted. The zone is also spelled out in
# the string so the time is unambiguous whatever the mail client does.
_VIETNAM = timezone(timedelta(hours=7))

# What Node's ICU prints for vi-VN { dateStyle: 'full', timeStyle: 'short' }:
# "lúc 14:00 Thứ Ba, 10 tháng 3, 2026".
_WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")


def format_date_time(value: datetime) -> str:
    local = to_naive_utc(value).replace(tzinfo=UTC).astimezone(_VIETNAM)
    return (
        f"lúc {local:%H:%M} {_WEEKDAYS[local.weekday()]}, "
        f"{local.day} tháng {local.month}, {local.year} (giờ Việt Nam, GMT+7)"
    )


_ROOM_LINE = (
    "<p>Phỏng vấn online ngay trên nền tảng: đăng nhập, mở mục <b>Lịch phỏng vấn</b>, "
    "chọn buổi phỏng vấn này và vào phòng video.</p>"
)


@dataclass(frozen=True, kw_only=True)
class InterviewMailParams:
    job_title: str
    scheduled_at: datetime
    location: str | None = None
    meeting_link: str | None = None
    use_room: bool = False
    """Held in the platform's own video room."""
    note: str | None = None


@dataclass(frozen=True)
class InterviewEmail:
    subject: str
    html: str


def build_interview_email(
    action: Literal["scheduled", "rescheduled", "cancelled"], params: InterviewMailParams
) -> InterviewEmail:
    job_title = params.job_title
    when = format_date_time(params.scheduled_at)

    if action == "cancelled":
        return InterviewEmail(
            subject=f'Lịch phỏng vấn cho vị trí "{job_title}" đã bị huỷ',
            html=(
                f"<p>Lịch phỏng vấn cho vị trí <b>{job_title}</b> vào lúc <b>{when}</b> "
                "đã bị <b>huỷ</b>.</p>"
            ),
        )

    action_label = "đã được dời sang" if action == "rescheduled" else "đã được lên lịch vào"
    lines = [f"<p>Lịch phỏng vấn cho vị trí <b>{job_title}</b> {action_label} <b>{when}</b>.</p>"]
    if params.meeting_link:
        link = params.meeting_link
        lines.append(f'<p>Link tham gia phỏng vấn online: <a href="{link}">{link}</a></p>')
    if params.use_room:
        lines.append(_ROOM_LINE)
    if params.location:
        lines.append(f"<p>Địa điểm phỏng vấn trực tiếp: {params.location}</p>")
    if params.note:
        lines.append(f"<p>Ghi chú: {params.note}</p>")

    return InterviewEmail(
        subject=(
            f'Lịch phỏng vấn cho vị trí "{job_title}" đã được dời lịch'
            if action == "rescheduled"
            else f'Bạn có lịch phỏng vấn cho vị trí "{job_title}"'
        ),
        html="".join(lines),
    )


def escape_html(value: str) -> str:
    """The reminder mixes in text people typed (a candidate's name, a job title, a
    location, a note) and goes to a *different* person than the one who typed it,
    so — unlike the booking emails above — it is escaped. (A candidate's name must
    not be able to put markup into the recruiter's inbox.)"""
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


_ONE_HOUR = timedelta(hours=1)
_HTTP_LINK = re.compile(r"^https?://", re.IGNORECASE)


def format_time_until(delta: timedelta) -> str:
    """ "khoảng 24 giờ" / "chưa đầy 1 giờ" — how long until the interview, as of
    when the reminder is sent."""
    if delta < _ONE_HOUR:
        return "chưa đầy 1 giờ"
    # Math.round: halves round up (Python's round() would round them to even).
    hours = int(delta / _ONE_HOUR + 0.5)
    return f"khoảng {hours} giờ"


@dataclass(frozen=True, kw_only=True)
class InterviewReminderParams(InterviewMailParams):
    now: datetime
    """Sent-at time, so the "còn khoảng N giờ" is accurate for this send."""
    audience: Literal["candidate", "recruiter"]
    """Who the email is for: the candidate is told about the job, the recruiter
    about the candidate."""
    candidate_name: str | None = None
    """The other person's name (the candidate's, for the recruiter's email)."""


def build_interview_reminder_email(params: InterviewReminderParams) -> InterviewEmail:
    until = format_time_until(params.scheduled_at - params.now)
    title = escape_html(params.job_title)
    when = f"<b>{format_date_time(params.scheduled_at)}</b> (còn {until})"

    if params.audience == "recruiter" and params.candidate_name:
        intro = (
            f"<p>Nhắc lịch: bạn có buổi phỏng vấn ứng viên <b>{escape_html(params.candidate_name)}"
            f"</b> cho vị trí <b>{title}</b> vào {when}.</p>"
        )
    else:
        intro = f"<p>Nhắc lịch: bạn có buổi phỏng vấn cho vị trí <b>{title}</b> vào {when}.</p>"

    lines = [intro]
    if params.meeting_link:
        link = escape_html(params.meeting_link)
        # Only a real web link becomes clickable; anything else (a typo, a
        # `javascript:` URL) is shown as inert text.
        lines.append(
            f'<p>Link tham gia phỏng vấn online: <a href="{link}">{link}</a></p>'
            if _HTTP_LINK.match(params.meeting_link)
            else f"<p>Link tham gia phỏng vấn online: {link}</p>"
        )
    if params.use_room:
        lines.append(_ROOM_LINE)
    if params.location:
        lines.append(f"<p>Địa điểm phỏng vấn trực tiếp: {escape_html(params.location)}</p>")
    if params.note:
        lines.append(f"<p>Ghi chú: {escape_html(params.note)}</p>")

    return InterviewEmail(
        subject=f'Nhắc lịch phỏng vấn cho vị trí "{params.job_title}"',
        html="".join(lines),
    )
