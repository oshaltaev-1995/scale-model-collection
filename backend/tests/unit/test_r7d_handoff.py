"""R7D provider-neutral packet export, adapter, ingress, and status contract."""

from __future__ import annotations

import importlib
import json
import socket
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import ModuleType
from uuid import uuid4

import pytest
from PIL import Image


@pytest.fixture
def r7d_api() -> ModuleType:
    """Import at test time so the exact-base run records the missing R7D boundary."""

    try:
        return importlib.import_module("scale_model_collection.r7_handoff")
    except ModuleNotFoundError:
        pytest.fail("R7D bounded handoff and ingress service is missing on the accepted base")


def _input(api: ModuleType):  # type: ignore[no-untyped-def]
    return api.R7ProviderExportInput(
        handoff_id=uuid4(),
        attempt_id=uuid4(),
        request_idempotency_key=uuid4(),
        subject_facts={
            "canonical_name": "Synthetic model",
            "manufacturer": "OMA fixtures",
            "model_number": "A20",
            "scale": "1:43",
        },
        content_kind="prototype_illustration",
        prototype_granularity="exact_modification",
        rendering_instructions={
            "instruction": "Render a neutral three-quarter reference illustration.",
            "negative_constraints": ["no text", "no people"],
            "view": "front_three_quarter",
            "background": "transparent",
        },
        packet_checksum=b"p" * 32,
        reference_set_fingerprint=b"r" * 32,
        instruction_checksum=b"i" * 32,
        provider="interactive_file_v1",
        model="operator_selected",
        model_version="v1",
        output_constraints={
            "allowed_media_types": ["image/png", "image/jpeg", "image/webp"],
            "max_bytes": 20_000_000,
            "max_width": 8192,
            "max_height": 8192,
        },
        deadline_at=datetime.now(UTC) + timedelta(hours=1),
    )


def _png(*, colour: str = "#a65a44", width: int = 96, height: int = 64) -> bytes:
    image = Image.new("RGB", (width, height), colour)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_export_is_canonical_byte_identical_and_positive_allowlisted(r7d_api: ModuleType) -> None:
    value = _input(r7d_api)
    reordered = replace(
        value,
        subject_facts=dict(reversed(list(value.subject_facts.items()))),
        rendering_instructions=dict(reversed(list(value.rendering_instructions.items()))),
        output_constraints=dict(reversed(list(value.output_constraints.items()))),
    )

    first = r7d_api.build_provider_bundle(value)
    second = r7d_api.build_provider_bundle(reordered)

    assert first.body == second.body
    assert first.checksum == second.checksum
    document = json.loads(first.body)
    assert set(document) == {
        "attempt_id",
        "content_kind",
        "deadline",
        "handoff_id",
        "instruction_checksum",
        "model",
        "model_version",
        "output_constraints",
        "packet_checksum",
        "protocol_version",
        "prototype_granularity",
        "provider",
        "reference_set_fingerprint",
        "rendering_instructions",
        "request_idempotency_token",
        "subject_facts",
    }
    serialized = first.body.decode("utf-8")
    for forbidden in (
        "user_id",
        "collection_item_id",
        "authorization_reference",
        "storage_key",
        "receipt_token",
        "database_url",
        "bucket",
    ):
        assert forbidden not in serialized


@pytest.mark.parametrize(
    ("field", "payload"),
    [
        ("subject_facts", {"canonical_name": "x", "user_id": "private"}),
        ("subject_facts", {"canonical_name": "x", "nested": {"email": "x@test"}}),
        ("rendering_instructions", {"instruction": "x", "credential": "secret"}),
        (
            "rendering_instructions",
            {"instruction": "x", "negative_constraints": [{"session_token": "secret"}]},
        ),
        ("output_constraints", {"max_bytes": 1, "storage_key": "chosen/by/provider"}),
    ],
)
def test_recursive_unknown_private_or_credential_fields_are_rejected(
    r7d_api: ModuleType, field: str, payload: object
) -> None:
    value = replace(_input(r7d_api), **{field: payload})
    with pytest.raises(r7d_api.R7HandoffError, match="provider_bundle_schema_invalid"):
        r7d_api.build_provider_bundle(value)


def test_export_limits_are_bounded(r7d_api: ModuleType) -> None:
    value = replace(
        _input(r7d_api),
        rendering_instructions={"instruction": "x" * 20_001},
    )
    with pytest.raises(r7d_api.R7HandoffError, match="provider_bundle_limit_exceeded"):
        r7d_api.build_provider_bundle(value)


