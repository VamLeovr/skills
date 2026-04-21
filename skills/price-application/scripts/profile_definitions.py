#!/usr/bin/env python3

from __future__ import annotations

from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent

MANUAL_FIELDS = [
    {
        "name": "committee_session",
        "required": True,
        "message": "Provide the project review committee session wording used in the approval mail.",
    },
    {
        "name": "minutes_no",
        "required": True,
        "message": "Provide the meeting minutes number.",
    },
    {
        "name": "issue_date",
        "required": True,
        "message": "Provide the issuance/sign-off date.",
    },
    {
        "name": "portfolio_cutoff_date",
        "required": True,
        "message": "Provide the cutoff date for the department portfolio metrics.",
    },
    {
        "name": "portfolio_amount",
        "required": True,
        "message": "Provide the cumulative invested amount as of the cutoff date.",
    },
    {
        "name": "portfolio_weighted_tax_xirr",
        "required": True,
        "message": "Provide the weighted average tax-after XIRR as of the cutoff date.",
    },
    {
        "name": "reference_or_challenge_rate",
        "required": True,
        "message": "Provide the relevant challenge/reference rate cited in the approval mail.",
    },
    {
        "name": "pricing_policy_year",
        "required": True,
        "message": "Provide the pricing policy year used in the approval mail.",
    },
    {
        "name": "addressee",
        "required": False,
        "message": "Optional addressee. Defaults to 王总.",
    },
]

OPTIONAL_OVERRIDES = [
    "project_name_override",
    "project_name_bracket_override",
    "tax_xirr_override",
]

PROFILE_CONFIG = {
    "guiyang-pv-xlsx": {
        "template_path": SKILL_ROOT / "assets" / "guiyang-pv-price-approval.txt",
        "report_format": "xlsx",
    },
    "storage-workbook-xlsx": {
        "template_path": SKILL_ROOT / "assets" / "storage-workbook-price-approval.txt",
        "report_format": "xlsx",
    },
    "huilai-storage-docx": {
        "template_path": SKILL_ROOT / "assets" / "huilai-storage-price-approval.txt",
        "report_format": "docx",
    },
}


def missing_manual_fields(supplemental_fields: dict) -> list[dict]:
    missing = []
    for field in MANUAL_FIELDS:
        if not field["required"]:
            continue
        value = supplemental_fields.get(field["name"])
        if value is None or str(value).strip() == "":
            missing.append(
                {
                    "name": field["name"],
                    "source": "user",
                    "message": field["message"],
                }
            )
    return missing
