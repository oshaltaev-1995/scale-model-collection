"""One eligibility predicate per queue, shared by listing, evidence and decisions."""

from uuid import UUID

from sqlalchemy import and_, case, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.models import (
    CommunityContentReport,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DiscussionReport,
    PublicProfile,
    User,
)


async def protected_owner(session: AsyncSession, user_id: UUID | None) -> bool:
    if user_id is None:
        return False
    return bool(await session.scalar(select(User.is_owner_admin).where(User.id == user_id)))


def independent_report(
    report: type[CommunityContentReport] | type[DiscussionReport], moderator_user_id: UUID
) -> ColumnElement[bool]:
    # The reporter can be null for a system signal or after erasure.
    excluded = (
        select(PublicProfile.id)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            PublicProfile.id == report.reported_author_public_profile_id,
            or_(User.id == moderator_user_id, User.is_owner_admin.is_(True)),
        )
        .correlate(report)
        .exists()
    )
    return and_(report.reporter_user_id.is_distinct_from(moderator_user_id), ~excluded)


def independent_message(moderator_user_id: UUID) -> ColumnElement[bool]:
    # Only use the author of the reported message. Do not fetch any other messages.
    sender = case(
        (DirectMessageReport.sender_slot == 1, DirectConversation.participant_1_user_id),
        else_=DirectConversation.participant_2_user_id,
    )
    excluded = (
        select(DirectMessage.id)
        .join(DirectConversation, DirectConversation.id == DirectMessage.conversation_id)
        .join(User, User.id == sender)
        .where(
            DirectMessage.id == DirectMessageReport.direct_message_id,
            or_(User.id == moderator_user_id, User.is_owner_admin.is_(True)),
        )
        .correlate(DirectMessageReport)
        .exists()
    )
    return and_(DirectMessageReport.reporter_user_id.is_distinct_from(moderator_user_id), ~excluded)
