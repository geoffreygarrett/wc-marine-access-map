from __future__ import annotations

import re

ACCESS_CLASSES = {
    "restricted_no_take",
    "controlled_permit_required",
    "seasonal_restriction",
    "unrestricted_or_outside_mpa",
    "unknown_verify",
}


def classify_access_class(text: str | None) -> tuple[str, str, str]:
    value = (text or "").lower()

    seasonal_pattern = r"seasonal|whale sanctuary|closed\s+from|open\s+from|\b\d{1,2}\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
    restricted_pattern = r"restricted|no[\s-]?take|sanctuary|closed|prohibited"
    controlled_pattern = r"controlled|permit|required|angling allowed|shore angling|linefish"
    outside_pattern = r"outside mpa|outside marine protected area|general use"

    if re.search(seasonal_pattern, value):
        return ("seasonal_restriction", "medium", "Detected seasonal/date-limited text.")
    if re.search(restricted_pattern, value) and "not restricted" not in value:
        return ("restricted_no_take", "high", "Detected restricted/no-take style text.")
    if re.search(controlled_pattern, value):
        return ("controlled_permit_required", "medium", "Detected controlled/permit style text.")
    if re.search(outside_pattern, value):
        return (
            "unrestricted_or_outside_mpa",
            "low",
            "Outside known MPA layer; still subject to national fisheries regulations.",
        )
    return ("unknown_verify", "low", "Insufficient rule match; manual verification required.")


def classify_access_point_type(text: str | None) -> str:
    value = (text or "").lower()
    if "fishing harbour" in value:
        return "fishing_harbour"
    if "harbour" in value or "port" in value:
        return "port"
    if "launch" in value:
        return "public_launch_site"
    if "slipway" in value:
        return "slipway"
    return "unknown"
