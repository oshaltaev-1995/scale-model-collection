"""Typed collector proposals and reviewed Catalogue mutation workflow."""

from datetime import date
from typing import Annotated, Literal, cast
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.activities import record_catalogue_contribution_publication
from scale_model_collection.catalogue_domain import (
    CatalogueMutationService,
    normalize_catalogue_name,
)
from scale_model_collection.catalogue_provenance import record_contribution_assertions
from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueBrand,
    CatalogueContribution,
    CatalogueContributionStatus,
    CatalogueContributionType,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
)
from scale_model_collection.security import utcnow


class ContributionDomainError(RuntimeError):
    """Stable contribution workflow conflict."""


class StrictContributionModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _clean_required(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("must not be blank")
    return cleaned


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class ContributionEvidence(StrictContributionModel):
    explanation: str = Field(min_length=1, max_length=10_000)
    evidence_url: AnyHttpUrl | None = Field(default=None, max_length=2048)
    evidence_reference: str | None = Field(default=None, max_length=10_000)

    _explanation = field_validator("explanation")(_clean_required)
    _reference = field_validator("evidence_reference")(_clean_optional)


class MissingItemProposal(StrictContributionModel):
    manufacturer_name: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=240)
    brand_name: str | None = Field(default=None, max_length=160)
    series_name: str | None = Field(default=None, max_length=200)
    scale_denominator: int | None = Field(default=None, ge=1, le=100_000)
    article_number: str | None = Field(default=None, max_length=100)
    issue_number: str | None = Field(default=None, max_length=64)
    prototype_model: str | None = Field(default=None, max_length=200)
    colour_name: str | None = Field(default=None, max_length=100)
    release_date: date | None = None
    alias: str | None = Field(default=None, max_length=240)
    variant_description: str | None = Field(default=None, max_length=500)

    _manufacturer = field_validator("manufacturer_name")(_clean_required)
    _name = field_validator("name")(_clean_required)
    _optional = field_validator(
        "brand_name",
        "series_name",
        "article_number",
        "issue_number",
        "prototype_model",
        "colour_name",
        "alias",
        "variant_description",
    )(_clean_optional)


class MissingSeriesProposal(StrictContributionModel):
    manufacturer_name: str = Field(min_length=1, max_length=200)
    series_name: str = Field(min_length=1, max_length=200)

    _manufacturer = field_validator("manufacturer_name")(_clean_required)
    _series = field_validator("series_name")(_clean_required)


class CorrectionProposal(StrictContributionModel):
    manufacturer_name: str | None = Field(default=None, max_length=200)
    name: str | None = Field(default=None, max_length=240)
    brand_name: str | None = Field(default=None, max_length=160)
    series_name: str | None = Field(default=None, max_length=200)
    scale_denominator: int | None = Field(default=None, ge=1, le=100_000)
    article_number: str | None = Field(default=None, max_length=100)
    issue_number: str | None = Field(default=None, max_length=64)
    prototype_model: str | None = Field(default=None, max_length=200)
    colour_name: str | None = Field(default=None, max_length=100)
    release_date: date | None = None
    alias: str | None = Field(default=None, max_length=240)

    @field_validator(
        "manufacturer_name",
        "name",
        "brand_name",
        "series_name",
        "article_number",
        "issue_number",
        "prototype_model",
        "colour_name",
        "alias",
    )
    @classmethod
    def clean_present_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required(value)

    @model_validator(mode="after")
    def require_change(self) -> CorrectionProposal:
        if not self.model_fields_set:
            raise ValueError("at least one proposed field is required")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("correction fields cannot be cleared in this workflow")
        return self


class MissingContributionCreate(ContributionEvidence):
    contribution_type: Literal["missing_item"]
    proposed: MissingItemProposal


class MissingSeriesContributionCreate(ContributionEvidence):
    contribution_type: Literal["missing_series"]
    proposed: MissingSeriesProposal


class CorrectionContributionCreate(ContributionEvidence):
    contribution_type: Literal["correction"]
    target_catalogue_item_id: UUID
    proposed: CorrectionProposal


