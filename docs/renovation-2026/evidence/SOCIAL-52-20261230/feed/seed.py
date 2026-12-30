"""Loopback-only additive OMA VERSTAS community fixture for QA. Does not send requests."""

import argparse
import asyncio
import json
import re
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid5

from config import HERE, LIVE, config
from scale_model_collection.api.community_posts import PostCreate
from scale_model_collection.collection_domain import collection_slug_base
from scale_model_collection.community_interests import rebuild_post_interests
from scale_model_collection.community_links import (
    RequestedLink,
    community_link_resolvers,
    linked_object_row,
)
from scale_model_collection.community_media import post_media_keys
from scale_model_collection.community_trust import (
    CommunityContentKind,
    CommunityModerationDecision,
    assess_community_submission,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import (
    PRIVACY_POLICY_VERSION,
    PUBLIC_PROFILE_CONSENT_VERSION,
    TERMS_VERSION,
    public_profile_fields,
)
from scale_model_collection.media_processing import process_image
from scale_model_collection.models import (
    Collection,
    LegalAcceptance,
    MediaStatus,
    Post,
    PostInterestTerm,
    PostLinkedObject,
    PostMedia,
    PostMediaDerivative,
    PublicProfile,
    PublicProfilePublicationConsent,
    User,
    UserStatus,
)
from scale_model_collection.security import hash_password
from sqlalchemy import func, select, text

NAMESPACE = UUID("3b1b410a-6c8c-42d2-8b5e-99792e1aef70")


def ident(kind, label):
    return uuid5(NAMESPACE, kind + "/" + label)


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


async def author(session, a, at, settings):
    handle = a["handle"]
    uid = ident("author", handle)
    email = f"oma-demo-{handle}@example.com"
    pid = ident("profile", handle)
    existing = await session.get(User, uid)
    if existing is not None:
        p = await session.get(PublicProfile, pid)
        check(
            existing.email == email
            and p
            and p.owner_user_id == uid
            and p.handle == handle,
            "Existing profile differs, refusing to modify it",
        )
        return False
    cid = ident("collection", handle)
    stamp = {"created_at": at, "updated_at": at}
    # No credentials are shared, saved or reused. This fixture has no external mailbox.
    session.add(
        User(
            id=uid,
            default_collection_id=cid,
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(34), settings),
            preferred_locale="ru",
            status=UserStatus.ACTIVE,
            email_verified_at=at,
            closed_alpha_participant=True,
            **stamp,
        )
    )
    await session.flush()
    session.add(
        Collection(
            id=cid,
            owner_user_id=uid,
            name="Моя коллекция",
            slug=collection_slug_base("Моя коллекция"),
            is_default=True,
            **stamp,
        )
    )
    for kind, version in [
        ("terms", TERMS_VERSION),
        ("privacy_notice", PRIVACY_POLICY_VERSION),
    ]:
        session.add(
            LegalAcceptance(
                user_id=uid,
                document_type=kind,
                document_version=version,
                accepted_at=at,
            )
        )
    session.add(
        PublicProfile(
            id=pid,
            owner_user_id=uid,
            handle=handle,
            normalized_handle=handle,
            display_name=a["name"],
            bio=a["bio"],
            interests_json=a["interests"],
            directory_discoverable=True,
            **stamp,
        )
    )
    fields = public_profile_fields(
        bio=a["bio"], location=None, interests=a["interests"], links=[]
    )
    session.add(
        PublicProfilePublicationConsent(
            user_id=uid,
            document_version=PUBLIC_PROFILE_CONSENT_VERSION,
            fields_json=sorted(fields),
            action="grant",
            created_at=at,
        )
    )
    await session.flush()
    return True


async def picture(session, row, name, blobs, settings):
    # Only ordinary display renditions, no master or zoom files.
    check(re.fullmatch("[a-f0-9]{64}\\.webp", name), "Invalid image name")
    src = LIVE / "renditions" / name
    data = src.read_bytes()
    check(name == sha256(data).hexdigest() + ".webp", "Unexpected art content")
    processed = process_image(data, "image/webp", settings)
    check(
        (processed.width, processed.height) == (900, 600),
        "Only 900x600 catalogue preview accepted",
    )
    mid = ident("media", str(row.id))
    quarantine, original, derivatives = post_media_keys(
        post_id=row.id, media_id=mid, owner_user_id=row.author_user_id
    )
    stamp = {"created_at": row.created_at, "updated_at": row.updated_at}
    session.add(
        PostMedia(
            id=mid,
            post_id=row.id,
            owner_user_id=row.author_user_id,
            quarantine_storage_key=quarantine,
            original_storage_key=original,
            original_filename="catalogue-preview.webp",
            declared_media_type="image/webp",
            detected_media_type=processed.detected_media_type,
            byte_size=processed.byte_size,
            width=processed.width,
            height=processed.height,
            processing_status=MediaStatus.READY,
            sort_order=0,
            upload_expires_at=row.created_at + timedelta(minutes=30),
            **stamp,
        )
    )
    await session.flush()
    blobs[original] = data
    for derivative in processed.derivatives:
        key = derivatives[derivative.kind]
        blobs[key] = derivative.body
        session.add(
            PostMediaDerivative(
                post_media_id=mid,
                kind=derivative.kind,
                storage_key=key,
                media_type=derivative.media_type,
                byte_size=len(derivative.body),
                width=derivative.width,
                height=derivative.height,
                **stamp,
            )
        )


