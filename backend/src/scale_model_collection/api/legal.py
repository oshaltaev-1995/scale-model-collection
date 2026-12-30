"""Public legal metadata and authenticated versioned acceptance evidence."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit
from scale_model_collection.legal import (
    PRIVACY_POLICY_VERSION,
    PUBLIC_PROFILE_CONSENT_VERSION,
    TERMS_VERSION,
    CurrentPrivacyPolicyVersion,
    CurrentTermsVersion,
)
from scale_model_collection.models import LegalAcceptance, User

router = APIRouter(prefix="/api/v1/legal", tags=["legal"])


class LegalConfigurationResponse(BaseModel):
    operator_name: str
    terms_version: str
    privacy_policy_version: str
    public_profile_consent_version: str
    privacy_contact_email: str | None
    rkn_notification_status: str
    registration_invite_only: bool
    closed_alpha_enforced: bool


class LegalAcceptanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    terms_version: CurrentTermsVersion
    accept_terms: Literal[True]
    privacy_policy_version: CurrentPrivacyPolicyVersion
    acknowledge_privacy_policy: Literal[True]


class LegalAcceptanceResponse(BaseModel):
    terms_version: str
    privacy_policy_version: str
    terms_accepted: bool
    privacy_policy_acknowledged: bool


async def _acceptance_response(session: DBSession, user_id: UUID) -> LegalAcceptanceResponse:
    rows = (
        await session.execute(
            select(LegalAcceptance.document_type, LegalAcceptance.document_version).where(
                LegalAcceptance.user_id == user_id
            )
        )
    ).all()
    accepted = set(rows)
    return LegalAcceptanceResponse(
        terms_version=TERMS_VERSION,
        privacy_policy_version=PRIVACY_POLICY_VERSION,
        terms_accepted=("terms", TERMS_VERSION) in accepted,
        privacy_policy_acknowledged=("privacy_notice", PRIVACY_POLICY_VERSION) in accepted,
    )


@router.get("/configuration", response_model=LegalConfigurationResponse)
async def legal_configuration(request: Request) -> LegalConfigurationResponse:
    return LegalConfigurationResponse(
        operator_name="Шалтаев Олег Алексеевич",
        terms_version=TERMS_VERSION,
        privacy_policy_version=PRIVACY_POLICY_VERSION,
        public_profile_consent_version=PUBLIC_PROFILE_CONSENT_VERSION,
        privacy_contact_email=request.app.state.settings.privacy_contact_email,
        rkn_notification_status="registry_included",
        registration_invite_only=request.app.state.settings.registration_invite_only,
        closed_alpha_enforced=request.app.state.settings.closed_alpha_enforced,
    )


@router.get("/acceptance", response_model=LegalAcceptanceResponse)
async def legal_acceptance_status(auth: CurrentAuth, session: DBSession) -> LegalAcceptanceResponse:
    return await _acceptance_response(session, auth.user.id)


@router.post("/acceptance", response_model=LegalAcceptanceResponse)
async def accept_current_legal_documents(
    payload: LegalAcceptanceRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> LegalAcceptanceResponse:
    async with session.begin():
        await session.execute(select(User.id).where(User.id == auth.user.id).with_for_update())
        current = await _acceptance_response(session, auth.user.id)
        additions: list[LegalAcceptance] = []
        if not current.terms_accepted:
            additions.append(
                LegalAcceptance(
                    user_id=auth.user.id,
                    document_type="terms",
                    document_version=payload.terms_version,
                )
            )
        if not current.privacy_policy_acknowledged:
            additions.append(
                LegalAcceptance(
                    user_id=auth.user.id,
                    document_type="privacy_notice",
                    document_version=payload.privacy_policy_version,
                )
            )
        if additions:
            session.add_all(additions)
            audit(
                session,
                action="legal.current_documents_accepted",
                target_user_id=auth.user.id,
                resource_type="user",
                resource_id=auth.user.id,
                request_id=getattr(request.state, "request_id", None),
                actor_user_id=auth.user.id,
            )
            await session.flush()
        return await _acceptance_response(session, auth.user.id)