ContributionCreate = Annotated[
    MissingContributionCreate | MissingSeriesContributionCreate | CorrectionContributionCreate,
    Field(discriminator="contribution_type"),
]


def _json_payload(model: BaseModel, *, exclude_unset: bool = False) -> dict[str, object]:
    return model.model_dump(mode="json", exclude_unset=exclude_unset)


async def _catalogue_context(
    session: AsyncSession,
    item_id: UUID,
    *,
    lock: bool = False,
) -> (
    tuple[
        CatalogueItem,
        CatalogueManufacturer,
        CatalogueBrand | None,
        CatalogueSeries | None,
        CatalogueScale | None,
    ]
    | None
):
    brand = aliased(CatalogueBrand)
    series = aliased(CatalogueSeries)
    scale = aliased(CatalogueScale)
    statement = (
        select(CatalogueItem, CatalogueManufacturer, brand, series, scale)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .outerjoin(brand, brand.id == CatalogueItem.brand_id)
        .outerjoin(series, series.id == CatalogueItem.series_id)
        .outerjoin(scale, scale.id == CatalogueItem.scale_id)
        .where(CatalogueItem.id == item_id)
    )
    if lock:
        statement = statement.with_for_update(of=CatalogueItem)
    return cast(
        tuple[
            CatalogueItem,
            CatalogueManufacturer,
            CatalogueBrand | None,
            CatalogueSeries | None,
            CatalogueScale | None,
        ]
        | None,
        (await session.execute(statement)).one_or_none(),
    )


def _context_values(
    context: tuple[
        CatalogueItem,
        CatalogueManufacturer,
        CatalogueBrand | None,
        CatalogueSeries | None,
        CatalogueScale | None,
    ],
) -> dict[str, object]:
    item, manufacturer, brand, series, scale = context
    return {
        "manufacturer_name": manufacturer.name,
        "name": item.name,
        "brand_name": brand.name if brand else None,
        "series_name": series.name if series else None,
        "scale_denominator": scale.denominator if scale else None,
        "article_number": item.article_number,
        "issue_number": item.issue_number,
        "prototype_model": item.prototype_model,
        "colour_name": item.colour_name,
        "release_date": item.release_date.isoformat() if item.release_date else None,
    }


async def _snapshot_for_patch(
    session: AsyncSession,
    context: tuple[
        CatalogueItem,
        CatalogueManufacturer,
        CatalogueBrand | None,
        CatalogueSeries | None,
        CatalogueScale | None,
    ],
    patch: dict[str, object],
) -> dict[str, object]:
    item = context[0]
    values = _context_values(context)
    snapshot = {field: values[field] for field in patch if field != "alias"}
    if "alias" in patch:
        aliases = list(
            await session.scalars(
                select(CatalogueAlias.value)
                .where(CatalogueAlias.catalogue_item_id == item.id)
                .order_by(CatalogueAlias.normalized_value, CatalogueAlias.id)
            )
        )
        snapshot["alias"] = aliases
    return snapshot


