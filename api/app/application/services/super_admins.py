# api/app/application/services/super_admins.py

"""The deployment's active super admins, who live in the system organization."""

from typing import List

from app.domain.billing.models import SYSTEM_ORG_SLUG
from app.domain.organization.models import Role, User
from app.domain.organization.repository import OrganizationRepository, UserRepository

MAX_SUPER_ADMINS = 50


async def active_super_admins(organizations: OrganizationRepository, users: UserRepository) -> List[User]:
    system = await organizations.get_by_slug(SYSTEM_ORG_SLUG)
    if system is None:
        return []
    members = await users.find_active_users_in_organization(organization_id=system.id, skip=0, limit=MAX_SUPER_ADMINS)
    return [u for u in members if u.role is Role.SUPER_ADMIN]
