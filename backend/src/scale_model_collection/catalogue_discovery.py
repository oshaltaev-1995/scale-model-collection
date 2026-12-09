"""Reviewed editorial fallback, not measured visitor popularity.

Actual 9 December public card identities. Preserve colour-specific cards; never substitute
the blue Saratov Niva or plain RAF for the requested yellow/Olympic executions.
"""

from uuid import UUID

CURATED_MODEL_IDS: tuple[UUID, ...] = tuple(
    UUID(value)
    for value in (
        "c645c092-e88c-4b85-b02b-2e1f4a5238a2",  # Yellow DeAgostini Niva
        "8bda3b30-b1ad-44dd-8489-fb0968468ffa",  # Orange/white Saratov RAF
        "aaedbab6-7533-4d26-827d-7312c9e98d43",  # VAZ-2101
        "e0043d18-c72a-4bcb-a22f-f926ba51afbd",  # Saratov Volga
        "b5cab3c2-412e-460e-accf-e8378aa629f2",  # Red Moskvich-408
        "3a09931a-9b95-44d8-8494-bedf32a4c0e4",  # Chaika
        "e231f01b-7312-4ccd-b19f-1d64d4ba7dcd",  # Russo-Balt
        "af8059dd-09e5-4e61-aef5-2faccf8fb832",  # Red/white Ikarus
        "87cea6c6-9eeb-46b1-bd4f-2905dd95555e",  # Ochre/white PAZ
        "cef586aa-4564-41b8-8b01-53b0b5be0c35",  # UAZ-469
        "d5544ac2-1961-4a01-8d63-915c6985122a",  # Early ZIL-130
        "53010bc0-d792-4509-9cb5-cfb573c6225a",  # Grey GAZ-AA
    )
)
