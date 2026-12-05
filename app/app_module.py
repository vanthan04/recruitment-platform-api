"""The API's module list: the counterpart of ``AppModule.imports``.

Add a module here once it is ported. The detection module is deliberately
not listed: it runs in its own process (``app/main_detection.py``).
"""

from __future__ import annotations

from app.app_controller import app_module as root_module
from app.common.module import Module
from app.modules.ai.ai_module import ai_module
from app.modules.application.application_module import application_module
from app.modules.auth.auth_module import auth_module
from app.modules.bookmark.bookmark_module import bookmark_module
from app.modules.category.category_module import category_module
from app.modules.chat.chat_module import chat_module
from app.modules.company.company_module import company_module
from app.modules.cv.cv_module import cv_module
from app.modules.file_upload.file_upload_module import file_upload_module
from app.modules.interview.interview_module import interview_module
from app.modules.job.job_module import job_module
from app.modules.job_alert.job_alert_module import job_alert_module
from app.modules.mail.mail_module import mail_module
from app.modules.notification.notification_module import notification_module
from app.modules.permission.permission_module import permission_module
from app.modules.skill.skill_module import skill_module
from app.modules.user.user_module import user_module

API_MODULES: list[Module] = [
    root_module,
    permission_module,
    mail_module,
    file_upload_module,
    user_module,
    auth_module,
    company_module,
    category_module,
    skill_module,
    job_module,
    cv_module,
    application_module,
    bookmark_module,
    notification_module,
    job_alert_module,
    chat_module,
    interview_module,
    ai_module,
]
