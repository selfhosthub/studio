# api/app/infrastructure/repositories/org_file_repository.py

"""SQLAlchemy implementation of OrgFileRepository."""

import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import String, and_, case, cast, func, not_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import ColumnElement

from app.domain.org_file.models import (
    OrgFile,
    ResourceSource,
    ResourceStatus,
)
from app.domain.org_file.repository import (
    OrgFileKind,
    OrgFileQuery,
    OrgFileRepository,
    OrgFileSort,
)
from app.infrastructure.persistence.models import (
    OrgFileModel,
    StepExecutionModel,
)

_KIND_EXTENSIONS = {
    OrgFileKind.VIDEO: ("mp4", "webm", "mov", "avi", "mkv", "flv", "wmv"),
    OrgFileKind.AUDIO: ("mp3", "wav", "ogg", "flac", "m4a", "aac", "wma"),
    OrgFileKind.IMAGE: ("jpg", "jpeg", "png", "gif", "webp", "bmp", "svg"),
}


def _is_media(kind: OrgFileKind) -> ColumnElement[bool]:
    """Mime family match, or extension match for octet-stream."""
    extension = func.lower(func.ltrim(OrgFileModel.file_extension, "."))
    return or_(
        OrgFileModel.mime_type.like(f"{kind.value}/%"),
        and_(
            OrgFileModel.mime_type == "application/octet-stream",
            extension.in_(_KIND_EXTENSIONS[kind]),
        ),
    )


def _is_kind(kind: OrgFileKind) -> ColumnElement[bool]:
    """Condition for one file type family."""
    if kind in _KIND_EXTENSIONS:
        return _is_media(kind)
    not_media = not_(or_(*(_is_media(k) for k in _KIND_EXTENSIONS)))
    is_document = or_(
        OrgFileModel.mime_type.like("text/%"),
        OrgFileModel.mime_type.like("application/%"),
    )
    if kind == OrgFileKind.DOCUMENT:
        return and_(not_media, is_document)
    return and_(not_media, not_(is_document))


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _is_live() -> ColumnElement[bool]:
    """Condition for a file the library still shows."""
    return OrgFileModel.status != ResourceStatus.DELETED


def _organization_conditions(
    organization_id: uuid.UUID, query: OrgFileQuery
) -> List[ColumnElement[bool]]:
    """WHERE clauses shared by the organization list and its count."""
    conditions: List[ColumnElement[bool]] = [
        OrgFileModel.organization_id == organization_id,
        _is_live(),
    ]
    if query.search:
        pattern = f"%{_escape_like(query.search)}%"
        conditions.append(
            or_(
                OrgFileModel.display_name.ilike(pattern, escape="\\"),
                OrgFileModel.virtual_path.ilike(pattern, escape="\\"),
            )
        )
    if query.kind:
        conditions.append(_is_kind(query.kind))
    if query.source:
        conditions.append(OrgFileModel.source == query.source)
    if query.is_public is not None:
        conditions.append(OrgFileModel.is_public == query.is_public)
    return conditions


def _sort_column(sort: OrgFileSort) -> ColumnElement[Any] | InstrumentedAttribute[Any]:
    """Column the organization list orders by."""
    match sort:
        case OrgFileSort.NAME:
            return func.lower(OrgFileModel.display_name)
        case OrgFileSort.SIZE:
            return OrgFileModel.file_size
        case OrgFileSort.TYPE:
            return OrgFileModel.mime_type
        case OrgFileSort.SOURCE:
            return cast(OrgFileModel.source, String)
        case OrgFileSort.STATUS:
            return cast(OrgFileModel.status, String)
        case OrgFileSort.THUMB:
            image = _is_media(OrgFileKind.IMAGE)
            return case(
                (and_(image, OrgFileModel.has_thumbnail), 0), (image, 1), else_=2
            )
        case _:
            return OrgFileModel.created_at


