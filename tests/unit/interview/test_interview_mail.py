"""Port of interview-mail.util.spec.ts."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.modules.interview.application.utils.interview_mail import (
    InterviewMailParams,
    InterviewReminderParams,
    build_interview_email,
    build_interview_reminder_email,
    format_date_time,
    format_time_until,
)

# 07:00 UTC = 14:00 Asia/Ho_Chi_Minh (UTC+7) — the exact case a missing time zone
# silently gets wrong when the server runs in UTC.
SCHEDULED_AT = datetime(2026, 3, 10, 7, 0)
HOUR = timedelta(hours=1)


class TestBuildInterviewEmail:
    params = InterviewMailParams(job_title="Backend Engineer", scheduled_at=SCHEDULED_AT)

    def test_renders_the_time_in_vietnam_time_not_utc(self) -> None:
        html = build_interview_email("scheduled", self.params).html
        assert "14:00" in html
        assert "07:00" not in html

    def test_labels_the_time_zone_explicitly(self) -> None:
        assert "GMT+7" in build_interview_email("scheduled", self.params).html

    def test_applies_the_same_conversion_to_rescheduled_and_cancelled_notices(self) -> None:
        assert "14:00" in build_interview_email("rescheduled", self.params).html
        assert "14:00" in build_interview_email("cancelled", self.params).html

    def test_matches_nodes_vi_vn_full_date_format(self) -> None:
        # Tuesday 10 March 2026, 14:00 in Vietnam.
        assert format_date_time(SCHEDULED_AT) == (
            "lúc 14:00 Thứ Ba, 10 tháng 3, 2026 (giờ Việt Nam, GMT+7)"
        )

    def test_includes_the_optional_lines_it_is_given(self) -> None:
        html = build_interview_email(
            "scheduled",
            InterviewMailParams(
                job_title="Backend Engineer",
                scheduled_at=SCHEDULED_AT,
                location="Office",
                meeting_link="https://meet.google.com/abc-defg-hij",
                note="Bring CV",
            ),
        ).html
        assert 'href="https://meet.google.com/abc-defg-hij"' in html
        # No in-platform room any more: nothing points the candidate at one.
        assert "phòng video" not in html
        assert "Địa điểm phỏng vấn trực tiếp: Office" in html
        assert "Ghi chú: Bring CV" in html


class TestFormatTimeUntil:
    def test_says_under_an_hour(self) -> None:
        assert format_time_until(timedelta(0)) == "chưa đầy 1 giờ"
        assert format_time_until(timedelta(minutes=59)) == "chưa đầy 1 giờ"

    def test_rounds_to_the_nearest_whole_hour_from_one_hour_up(self) -> None:
        assert format_time_until(HOUR) == "khoảng 1 giờ"
        assert format_time_until(2 * HOUR - timedelta(minutes=5)) == "khoảng 2 giờ"
        assert format_time_until(24 * HOUR) == "khoảng 24 giờ"

    def test_rounds_halves_up_like_math_round(self) -> None:
        assert format_time_until(2.5 * HOUR) == "khoảng 3 giờ"


def reminder(**overrides: Any) -> Any:
    fields: dict[str, Any] = {
        "job_title": "Backend Engineer",
        "scheduled_at": SCHEDULED_AT,
        "now": SCHEDULED_AT - 24 * HOUR,
        "candidate_name": "Nguyễn Văn A",
        "audience": "candidate",
    }
    fields.update(overrides)
    return build_interview_reminder_email(InterviewReminderParams(**fields))


class TestBuildInterviewReminderEmail:
    def test_gives_the_candidate_a_reminder_about_the_job(self) -> None:
        email = reminder(meeting_link="https://meet.google.com/abc-defg-hij")

        assert email.subject == 'Nhắc lịch phỏng vấn cho vị trí "Backend Engineer"'
        for part in ("Nhắc lịch", "Backend Engineer", "14:00", "GMT+7", "còn khoảng 24 giờ"):
            assert part in email.html
        assert 'href="https://meet.google.com/abc-defg-hij"' in email.html
        # The candidate is not told their own name.
        assert "Nguyễn Văn A" not in email.html

    def test_names_the_candidate_in_the_recruiters_email(self) -> None:
        html = reminder(audience="recruiter", location="123 Nguyen Van Cu, Q5").html
        assert "ứng viên <b>Nguyễn Văn A</b>" in html
        assert "Địa điểm phỏng vấn trực tiếp: 123 Nguyen Van Cu, Q5" in html

    def test_falls_back_to_generic_wording_when_the_name_is_unknown(self) -> None:
        html = reminder(candidate_name=None, audience="recruiter").html
        assert "ứng viên" not in html
        assert "bạn có buổi phỏng vấn cho vị trí" in html

    def test_shows_the_actual_time_left(self) -> None:
        assert "còn khoảng 2 giờ" in reminder(now=SCHEDULED_AT - 2 * HOUR).html

    def test_omits_the_optional_lines_it_was_not_given(self) -> None:
        html = reminder().html
        assert "Link tham gia" not in html
        assert "Địa điểm" not in html
        assert "Ghi chú" not in html


class TestReminderEscaping:
    def test_cannot_inject_markup_through_the_candidates_name(self) -> None:
        html = reminder(candidate_name="<img src=x onerror=alert(1)>", audience="recruiter").html
        assert "<img" not in html
        assert "&lt;img src=x onerror=alert(1)&gt;" in html

    def test_escapes_the_job_title_location_and_note(self) -> None:
        html = reminder(
            job_title="Dev <b>&</b> Ops",
            location="<script>x</script>",
            note='a "quoted" note',
        ).html
        assert "Dev &lt;b&gt;&amp;&lt;/b&gt; Ops" in html
        assert "&lt;script&gt;x&lt;/script&gt;" in html
        assert "a &quot;quoted&quot; note" in html
        assert "<script>" not in html

    def test_only_makes_a_real_http_link_clickable(self) -> None:
        bad = reminder(meeting_link="javascript:alert(1)").html
        assert "<a " not in bad
        assert "javascript:alert(1)" in bad

        breakout = reminder(meeting_link='https://x.test/"onclick="alert(1)').html
        assert '"onclick=' not in breakout