async def create_contribution(
    session: AsyncSession,
    *,
    contributor_user_id: UUID,
    payload: MissingContributionCreate
    | MissingSeriesContributionCreate
    | CorrectionContributionCreate,
) -> CatalogueContribution:
    evidence_url = str(payload.evidence_url) if payload.evidence_url else None
    if payload.contribution_type == "missing_item":
        contribution = CatalogueContribution(
            contributor_user_id=contributor_user_id,
            contribution_type=CatalogueContributionType.MISSING_ITEM,
            proposed_payload_json=_json_payload(payload.proposed),
            explanation=payload.explanation,
            evidence_url=evidence_url,
            evidence_reference=payload.evidence_reference,
            status=CatalogueContributionStatus.PENDING,
        )
    elif payload.contribution_type == "missing_series":
        contribution = CatalogueContribution(
            contributor_user_id=contributor_user_id,
            contribution_type=CatalogueContributionType.MISSING_SERIES,
            proposed_payload_json=_json_payload(payload.proposed),
            explanation=payload.explanation,
            evidence_url=evidence_url,
            evidence_reference=payload.evidence_reference,
            status=CatalogueContributionStatus.PENDING,
        )
    else:
        context = await _catalogue_context(session, payload.target_catalogue_item_id, lock=True)
        if context is None:
            raise ContributionDomainError("CATALOGUE_ITEM_NOT_FOUND")
        if context[0].merged_into_id is not None:
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_TARGET_MERGED")
        proposed = _json_payload(payload.proposed, exclude_unset=True)
        if (
            "manufacturer_name" in proposed
            and context[3] is not None
            and "series_name" not in proposed
        ):
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_SERIES_REQUIRED")
        contribution = CatalogueContribution(
            contributor_user_id=contributor_user_id,
            contribution_type=CatalogueContributionType.CORRECTION,
            target_catalogue_item_id=payload.target_catalogue_item_id,
            proposed_payload_json=proposed,
            target_snapshot_json=await _snapshot_for_patch(session, context, proposed),
            explanation=payload.explanation,
            evidence_url=evidence_url,
            evidence_reference=payload.evidence_reference,
            status=CatalogueContributionStatus.PENDING,
        )
    session.add(contribution)
    await session.flush()
    return contribution


