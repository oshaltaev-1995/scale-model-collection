"""Collection-domain helpers shared by onboarding and collection commands."""

from unicodedata import normalize
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import DispositionKind, LifecycleStatus

LIFECYCLE_FOR_DISPOSITION: dict[str, str] = {
    DispositionKind.SALE: LifecycleStatus.SOLD,
    DispositionKind.EXCHANGE: LifecycleStatus.EXCHANGED,
    DispositionKind.GIFT: LifecycleStatus.GIFTED,
    DispositionKind.LOST: LifecycleStatus.LOST,
    DispositionKind.DISPOSED: LifecycleStatus.DISPOSED,
    DispositionKind.OTHER: LifecycleStatus.DISPOSED,
}

COLLECTION_SLUG_MAX_LENGTH = 160
COLLECTION_SLUG_FALLBACK = "collection"


def collection_slug_base(name: str) -> str:
    """Return a deterministic, Unicode-preserving, case-normalized slug base."""

    normalized = normalize("NFKC", name).casefold()
    output: list[str] = []
    separator_pending = False
    for character in normalized:
        if character.isalnum():
            if separator_pending and output:
                output.append("-")
            output.append(character)
            separator_pending = False
        elif output:
            separator_pending = True
    value = "".join(output).rstrip("-") or COLLECTION_SLUG_FALLBACK
    return value[:COLLECTION_SLUG_MAX_LENGTH].rstrip("-") or COLLECTION_SLUG_FALLBACK


def collection_slug_candidate(base: str, ordinal: int) -> str:
    """Fit a stable collision suffix inside the persisted slug length."""

    suffix = "" if ordinal == 1 else f"-{ordinal}"
    prefix = base[: COLLECTION_SLUG_MAX_LENGTH - len(suffix)].rstrip("-")
    if not prefix:
        prefix = COLLECTION_SLUG_FALLBACK[: COLLECTION_SLUG_MAX_LENGTH - len(suffix)]
    return f"{prefix}{suffix}"


async def next_collection_slug(session: AsyncSession, owner_user_id: UUID, name: str) -> str:
    """Allocate an owner-scoped slug after the caller has serialized owner writes."""

    # Import locally to keep the model module independent of this helper.
    from scale_model_collection.models import Collection

    existing = set(
        (
            await session.execute(
                select(Collection.slug).where(Collection.owner_user_id == owner_user_id)
            )
        ).scalars()
    )
    base = collection_slug_base(name)
    ordinal = 1
    while (candidate := collection_slug_candidate(base, ordinal)) in existing:
        ordinal += 1
    return candidate
