"""Utilities for normalizing contact data and generating common email permutations."""

from __future__ import annotations

import re
from collections.abc import Sequence
from urllib.parse import urlparse

import pandas as pd


CORE_PATTERNS: tuple[str, ...] = (
    "{first}{last}",
    "{first}",
    "{first}.{last}",
    "{first}_{last}",
    "{first}-{last}",
    "{f}{last}",
    "{f}.{last}",
    "{f}_{last}",
    "{f}-{last}",
    "{first}{l}",
    "{first}.{l}",
    "{first}_{l}",
    "{first}-{l}",
)

REVERSE_PATTERNS: tuple[str, ...] = (
    "{last}.{first}",
    "{last}{first}",
    "{last}_{first}",
    "{last}-{first}",
    "{last}.{f}",
    "{last}{f}",
    "{last}_{f}",
    "{last}-{f}",
    "{l}.{first}",
    "{l}{first}",
    "{l}_{first}",
    "{l}-{first}",
    "{last}",
)

INITIALS_PATTERNS: tuple[str, ...] = (
    "{f}{l}",
    "{f}.{l}",
    "{f}_{l}",
    "{f}-{l}",
)

EMAIL_PATTERNS: tuple[str, ...] = (
    CORE_PATTERNS + REVERSE_PATTERNS + INITIALS_PATTERNS
)


def clean_name_part(value: object) -> str:
    """Normalize a first or last name into alphanumeric characters only."""
    if value is None or pd.isna(value):
        return ""
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return ""
    return re.sub(r"[^A-Za-z0-9]", "", text)


def extract_domain(website: object, company: object = None) -> str:
    """Extract a bare domain from a website URL, falling back to company name."""
    if website is not None and not pd.isna(website):
        raw = str(website).strip()
        if raw and raw.lower() != "nan":
            candidate = raw if "://" in raw else f"https://{raw}"
            parsed = urlparse(candidate)
            host = (parsed.netloc or parsed.path).split("/")[0].split(":")[0].lower()
            if host.startswith("www."):
                host = host[4:]
            if host:
                return host

    if company is not None and not pd.isna(company):
        comp_slug = re.sub(r"[^a-z0-9]", "", str(company).strip().lower())
        if comp_slug:
            return f"{comp_slug}.com"

    return ""


def generate_emails(
    first_name: object,
    last_name: object,
    domain: str,
    lowercase: bool = True,
    patterns: Sequence[str] | None = None,
) -> list[str]:
    """Generate deduplicated email permutations for a person and domain."""
    clean_domain = domain.strip().lower()
    if not clean_domain:
        return []

    first = clean_name_part(first_name)
    last = clean_name_part(last_name)
    if not first and not last:
        return []

    if lowercase:
        first = first.lower()
        last = last.lower()

    active_patterns = EMAIL_PATTERNS if patterns is None else patterns
    results: list[str] = []
    seen: set[str] = set()

    if first and last:
        tokens = {
            "first": first,
            "last": last,
            "f": first[0],
            "l": last[0],
        }
        for pattern in active_patterns:
            local = pattern.format(**tokens)
            email = f"{local}@{clean_domain}"
            if email not in seen:
                seen.add(email)
                results.append(email)
    elif first:
        email = f"{first}@{clean_domain}"
        results.append(email)
    else:
        email = f"{last}@{clean_domain}"
        results.append(email)

    return results


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the DataFrame with stripped column names."""
    cleaned = df.copy()
    cleaned.columns = [str(col).strip() for col in cleaned.columns]
    return cleaned


def find_matching_column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    """Find the first column matching any candidate name (case-insensitive)."""
    lower_map = {col.strip().lower(): col for col in columns}
    for candidate in candidates:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None


def build_output_dataframe(
    df: pd.DataFrame,
    first_col: str,
    last_col: str,
    company_col: str | None = None,
    website_col: str | None = None,
    lowercase: bool = True,
    explode_rows: bool = False,
    separator: str = ", ",
    include_company_and_domain: bool = False,
    patterns: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Generate the output DataFrame with First Name, Last Name, and possible_mail."""
    rows: list[dict[str, object]] = []

    for _, record in df.iterrows():
        first_raw = "" if pd.isna(record[first_col]) else str(record[first_col]).strip()
        last_raw = "" if pd.isna(record[last_col]) else str(record[last_col]).strip()
        company_raw = (
            ""
            if not company_col or pd.isna(record[company_col])
            else str(record[company_col]).strip()
        )
        website_raw = (
            None if not website_col else record[website_col]
        )

        domain = extract_domain(website_raw, company_raw)
        emails = generate_emails(
            first_raw,
            last_raw,
            domain,
            lowercase=lowercase,
            patterns=patterns,
        )

        if explode_rows:
            for email in emails:
                row: dict[str, object] = {
                    "First Name": first_raw,
                    "Last Name": last_raw,
                    "possible_mail": email,
                }
                if include_company_and_domain:
                    row["Company Name"] = company_raw
                    row["Domain"] = domain
                rows.append(row)
        else:
            row = {
                "First Name": first_raw,
                "Last Name": last_raw,
                "possible_mail": separator.join(emails),
            }
            if include_company_and_domain:
                row["Company Name"] = company_raw
                row["Domain"] = domain
            rows.append(row)

    return pd.DataFrame(rows)
