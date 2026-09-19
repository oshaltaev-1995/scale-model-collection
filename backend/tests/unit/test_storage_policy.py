"""Non-applied production S3 policy payloads must stay private and retention-safe."""

import json
from pathlib import Path
from typing import Any

from botocore.session import Session
from botocore.validate import validate_parameters

POLICIES = Path(__file__).resolve().parents[3] / "infra" / "s3"


def _policy(name: str) -> dict[str, Any]:
    return json.loads((POLICIES / name).read_text(encoding="utf-8"))


def test_production_cors_is_exact_origin_and_minimal_browser_methods() -> None:
    rules = _policy("production-cors.json")["CORSRules"]
    assert len(rules) == 1
    assert rules[0]["AllowedOrigins"] == ["https://omaverstas.com"]
    assert set(rules[0]["AllowedMethods"]) == {"POST", "GET", "HEAD"}
    assert rules[0]["AllowedHeaders"] == ["Content-Type"]
    assert rules[0]["ExposeHeaders"] == ["ETag"]


def test_production_lifecycle_never_expires_retained_originals_or_derivatives() -> None:
    rules = _policy("production-lifecycle.json")["Rules"]
    expirations = {
        rule["Filter"]["Prefix"]: rule["Expiration"]["Days"]
        for rule in rules
        if "Expiration" in rule
    }
    assert expirations == {
        "quarantine/": 2,
        "catalogue-media/quarantine/": 2,
        "imports/": 8,
        "exports/": 2,
    }
    assert all(rule["Status"] == "Enabled" for rule in rules)
    assert any(
        rule.get("AbortIncompleteMultipartUpload") == {"DaysAfterInitiation": 1} for rule in rules
    )


def test_production_policy_payloads_match_the_s3_api_shapes() -> None:
    s3 = Session().get_service_model("s3")
    for operation, parameter, document in (
        ("PutBucketCors", "CORSConfiguration", "production-cors.json"),
        ("PutBucketLifecycleConfiguration", "LifecycleConfiguration", "production-lifecycle.json"),
    ):
        shape = s3.operation_model(operation).input_shape
        validate_parameters(
            {"Bucket": "synthetic-test-bucket", parameter: _policy(document)}, shape
        )
