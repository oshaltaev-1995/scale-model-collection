"""Reviewed editorial fallback, not measured visitor popularity.

Actual public card identities reviewed 9–10 December. Preserve colour-specific cards; never substitute
the blue Saratov Niva or plain RAF for the requested yellow/Olympic executions.
"""

from uuid import UUID

DISCOVERY_MODEL_LIMIT = 22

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
        "2dd9e245-cdac-420d-b6db-0eda53389c2e",  # Black GAZ-14 Chaika
        "bf2aadde-3dc0-43de-85a2-aeaaf2bb0172",  # Off-white/red GAZ-21 Volga
        "8567cd68-604a-4f0e-8f15-e35e86fa0058",  # Grey/off-white GAZ-22G estate
        "94290d2f-32f8-4909-ac6f-b8fde1440b97",  # Green original GAZ-3102
        "e13281ab-d7a9-4f3f-ba6d-64e7b50fde58",  # Light-blue Moskvich-400
        "31c2db81-b778-562e-8c42-10ec33d631de",  # Grey/white Moskvich-407
        "48f43ed7-4b06-4011-be9f-71e705b08202",  # Orange Moskvich-2140
        "49e115bc-d7d0-40bb-a93a-f87d42317db3",  # Blue VAZ-2102 estate
        "8f600563-af03-5915-9f30-6c1df847a1bd",  # Blue VAZ-2103
        "9b31b4ce-e5fa-4d9a-a99a-358b1abb8d91",  # Dark-burgundy VAZ-2106
    )
)