async def post(session, p, now, blobs, settings):
    pid = ident("post", p["card"])
    uid = ident("author", p["handle"])
    existing = await session.get(Post, pid)
    if existing is not None:
        check(
            existing.author_user_id == uid,
            "Existing post owned by a different user, cannot continue",
        )
        return False
    link = RequestedLink(
        kind="catalogue_item", target_id=UUID(p["card"]), role="subject"
    )
    parsed = PostCreate(body=p["body"])
    assessment = await assess_community_submission(
        session,
        user_id=uid,
        content_kind=CommunityContentKind.POST,
        body=parsed.body,
        linked_object_count=1,
    )
    check(
        assessment.decision == CommunityModerationDecision.ALLOW,
        f"Review needed for {p['title']}",
    )
    validated = await community_link_resolvers.validate_links(
        session, author_user_id=uid, requested=[link]
    )
    when = now - timedelta(minutes=p["minutes_ago"])
    row = Post(
        id=pid,
        author_user_id=uid,
        author_public_profile_id=ident("profile", p["handle"]),
        body=parsed.body,
        audience="public",
        created_at=when,
        updated_at=when,
    )
    session.add(row)
    await session.flush()
    session.add(linked_object_row(post_id=pid, position=0, link=validated[0]))
    if p["picture"]:
        await picture(session, row, p["picture"], blobs, settings)
    await session.flush()
    return True


def put_assets(path, blobs):
    store = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=12)
    try:
        with store:
            for k, raw in blobs.items():
                current = store.execute(
                    "SELECT content FROM files WHERE key=?", (k,)
                ).fetchone()
                if current is None:
                    store.execute(
                        "INSERT INTO files(key,content) VALUES (?,?)", (k, raw)
                    )
                else:
                    check(current[0] == raw, "Existing fixture asset differs")
    finally:
        store.close()


async def execute(which, write):
    root, dsn, db_name = config(which)
    url = dsn.replace("postgresql:", "postgresql+psycopg:")
    settings = Settings(
        database_url=url,
        environment="test",
        closed_alpha_enforced=True,
        community_network_enabled=True,
        argon2_memory_kib=19456,
        argon2_time_cost=2,
        argon2_parallelism=1,
    )
    pack = json.loads((HERE / "stories.json").read_text())
    authors = pack["authors"]
    posts = pack["posts"]
    check(
        len(authors) == 12 and len(posts) == len({i["card"] for i in posts}) == 72,
        "Fixture count",
    )
    pairs = json.loads((LIVE / "renditions/map.json").read_text())
    public = {p["url"] for p in pairs.values()}
    check(
        all(not p["picture"] or p["picture"] in public for p in posts),
        "Use display renditions only",
    )
    db = Database(url)
    blobs = {}
    new = []
    added = 0
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        async with db.sessions() as session:
            async with session.begin():
                check(
                    await session.scalar(text("SELECT current_database()")) == db_name,
                    "Wrong database",
                )
                await session.execute(text("SET LOCAL lock_timeout='3s'"))
                await session.execute(text("SELECT pg_advisory_xact_lock(52697823)"))
                for n, a in enumerate(authors):
                    added += await author(
                        session, a, now - timedelta(days=40 + n), settings
                    )
                for p in reversed(posts):
                    if await post(session, p, now, blobs, settings):
                        new.append(ident("post", p["card"]))
                if new:
                    await rebuild_post_interests(session, new)
                await session.flush()
                ids = [ident("post", p["card"]) for p in posts]
                users = [ident("author", a["handle"]) for a in authors]
                counts = {
                    "database": db_name,
                    "mode": "write" if write else "dry-run",
                    "created_posts": len(new),
                    "created_authors": added,
                    "authors": await session.scalar(
                        select(func.count(User.id)).where(
                            User.id.in_(users), User.closed_alpha_participant.is_(True)
                        )
                    ),
                    "acceptances": await session.scalar(
                        select(func.count(LegalAcceptance.id)).where(
                            LegalAcceptance.user_id.in_(users)
                        )
                    ),
                    "consents": await session.scalar(
                        select(func.count(PublicProfilePublicationConsent.id)).where(
                            PublicProfilePublicationConsent.user_id.in_(users)
                        )
                    ),
                    "active_posts": await session.scalar(
                        select(func.count(Post.id)).where(
                            Post.id.in_(ids), Post.deleted_at.is_(None)
                        )
                    ),
                    "linked": await session.scalar(
                        select(func.count(PostLinkedObject.id)).where(
                            PostLinkedObject.post_id.in_(ids)
                        )
                    ),
                    "tagged": await session.scalar(
                        select(
                            func.count(func.distinct(PostInterestTerm.post_id))
                        ).where(PostInterestTerm.post_id.in_(ids))
                    ),
                    "photos": await session.scalar(
                        select(func.count(PostMedia.id)).where(
                            PostMedia.post_id.in_(ids),
                            PostMedia.processing_status == MediaStatus.READY,
                        )
                    ),
                    "render_bytes": sum(map(len, blobs.values())),
                    "makers": len({p["maker"] for p in posts}),
                }
                if len(new) == 72:
                    for k, n in [
                        ("authors", 12),
                        ("acceptances", 24),
                        ("consents", 12),
                        ("active_posts", 72),
                        ("linked", 72),
                        ("tagged", 72),
                        ("photos", 54),
                    ]:
                        check(counts[k] == n, f"Expected {n} for {k}, got {counts[k]}")
                if write:
                    if blobs:
                        put_assets(root / "fixture.sqlite", blobs)
                else:
                    await session.rollback()
            print(json.dumps(counts, ensure_ascii=False, indent=2))
    finally:
        await db.dispose()


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("which", choices=["copy", "local"])
    args.add_argument("--write", action="store_true")
    ns = args.parse_args()
    asyncio.run(execute(ns.which, ns.write))
