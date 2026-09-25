"""Structured operational logging stays useful and secret-conscious."""

import json
import logging

from scale_model_collection.logging import JsonFormatter


def test_json_formatter_emits_allowlisted_context_and_escapes_newlines() -> None:
    record = logging.LogRecord(
        "scale_model_collection.worker",
        logging.WARNING,
        __file__,
        1,
        "safe message\nnot another record",
        (),
        None,
    )
    record.event = "job.retry_scheduled"
    record.job_id = "00000000-0000-4000-8000-000000000001"
    record.job_kind = "process_media"
    record.worker_id = "worker:1234567890abcdef"
    record.attempt = 2
    record.max_attempts = 6
    record.private_payload = "never-serialized"

    rendered = JsonFormatter().format(record)
    parsed = json.loads(rendered)

    assert rendered.count("\n") == 0
    assert parsed["component"] == "scale_model_collection.worker"
    assert parsed["event"] == "job.retry_scheduled"
    assert parsed["worker_id"] == "567890abcdef"
    assert parsed["attempt"] == 2
    assert "private_payload" not in parsed


def test_json_formatter_records_exception_type_without_exception_text() -> None:
    secret = "sentinel-provider-secret"
    try:
        raise RuntimeError(secret)
    except RuntimeError:
        record = logging.LogRecord(
            "scale_model_collection.storage",
            logging.ERROR,
            __file__,
            1,
            "storage operation failed",
            (),
            __import__("sys").exc_info(),
        )
    rendered = JsonFormatter().format(record)

    assert json.loads(rendered)["exception_type"] == "RuntimeError"
    assert secret not in rendered