def test_interactive_and_stub_adapters_receive_only_bundle_bytes_without_network(
    r7d_api: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def reject_network(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("R7D adapters must not open network sockets")

    monkeypatch.setattr(socket, "socket", reject_network)
    bundle = r7d_api.build_provider_bundle(_input(r7d_api))
    interactive = r7d_api.InteractiveFileAdapter()
    stub = r7d_api.DeterministicStubAdapter()

    interactive_receipt = interactive.dispatch(bundle)
    stub_receipt = stub.dispatch(bundle)
    interactive_ack = interactive.acknowledge(bundle, interactive_receipt)
    parsed = interactive.parse_result(
        r7d_api.R7ProviderResultEnvelope(
            body=_png(),
            claimed_media_type="image/png",
            provider_result_reference="operator-file:synthetic.png",
        )
    )
    status = interactive.status(state="acknowledged", reason_code=None)
    first = stub.render(bundle)
    second = stub.render(bundle)

    assert interactive_receipt.code == "operator_export_ready"
    assert stub_receipt.code == "stub_dispatch_recorded"
    assert len(interactive_ack.fingerprint) == 32
    assert parsed.raster.media_type == "image/png"
    assert len(parsed.provider_reference_fingerprint) == 32
    assert status.state == "acknowledged" and status.reason_code is None
    assert first == second
    assert first.startswith(b"\x89PNG\r\n\x1a\n")
    assert not hasattr(interactive, "storage")
    assert not hasattr(interactive, "settings")
    assert not hasattr(stub, "storage")
    assert not hasattr(stub, "settings")


@pytest.mark.parametrize(
    ("body", "claimed_type", "code"),
    [
        (b"not-an-image", "image/png", "result_decode_invalid"),
        (_png(), "image/jpeg", "result_media_type_mismatch"),
        (_png(width=2, height=2), "image/png", "result_dimensions_invalid"),
    ],
)
def test_result_validation_distrusts_provider_claims(
    r7d_api: ModuleType, body: bytes, claimed_type: str, code: str
) -> None:
    with pytest.raises(r7d_api.R7HandoffError, match=code):
        r7d_api.validate_result_bytes(body, claimed_media_type=claimed_type)


def test_result_validation_computes_exact_server_facts(r7d_api: ModuleType) -> None:
    body = _png(width=120, height=80)
    result = r7d_api.validate_result_bytes(body, claimed_media_type="image/png")
    assert result.byte_size == len(body)
    assert result.media_type == "image/png"
    assert result.width == 120
    assert result.height == 80
    assert len(result.checksum) == 32


def test_provider_cannot_choose_result_or_storage_identity(r7d_api: ModuleType) -> None:
    handoff_id, request_id = uuid4(), uuid4()
    first = r7d_api.derive_ingress_identity(handoff_id, request_id)
    second = r7d_api.derive_ingress_identity(handoff_id, request_id)
    changed = r7d_api.derive_ingress_identity(handoff_id, uuid4())

    assert first == second
    assert first != changed
    assert f"/{first.external_result_id}/output" in first.storage_key
    assert "bucket" not in first.storage_key


def test_operator_status_is_strictly_sanitized(r7d_api: ModuleType) -> None:
    status = r7d_api.R7OperatorStatus(
        operation_id=uuid4(),
        handoff_id=uuid4(),
        state="acknowledged",
        reason_code=None,
        deadline_at=datetime.now(UTC) + timedelta(minutes=20),
        attempt_number=1,
        attempt_ceiling=3,
        packet_checksum=b"p" * 32,
        request_checksum=b"q" * 32,
        result_checksum=None,
        cleanup_required=False,
    )
    payload = r7d_api.operator_status_payload(status)
    encoded = json.dumps(payload, sort_keys=True)
    assert set(payload) == {
        "attempt_ceiling",
        "attempt_number",
        "cleanup_required",
        "deadline",
        "handoff_id",
        "operation_id",
        "packet_checksum",
        "reason_code",
        "request_checksum",
        "result_checksum",
        "state",
    }
    for forbidden in (
        "authorization_reference",
        "receipt_token",
        "storage_key",
        "bucket",
        "prompt",
        "evidence",
        "email",
    ):
        assert forbidden not in encoded