class SQLAlchemyOrgFileRepository(OrgFileRepository):
    """SQLAlchemy implementation of job output resource repository."""

    def __init__(self, session: AsyncSession):
        self.session = session

    def _to_domain(self, model: OrgFileModel) -> OrgFile:
        return OrgFile(
            id=model.id,
            job_execution_id=model.job_execution_id,
            instance_id=model.instance_id,
            instance_step_id=model.instance_step_id,
            organization_id=model.organization_id,
            file_extension=model.file_extension,
            file_size=model.file_size,
            mime_type=model.mime_type,
            checksum=model.checksum,
            virtual_path=model.virtual_path,
            display_name=model.display_name,
            source=model.source,
            provider_id=model.provider_id,
            provider_resource_id=model.provider_resource_id,
            provider_url=model.provider_url,
            download_timestamp=model.download_timestamp,
            status=model.status,
            metadata=model.resource_metadata,
            has_thumbnail=model.has_thumbnail,
            display_order=model.display_order,
            is_selected=model.is_selected,
            is_public=model.is_public,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _to_model(self, entity: OrgFile) -> OrgFileModel:
        return OrgFileModel(
            id=entity.id,
            job_execution_id=entity.job_execution_id,
            instance_id=entity.instance_id,
            instance_step_id=entity.instance_step_id,
            organization_id=entity.organization_id,
            file_extension=entity.file_extension,
            file_size=entity.file_size,
            mime_type=entity.mime_type,
            checksum=entity.checksum,
            virtual_path=entity.virtual_path,
            display_name=entity.display_name,
            source=entity.source,
            provider_id=entity.provider_id,
            provider_resource_id=entity.provider_resource_id,
            provider_url=entity.provider_url,
            download_timestamp=entity.download_timestamp,
            status=entity.status,
            resource_metadata=entity.metadata,
            has_thumbnail=entity.has_thumbnail,
            display_order=entity.display_order,
            is_selected=entity.is_selected,
            is_public=entity.is_public,
        )

    async def create(self, resource: OrgFile) -> OrgFile:
        model = self._to_model(resource)
        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)
        await self.session.commit()
        return self._to_domain(model)

    async def get_by_id(self, resource_id: uuid.UUID) -> Optional[OrgFile]:
        stmt = select(OrgFileModel).where(
            OrgFileModel.id == resource_id
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def list_by_job(self, job_execution_id: uuid.UUID) -> List[OrgFile]:
        # job_execution_id is the step execution row ID - lookup is effectively
        # identity, but also picks up user uploads linked by instance_step_id.
        job_stmt = select(StepExecutionModel.id).where(
            StepExecutionModel.id == job_execution_id
        )
        job_result = await self.session.execute(job_stmt)
        instance_step_id = job_result.scalar_one_or_none()

        # Build query: match by job_execution_id OR by instance_step_id (if job has one)
        if instance_step_id:
            stmt = (
                select(OrgFileModel)
                .where(
                    or_(
                        OrgFileModel.job_execution_id == job_execution_id,
                        OrgFileModel.instance_step_id == instance_step_id,
                    )
                )
                .where(OrgFileModel.status != ResourceStatus.DELETED)
                .order_by(
                    OrgFileModel.display_order.asc(),
                    OrgFileModel.created_at.asc(),
                )
            )
        else:
            # Fallback: only match by job_execution_id
            stmt = (
                select(OrgFileModel)
                .where(OrgFileModel.job_execution_id == job_execution_id)
                .where(OrgFileModel.status != ResourceStatus.DELETED)
                .order_by(
                    OrgFileModel.display_order.asc(),
                    OrgFileModel.created_at.asc(),
                )
            )

        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def list_by_instance(
        self,
        instance_id: uuid.UUID,
        status: Optional[ResourceStatus] = None,
        source: Optional[ResourceSource] = None,
    ) -> List[OrgFile]:
        stmt = (
            select(OrgFileModel)
            .where(OrgFileModel.instance_id == instance_id)
            .where(OrgFileModel.status != ResourceStatus.DELETED)
        )

        if status:
            stmt = stmt.where(OrgFileModel.status == status)

        if source:
            stmt = stmt.where(OrgFileModel.source == source)

        stmt = stmt.order_by(OrgFileModel.created_at.asc())

        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def list_by_organization(
        self,
        organization_id: uuid.UUID,
        skip: int = 0,
        limit: int = 100,
        query: Optional[OrgFileQuery] = None,
    ) -> List[OrgFile]:
        query = query or OrgFileQuery()
        column = _sort_column(query.sort)
        order = column.desc() if query.descending else column.asc()
        stmt = (
            select(OrgFileModel)
            .where(*_organization_conditions(organization_id, query))
            .order_by(order, OrgFileModel.created_at.desc(), OrgFileModel.id)
            .offset(skip)
            .limit(limit)
        )

        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def count_by_organization(
        self, organization_id: uuid.UUID, query: Optional[OrgFileQuery] = None
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(OrgFileModel)
            .where(*_organization_conditions(organization_id, query or OrgFileQuery()))
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def count_live_by_organization(self) -> Dict[uuid.UUID, int]:
        stmt = (
            select(OrgFileModel.organization_id, func.count())
            .where(_is_live())
            .group_by(OrgFileModel.organization_id)
        )
        result = await self.session.execute(stmt)
        return {org_id: int(count) for org_id, count in result.all()}

    async def update(self, resource: OrgFile) -> OrgFile:
        stmt = select(OrgFileModel).where(
            OrgFileModel.id == resource.id
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one()

        # Update fields
        model.status = resource.status
        model.virtual_path = resource.virtual_path
        model.file_size = resource.file_size
        model.mime_type = resource.mime_type
        model.file_extension = resource.file_extension
        model.display_name = resource.display_name
        model.source = resource.source
        model.resource_metadata = resource.metadata
        model.has_thumbnail = resource.has_thumbnail
        model.checksum = resource.checksum
        model.is_selected = resource.is_selected
        model.is_public = resource.is_public

        await self.session.flush()
        await self.session.refresh(model)
        await self.session.commit()
        return self._to_domain(model)

    async def delete(self, resource_id: uuid.UUID) -> None:
        stmt = select(OrgFileModel).where(
            OrgFileModel.id == resource_id
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if model:
            await self.session.delete(model)
            await self.session.flush()
            await self.session.commit()

    async def count_referencing_path(self, path: str) -> int:
        stmt = select(func.count()).where(
            or_(
                OrgFileModel.virtual_path == path,
                OrgFileModel.resource_metadata["thumbnail_path"].as_string() == path,
            )
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def list_by_instance_step(
        self,
        instance_step_id: uuid.UUID,
    ) -> List[OrgFile]:
        stmt = (
            select(OrgFileModel)
            .where(OrgFileModel.instance_step_id == instance_step_id)
            .where(OrgFileModel.status != ResourceStatus.DELETED)
            .order_by(OrgFileModel.created_at.desc())
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def batch_update_order(
        self,
        order_updates: List[Tuple[uuid.UUID, int]],
    ) -> List[OrgFile]:
        for resource_id, new_order in order_updates:
            stmt = (
                update(OrgFileModel)
                .where(OrgFileModel.id == resource_id)
                .values(display_order=new_order)
            )
            await self.session.execute(stmt)

        await self.session.commit()

        # Fetch and return updated resources in order
        resource_ids = [rid for rid, _ in order_updates]
        stmt = (
            select(OrgFileModel)
            .where(OrgFileModel.id.in_(resource_ids))
            .order_by(OrgFileModel.display_order.asc())
        )
        result = await self.session.execute(stmt)
        return [self._to_domain(model) for model in result.scalars().all()]
