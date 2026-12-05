"""ORM mapping of the existing schema — the counterpart of ``prisma/schema.prisma``.

One shared set of models, used by each module's ``infrastructure`` layer the
same way every module used the single generated Prisma client. Domain and
application layers never import these.

Tables and columns keep Prisma's names (camelCase columns, quoted); Python
attributes are snake_case. Only tables of the modules ported so far are
mapped; the rest are added as their modules move over.
"""

from app.common.database.models.application import (
    ApplicationNoteModel,
    ApplicationStatusHistoryModel,
    JobApplicationModel,
)
from app.common.database.models.auth_tokens import (
    OauthLoginCodeModel,
    RefreshTokenModel,
    VerificationTokenModel,
)
from app.common.database.models.bookmark import BookmarkModel
from app.common.database.models.catalog import CategoryModel, CompanyModel, SkillModel
from app.common.database.models.chat import (
    ConversationMemberModel,
    ConversationModel,
    MessageAttachmentModel,
    MessageModel,
)
from app.common.database.models.cv import CvAnalysisModel, CvModel
from app.common.database.models.interview import InterviewScheduleModel, InterviewSessionModel
from app.common.database.models.job import JobModel, JobSkillModel
from app.common.database.models.notification import NotificationModel
from app.common.database.models.rbac import PermissionModel, RoleModel, RolePermissionModel
from app.common.database.models.saved_search import SavedSearchModel
from app.common.database.models.user import ProfileModel, UserModel

__all__ = [
    "ApplicationNoteModel",
    "ApplicationStatusHistoryModel",
    "BookmarkModel",
    "CategoryModel",
    "CompanyModel",
    "ConversationMemberModel",
    "ConversationModel",
    "CvAnalysisModel",
    "CvModel",
    "InterviewScheduleModel",
    "InterviewSessionModel",
    "JobApplicationModel",
    "JobModel",
    "JobSkillModel",
    "MessageAttachmentModel",
    "MessageModel",
    "NotificationModel",
    "OauthLoginCodeModel",
    "PermissionModel",
    "ProfileModel",
    "RefreshTokenModel",
    "RoleModel",
    "RolePermissionModel",
    "SavedSearchModel",
    "SkillModel",
    "UserModel",
    "VerificationTokenModel",
]
