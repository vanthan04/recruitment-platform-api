from __future__ import annotations

from dataclasses import dataclass

from app.common.cqrs.bus import Command, ICommandHandler, command_handler
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider
from app.modules.user.domain.exceptions.user_exceptions import (
    InvalidAvatarUrlException,
    UserNotFoundException,
)
from app.modules.user.domain.repositories.user_repository import IUserRepository, ProfilePatch


@dataclass
class UpdateProfileResult:
    message: str


class UpdateProfileCommand(Command[UpdateProfileResult]):
    def __init__(self, user_id: str, input: ProfilePatch) -> None:
        self.user_id = user_id
        self.input = input


@command_handler(UpdateProfileCommand)
class UpdateProfileHandler(ICommandHandler[UpdateProfileCommand, UpdateProfileResult]):
    def __init__(
        self, user_repository: IUserRepository, file_storage: IFileStorageProvider
    ) -> None:
        self._users = user_repository
        self._file_storage = file_storage

    async def execute(self, command: UpdateProfileCommand) -> UpdateProfileResult:
        user = await self._users.find_by_id(command.user_id)
        if user is None:
            raise UserNotFoundException(command.user_id)

        avatar_url = command.input.avatar_url
        if avatar_url and not self._file_storage.is_owned_url(avatar_url):
            raise InvalidAvatarUrlException()

        await self._users.update_profile(command.user_id, command.input)
        return UpdateProfileResult(message="Profile updated successfully")
