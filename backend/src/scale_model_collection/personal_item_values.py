"""Validation and readable labels shared by personal forms and table transfers."""

import re
from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

DatePrecisionValue = Literal["exact_day", "month", "year", "range", "approximate", "unknown"]
MoneyAmount = Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=4)]
MONEY_AMOUNT = TypeAdapter(MoneyAmount)
_CURRENCY = re.compile(r"[A-Z]{3}")


def normalize_currency(value: str) -> str:
    code = value.strip().upper()
    if not _CURRENCY.fullmatch(code) or not value.isascii():
        raise ValueError("currency must contain exactly three ASCII letters")
    return code


def validate_amount_currency(amount: Decimal | None, currency: str | None) -> str | None:
    if (amount is None) != (currency is None):
        raise ValueError("price and currency must be supplied together")
    return normalize_currency(currency) if currency is not None else None


def validate_packaging_details(presence: str, kind: str, condition: str) -> None:
    if presence != "present" and (kind != "unknown" or condition != "unknown"):
        raise ValueError("kind and condition must be unknown unless packaging is present")


class HistoricalDate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: date | None = None
    end: date | None = None
    precision: DatePrecisionValue
    display_text: str | None = Field(default=None, max_length=160)

    @field_validator("display_text")
    @classmethod
    def clean_display(cls, value: str | None) -> str | None:
        return (value.strip() or None) if value else None

    @model_validator(mode="after")
    def validate_boundaries(self) -> HistoricalDate:
        if self.end is not None and self.start is None:
            raise ValueError("end requires start")
        if self.start is not None and self.end is not None and self.end < self.start:
            raise ValueError("end must not precede start")
        if self.precision == "unknown":
            if self.start is not None or self.end is not None:
                raise ValueError("unknown dates cannot have boundaries")
            return self
        if self.start is None:
            raise ValueError("known dates require a start boundary")
        if self.precision == "exact_day" and self.end not in {None, self.start}:
            raise ValueError("exact dates have one day")
        if self.precision == "month":
            if (
                self.start.day != 1
                or self.end is None
                or (self.start.year, self.start.month) != (self.end.year, self.end.month)
            ):
                raise ValueError("month requires first and last day boundaries")
            if self.end.day != monthrange(self.end.year, self.end.month)[1]:
                raise ValueError("month end is not canonical")
        if self.precision == "year":
            if self.end is None or self.start != date(self.start.year, 1, 1):
                raise ValueError("year requires January 1 and December 31 boundaries")
            if self.end != date(self.start.year, 12, 31):
                raise ValueError("year boundaries must be in one calendar year")
        if self.precision == "range" and self.end is None:
            raise ValueError("range requires both boundaries")
        if self.precision == "approximate" and not self.display_text:
            raise ValueError("approximate dates require display text")
        return self


def validated_characteristic_value(
    value_type: str, raw: object, options: list[str] | None = None
) -> object:
    if value_type == "text":
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 50_000:
            raise ValueError
        return raw.strip()
    if value_type == "number":
        if isinstance(raw, bool) or not isinstance(raw, (str, int)):
            raise ValueError
        try:
            value = Decimal(str(raw))
        except InvalidOperation as exc:
            raise ValueError from exc
        digits = value.as_tuple()
        if (
            not isinstance(digits.exponent, int)
            or value.copy_abs().adjusted() >= 30
            or not -30 <= digits.exponent <= 30
            or len(digits.digits) > 30
        ):
            raise ValueError
        return format(value, "f")
    if value_type == "boolean":
        if not isinstance(raw, bool):
            raise ValueError
        return raw
    if value_type == "date":
        return HistoricalDate.model_validate(raw).model_dump(mode="json")
    options = options or []
    if value_type == "select":
        if not isinstance(raw, str) or raw not in options:
            raise ValueError
        return raw
    if (
        not isinstance(raw, list)
        or any(not isinstance(value, str) or value not in options for value in raw)
        or len(set(raw)) != len(raw)
    ):
        raise ValueError
    return raw


_HUMAN_CODES = {
    "condition": {
        "mint": ("Mint", "Идеальное"),
        "excellent": ("Excellent", "Отличное"),
        "good": ("Good", "Хорошее"),
        "fair": ("Fair", "Удовлетворительное"),
        "poor": ("Poor", "Плохое"),
        "damaged": ("Damaged", "Повреждённое"),
        "unknown": ("Unknown", "Неизвестно"),
        "other": ("Other", "Другое"),
    },
    "packaging": {
        "present": ("Present", "Есть"),
        "none": ("None", "Нет"),
        "unknown": ("Unknown", "Неизвестно"),
    },
    "packaging_kind": {
        "original": ("Original", "Оригинальная"),
        "replacement": ("Replacement", "Заменяющая"),
        "unknown": ("Unknown", "Неизвестно"),
    },
    "packaging_condition": {
        "normal": ("Normal", "Обычное"),
        "damaged": ("Damaged", "Повреждённое"),
        "unknown": ("Unknown", "Неизвестно"),
    },
    "lifecycle": {
        "owned": ("Owned", "В собственности"),
        "sold": ("Sold", "Продано"),
        "exchanged": ("Exchanged", "Обменяно"),
        "gifted": ("Gifted", "Подарено"),
        "lost": ("Lost", "Утеряно"),
        "disposed": ("Disposed", "Выбыло"),
    },
    "holding": {
        "collection": ("Collection", "Коллекция"),
        "duplicate": ("Duplicate", "Дубликат"),
    },
    "acquisition": {
        "purchase": ("Purchase", "Покупка"),
        "gift": ("Gift", "Подарок"),
        "exchange": ("Exchange", "Обмен"),
        "inheritance": ("Inheritance", "Наследство"),
        "other": ("Other", "Другое"),
    },
    "disposition": {
        "sale": ("Sale", "Продажа"),
        "exchange": ("Exchange", "Обмен"),
        "gift": ("Gift", "Дарение"),
        "lost": ("Lost", "Утеря"),
        "disposed": ("Disposed", "Утилизация"),
        "other": ("Other disposition", "Другое выбытие"),
    },
    "wishlist": {
        "active": ("Active", "Активно"),
        "fulfilled": ("Fulfilled", "Исполнено"),
        "dismissed": ("Dismissed", "Отклонено"),
    },
}


def _normalized_label(value: str) -> str:
    return " ".join(value.casefold().replace("ё", "е").split())


def readable_code(group: str, label: str) -> str | None:
    normalized = _normalized_label(label)
    return next(
        (
            code
            for code, labels in _HUMAN_CODES[group].items()
            if any(normalized == _normalized_label(value) for value in (code, *labels))
        ),
        None,
    )


def readable_label(locale: str, group: str, value: object) -> str:
    raw = str(value or "")
    pair = _HUMAN_CODES[group].get(raw)
    return (pair[1] if locale == "ru" else pair[0]) if pair else raw
