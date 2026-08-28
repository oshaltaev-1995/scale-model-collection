"""Focused P2.1 slug normalization and migration-allocation tests."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from scale_model_collection.collection_domain import (
    COLLECTION_SLUG_MAX_LENGTH,
    collection_slug_base,
    collection_slug_candidate,
)


def test_unicode_slug_normalization_punctuation_fallback_and_length() -> None:
    assert collection_slug_base("  Моя КОЛЛЕКЦИЯ!!!  ") == "моя-коллекция"
    assert collection_slug_base("Straße / 1:43") == "strasse-1-43"
    assert collection_slug_base("---🚗---") == "collection"
    assert len(collection_slug_base("А" * 200)) == COLLECTION_SLUG_MAX_LENGTH


def test_collision_suffix_stays_inside_maximum_length() -> None:
    base = collection_slug_base("A" * 200)
    candidate = collection_slug_candidate(base, 123)
    assert candidate.endswith("-123")
    assert len(candidate) == COLLECTION_SLUG_MAX_LENGTH


def test_migration_backfill_resolves_owner_scoped_collisions_deterministically() -> None:
    migration_path = (
        Path(__file__).parents[2]
        / "alembic"
        / "versions"
        / "20260828_0009_p2_1_collection_domain.py"
    )
    spec = spec_from_file_location("p2_1_collection_migration", migration_path)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    rows = [
        ("a", "owner-1", "Модели СССР"),
        ("b", "owner-1", "Модели---СССР!!!"),
        ("c", "owner-2", "Модели СССР"),
        ("d", "owner-1", "🚗"),
        ("e", "owner-1", "---"),
    ]
    assert migration._allocated_slugs(rows) == [
        ("a", "модели-ссср"),
        ("b", "модели-ссср-2"),
        ("c", "модели-ссср"),
        ("d", "collection"),
        ("e", "collection-2"),
    ]
