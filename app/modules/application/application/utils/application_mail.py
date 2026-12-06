"""Confirmation email sent to the candidate once an application is stored."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ApplicationEmail:
    subject: str
    html: str
    text: str


def escape_html(value: str) -> str:
    # The job title is typed by the recruiter and the name by the candidate:
    # neither may put markup into the mail.
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def build_application_submitted_email(
    *, candidate_name: str, job_title: str, applications_url: str
) -> ApplicationEmail:
    name = escape_html(candidate_name)
    title = escape_html(job_title)
    url = escape_html(applications_url)
    return ApplicationEmail(
        subject=f'Ứng tuyển thành công vị trí "{job_title}"',
        html=(
            f"<p>Chào {name},</p>"
            f"<p>Bạn đã ứng tuyển thành công vị trí <b>{title}</b>. "
            "Nhà tuyển dụng sẽ xem hồ sơ của bạn và liên hệ nếu phù hợp.</p>"
            f'<p>Theo dõi trạng thái đơn ứng tuyển tại <a href="{url}">{url}</a>.</p>'
        ),
        text=(
            f"Chào {candidate_name},\n\n"
            f'Bạn đã ứng tuyển thành công vị trí "{job_title}". '
            "Nhà tuyển dụng sẽ xem hồ sơ của bạn và liên hệ nếu phù hợp.\n\n"
            f"Theo dõi trạng thái đơn ứng tuyển tại {applications_url}"
        ),
    )
