from __future__ import annotations

from app.common.config.settings import Settings
from app.common.di.container import Container
from app.common.module import Module
from app.modules.file_upload.domain.providers.file_storage_provider import IFileStorageProvider
from app.modules.file_upload.infrastructure.storage.s3_storage_provider import S3StorageProvider
from app.modules.file_upload.infrastructure.storage.supabase_storage_provider import (
    SupabaseStorageProvider,
)


def _providers(container: Container) -> None:
    def storage_factory(c: Container) -> IFileStorageProvider:
        settings = c.resolve(Settings)
        if settings.storage_provider == "supabase":
            return SupabaseStorageProvider(settings)
        return S3StorageProvider(settings)

    container.bind_factory(IFileStorageProvider, storage_factory)


# Controllers (POST /files/upload) move over in a later step.
file_upload_module = Module(name="file-upload", providers=_providers)