async def likely_catalogue_matches(
    session: AsyncSession,
    proposed_payload: dict[str, object],
    *,
    limit: int = 5,
) -> list[tuple[CatalogueItem, CatalogueManufacturer, CatalogueScale | None]]:
    name = proposed_payload.get("name")
    if not isinstance(name, str):
        return []
    _, normalized_name = normalize_catalogue_name(name)
    scale = aliased(CatalogueScale)
    identity_predicates = [CatalogueItem.normalized_name == normalized_name]
    series_name = proposed_payload.get("series_name")
    issue_number = proposed_payload.get("issue_number")
    if isinstance(series_name, str) and isinstance(issue_number, str):
        _, normalized_series = normalize_catalogue_name(series_name, maximum_length=200)
        identity_predicates.append(
            CatalogueItem.id.in_(
                select(CatalogueItem.id)
                .join(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
                .where(
                    CatalogueSeries.normalized_name == normalized_series,
                    CatalogueItem.issue_number == issue_number,
                )
            )
        )
    statement = (
        select(CatalogueItem, CatalogueManufacturer, scale)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .outerjoin(scale, scale.id == CatalogueItem.scale_id)
        .where(
            CatalogueItem.merged_into_id.is_(None),
            or_(*identity_predicates),
        )
        .order_by(CatalogueItem.normalized_name, CatalogueItem.id)
        .limit(limit)
    )
    return cast(
        list[tuple[CatalogueItem, CatalogueManufacturer, CatalogueScale | None]],
        list((await session.execute(statement)).all()),
    )


async def _resolve_missing_dependencies(
    service: CatalogueMutationService,
    proposal: MissingItemProposal,
) -> tuple[UUID, UUID | None, UUID | None, UUID | None]:
    manufacturer = await service.resolve_or_create_manufacturer(proposal.manufacturer_name)
    brand = (
        await service.resolve_or_create_brand(proposal.brand_name) if proposal.brand_name else None
    )
    series = (
        await service.resolve_or_create_series(manufacturer.id, proposal.series_name)
        if proposal.series_name
        else None
    )
    scale = (
        await service.resolve_or_create_scale(proposal.scale_denominator)
        if proposal.scale_denominator
        else None
    )
    return (
        manufacturer.id,
        brand.id if brand else None,
        series.id if series else None,
        scale.id if scale else None,
    )


async def _exact_duplicate(
    session: AsyncSession,
    *,
    proposal: MissingItemProposal,
    manufacturer_id: UUID,
    brand_id: UUID | None,
    series_id: UUID | None,
    scale_id: UUID | None,
) -> CatalogueItem | None:
    _, normalized_name = normalize_catalogue_name(proposal.name)
    return cast(
        CatalogueItem | None,
        await session.scalar(
            select(CatalogueItem).where(
                CatalogueItem.manufacturer_id == manufacturer_id,
                CatalogueItem.merged_into_id.is_(None),
                CatalogueItem.normalized_name == normalized_name,
                CatalogueItem.brand_id.is_not_distinct_from(brand_id),
                CatalogueItem.series_id.is_not_distinct_from(series_id),
                CatalogueItem.scale_id.is_not_distinct_from(scale_id),
                CatalogueItem.article_number.is_not_distinct_from(proposal.article_number),
                CatalogueItem.issue_number.is_not_distinct_from(proposal.issue_number),
                CatalogueItem.prototype_model.is_not_distinct_from(proposal.prototype_model),
                CatalogueItem.colour_name.is_not_distinct_from(proposal.colour_name),
                CatalogueItem.release_date.is_not_distinct_from(proposal.release_date),
            )
        ),
    )


async def approve_contribution(
    session: AsyncSession,
    *,
    contribution_id: UUID,
    reviewer_user_id: UUID,
    review_note: str | None,
) -> CatalogueContribution:
    contribution = await session.scalar(
        select(CatalogueContribution)
        .where(CatalogueContribution.id == contribution_id)
        .with_for_update()
    )
    if contribution is None:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_NOT_FOUND")
    if contribution.contributor_user_id == reviewer_user_id:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_SELF_REVIEW")
    if contribution.status == CatalogueContributionStatus.APPROVED:
        return contribution
    if contribution.status != CatalogueContributionStatus.PENDING:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_NOT_PENDING")

    service = CatalogueMutationService(session)
    item: CatalogueItem | None = None
    created_series: CatalogueSeries | None = None
    if contribution.contribution_type == CatalogueContributionType.MISSING_ITEM:
        missing_proposal = MissingItemProposal.model_validate(contribution.proposed_payload_json)
        manufacturer_id, brand_id, series_id, scale_id = await _resolve_missing_dependencies(
            service, missing_proposal
        )
        if await _exact_duplicate(
            session,
            proposal=missing_proposal,
            manufacturer_id=manufacturer_id,
            brand_id=brand_id,
            series_id=series_id,
            scale_id=scale_id,
        ):
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_DUPLICATE")
        item = await service.create_item(
            manufacturer_id=manufacturer_id,
            brand_id=brand_id,
            series_id=series_id,
            scale_id=scale_id,
            name=missing_proposal.name,
            article_number=missing_proposal.article_number,
            issue_number=missing_proposal.issue_number,
            prototype_model=missing_proposal.prototype_model,
            colour_name=missing_proposal.colour_name,
            release_date=missing_proposal.release_date,
        )
        if missing_proposal.alias:
            await service.resolve_or_create_alias(item.id, missing_proposal.alias)
    elif contribution.contribution_type == CatalogueContributionType.MISSING_SERIES:
        proposal = MissingSeriesProposal.model_validate(contribution.proposed_payload_json)
        manufacturer = await service.resolve_or_create_manufacturer(proposal.manufacturer_name)
        _, normalized_series_name = normalize_catalogue_name(
            proposal.series_name, maximum_length=200
        )
        existing = await session.scalar(
            select(CatalogueSeries).where(
                CatalogueSeries.manufacturer_id == manufacturer.id,
                CatalogueSeries.normalized_name == normalized_series_name,
            )
        )
        if existing is not None:
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_DUPLICATE")
        created_series = await service.resolve_or_create_series(
            manufacturer.id, proposal.series_name
        )
    else:
        if contribution.target_catalogue_item_id is None:
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_TARGET_UNAVAILABLE")
        context = await _catalogue_context(
            session, contribution.target_catalogue_item_id, lock=True
        )
        if context is None:
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_TARGET_UNAVAILABLE")
        if context[0].merged_into_id is not None:
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_TARGET_MERGED")
        correction_proposal = CorrectionProposal.model_validate(contribution.proposed_payload_json)
        patch = _json_payload(correction_proposal, exclude_unset=True)
        current_snapshot = await _snapshot_for_patch(session, context, patch)
        if current_snapshot != contribution.target_snapshot_json:
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_STALE")
        item, manufacturer, _brand, series, _scale = context
        changes: dict[str, object] = {}
        effective_manufacturer_id = manufacturer.id
        if proposed_manufacturer := patch.get("manufacturer_name"):
            resolved = await service.resolve_or_create_manufacturer(str(proposed_manufacturer))
            effective_manufacturer_id = resolved.id
            changes["manufacturer_id"] = resolved.id
        if proposed_brand := patch.get("brand_name"):
            changes["brand_id"] = (await service.resolve_or_create_brand(str(proposed_brand))).id
        if proposed_series := patch.get("series_name"):
            changes["series_id"] = (
                await service.resolve_or_create_series(
                    effective_manufacturer_id, str(proposed_series)
                )
            ).id
        elif "manufacturer_name" in patch and series is not None:
            raise ContributionDomainError("CATALOGUE_CONTRIBUTION_SERIES_REQUIRED")
        if proposed_scale := patch.get("scale_denominator"):
            changes["scale_id"] = (
                await service.resolve_or_create_scale(int(str(proposed_scale)))
            ).id
        for field in (
            "name",
            "article_number",
            "issue_number",
            "prototype_model",
            "colour_name",
        ):
            if field in patch:
                changes[field] = patch[field]
        if "release_date" in patch:
            changes["release_date"] = date.fromisoformat(str(patch["release_date"]))
        if changes:
            await service.update_item_allowlisted(item, changes)
        if alias := patch.get("alias"):
            await service.resolve_or_create_alias(item.id, str(alias))

    contribution.status = CatalogueContributionStatus.APPROVED
    contribution.reviewer_user_id = reviewer_user_id
    contribution.reviewed_at = utcnow()
    contribution.review_note = _clean_optional(review_note)
    contribution.resulting_catalogue_item_id = item.id if item is not None else None
    contribution.resulting_catalogue_series_id = (
        created_series.id if created_series is not None else None
    )
    await session.flush()
    if item is not None:
        await record_contribution_assertions(
            session,
            contribution=contribution,
            catalogue_item=item,
            original_catalogue_item_id=item.id,
        )
        await record_catalogue_contribution_publication(
            session,
            contribution=contribution,
            catalogue_item=item,
        )
    return contribution


async def reject_contribution(
    session: AsyncSession,
    *,
    contribution_id: UUID,
    reviewer_user_id: UUID,
    review_note: str,
) -> CatalogueContribution:
    contribution = await session.scalar(
        select(CatalogueContribution)
        .where(CatalogueContribution.id == contribution_id)
        .with_for_update()
    )
    if contribution is None:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_NOT_FOUND")
    if contribution.contributor_user_id == reviewer_user_id:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_SELF_REVIEW")
    if contribution.status != CatalogueContributionStatus.PENDING:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_NOT_PENDING")
    contribution.status = CatalogueContributionStatus.REJECTED
    contribution.reviewer_user_id = reviewer_user_id
    contribution.reviewed_at = utcnow()
    contribution.review_note = _clean_required(review_note)
    await session.flush()
    return contribution


async def withdraw_contribution(
    session: AsyncSession,
    *,
    contribution_id: UUID,
    contributor_user_id: UUID,
) -> CatalogueContribution:
    contribution = await session.scalar(
        select(CatalogueContribution)
        .where(
            CatalogueContribution.id == contribution_id,
            CatalogueContribution.contributor_user_id == contributor_user_id,
        )
        .with_for_update()
    )
    if contribution is None:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_NOT_FOUND")
    if contribution.status != CatalogueContributionStatus.PENDING:
        raise ContributionDomainError("CATALOGUE_CONTRIBUTION_NOT_PENDING")
    contribution.status = CatalogueContributionStatus.WITHDRAWN
    await session.flush()
    return contribution
