#!/usr/bin/env python3
"""Versioned context loader for the lease-project-scan report fusion layer.

The project scan produces many small, source-specific artifacts.  This module
is the seam that turns those artifacts into one auditable context.  It keeps
file I/O, legacy field adaptation, source resolution, evidence registration,
and C1 freshness checks together so section renderers can stay pure.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Mapping


SCHEMA_VERSION = "lease_report_fusion.v2"
READ_MATRIX = "read_completeness_matrix.csv"
PAGE_EVIDENCE = "page_evidence_index.csv"
SOURCE_MANIFEST = "source_reading_manifest.json"
C1_COMPARISON_KEY_FIELDS = (
    "scenario_id",
    "monitored_object",
    "monitored_object_type",
    "constraint_layer",
    "analysis_method",
    "limit_basis",
    "monitored_value_type",
    "source_locator",
)

SOURCE_READING_INPUTS = [SOURCE_MANIFEST]
BUSINESS_INPUTS = [
    "facts.jsonl",
    "evidence_matrix.csv",
    "risk_register.csv",
    "cashflow_terms.json",
    "revenue_model.json",
    "modules/feasibility/revenue_audit.json",
    "modules/grid_access/grid_access_facts.json",
    "modules/policy/storage_policy_data.json",
    "modules/policy/policy_source_index.csv",
    "modules/policy/province_benchmark_data.json",
    "modules/operator/operator_contract_extract.md",
    "modules/operator/operator_obligation_table.csv",
]

VALID_PERMISSIONS = {
    "strong_claims_allowed",
    "positive_claims_only",
    "scoped_claims_required",
    "technical_failure_only",
}
PERMISSION_RANK = {
    "strong_claims_allowed": 0,
    "positive_claims_only": 1,
    "scoped_claims_required": 2,
    "technical_failure_only": 3,
}


QA_PACKAGE_LABELS = {
    "access": "接入系统/并网资料",
    "credit": "征信资料包",
    "entity_certificate": "承租人与担保主体证照",
    "land_property": "项目用地与产权资料",
    "project_compliance": "项目备案与建设合规资料",
    "entity_compliance": "主体合规资料",
    "historical_finance": "担保主体历史财务资料",
    "operation_contract": "运营/运维资料",
    "epc_supply": "EPC与供货施工资料",
    "site_contract": "场地租赁与用地合同",
    "other_contract": "其他合同与协议",
    "financial_model": "项目财务测算资料",
    "revenue_recheck": "现货收益复核资料",
}

QA_PACKAGE_QUESTIONS = {
    "access": "确认接入节点、升压站、送出线路、调度接口、断面约束及限充限放条件。",
    "credit": "补齐主体、报告日期、直接债务、或有负债、逾期/关注及担保责任范围。",
    "entity_certificate": "确认承租人及担保主体证照的主体名称、有效期和登记信息。",
    "land_property": "确认项目用地/产权权利人、坐落、用途、面积、期限及可建设、可出租边界。",
    "project_compliance": "确认备案、纳规、规划、环评、土地、消防、节能等建设合规文件的文号、主体、日期和项目对应关系。",
    "entity_compliance": "确认主体合规资料的文件主体、日期、有效期及与担保责任的对应关系。",
    "historical_finance": "确认担保主体历史财务、税务及应收应付资料的期间、金额和核验口径。",
    "operation_contract": "确认运营/运维主体、费用、可用率、结算、扣减、免责和收益兜底条款。",
    "epc_supply": "确认EPC/供货施工主体、合同金额、工期、付款、质保、违约及项目资产交付责任。",
    "site_contract": "确认场地租赁/用地合同主体、租金、期限、转租、建设许可、违约及续期安排。",
    "other_contract": "确认合同/协议主体、金额、期限、付款、扣减、违约和兜底责任。",
    "financial_model": "回填收益项、金额、计算公式、引用期间、效率/衰减、运营费用和债务服务覆盖口径。",
    "revenue_recheck": "回填15分钟价格、充放电策略、SOC、调度、考核、结算及收益复核模型的输入和结果。",
}

QA_PACKAGE_PRIORITIES = {
    "access": "P0",
    "credit": "P0",
    "operation_contract": "P0",
    "site_contract": "P0",
    "epc_supply": "P1",
    "financial_model": "P0",
    "revenue_recheck": "P0",
}

QA_PACKAGE_OWNERS = {
    "access": "电网/项目方",
    "credit": "客户/担保人",
    "entity_certificate": "客户",
    "land_property": "客户/项目方",
    "project_compliance": "项目方/主管部门",
    "entity_compliance": "客户/担保人",
    "historical_finance": "客户/担保人",
    "operation_contract": "运营方/项目方",
    "epc_supply": "EPC/设备供应商",
    "site_contract": "项目方/出租方",
    "other_contract": "客户/合同相对方",
    "financial_model": "客户/财务模型编制方",
    "revenue_recheck": "运营方/交易结算方",
}


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(item for item in (_text(v) for v in value) if item)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value).strip()


def _first(mapping: Mapping[str, Any], names: Iterable[str], default: Any = "") -> Any:
    for name in names:
        value = mapping.get(name)
        if value is not None and value != "":
            return value
    return default


def _scalar(value: Any) -> Any:
    if isinstance(value, Mapping) and "value" in value:
        return value.get("value")
    return value


def parse_list(value: Any) -> list[str]:
    """Read list-like CSV/JSON cells while keeping legacy strings usable."""

    if value is None or value == "":
        return []
    if isinstance(value, (tuple, set, list)):
        return [_text(item) for item in value if _text(item)]
    raw = _text(value)
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        parsed = None
    if isinstance(parsed, list):
        return [_text(item) for item in parsed if _text(item)]
    if isinstance(parsed, dict):
        return [_text(parsed)]
    return [item.strip() for item in re.split(r"[;,；，]+", raw) if item.strip()]


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    try:
        content = path.read_text(encoding="utf-8-sig").replace("\x00", " ")
    except (OSError, UnicodeDecodeError):
        return []
    return list(csv.DictReader(content.splitlines()))


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _read_markdown_tables(text: str) -> list[list[dict[str, str]]]:
    """Parse simple pipe tables from module Markdown without owning prose."""

    lines = text.splitlines()
    tables: list[list[dict[str, str]]] = []
    index = 0
    while index + 1 < len(lines):
        header = lines[index].strip()
        separator = lines[index + 1].strip()
        if not (header.startswith("|") and header.endswith("|")):
            index += 1
            continue
        if not (separator.startswith("|") and separator.endswith("|") and "-" in separator):
            index += 1
            continue
        headers = [cell.strip() for cell in header.strip("|").split("|")]
        rows: list[dict[str, str]] = []
        index += 2
        while index < len(lines):
            line = lines[index].strip()
            if not (line.startswith("|") and line.endswith("|")):
                break
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) >= len(headers):
                rows.append({headers[pos]: cells[pos] for pos in range(len(headers))})
            index += 1
        if rows:
            tables.append(rows)
        index += 1
    return tables


def _is_nonempty(path: Path) -> bool:
    try:
        return path.exists() and path.stat().st_size > 0
    except OSError:
        return False


def _sha256_bytes(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def hash_file(path: Path) -> str:
    try:
        return _sha256_bytes(path.read_bytes())
    except (OSError, ValueError):
        return ""


def hash_json(value: Any) -> str:
    return _sha256_bytes(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def _normalise_hash(value: Any) -> str:
    raw = _text(value)
    if not raw:
        return ""
    return raw if raw.startswith("sha256:") else "sha256:" + raw


def _parse_decimal(value: Any) -> Decimal | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    raw = _text(value).replace(",", "").replace("，", "")
    raw = raw.replace("兆瓦", "").replace("MWh", "").replace("MW", "").replace("mw", "")
    raw = raw.replace("％", "%").replace("%", "").strip()
    if not raw:
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _normalise_value(value: Any) -> str:
    number = _parse_decimal(value)
    if number is not None:
        return format(number.normalize(), "f")
    return _text(value).strip().casefold()


def _file_source_hash(run_dir: Path, source_file: str) -> str:
    source = Path(source_file) if source_file else Path()
    candidates = []
    if source_file and source.is_absolute():
        candidates.append(source)
    if source_file:
        candidates.append(run_dir / source_file)
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return hash_file(candidate)
    return ""


@dataclass
class Diagnostic:
    code: str
    message: str
    severity: str = "warning"
    domain: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvidenceRecord:
    evidence_id: str
    source_kind: str
    source_file: str = ""
    source_hash: str = ""
    pdf_page: str = ""
    printed_page: str = ""
    source_locator: str = ""
    excerpt: str = ""
    producer: str = ""
    confidence: str = "medium"
    claim_keys: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Fact:
    """Typed view of the canonical fact shape used by the v2 context."""

    claim_key: str
    subject_key: str
    attribute: str
    value_raw: Any = ""
    value_normalized: Any = ""
    unit: str = ""
    period: str = ""
    source_ref: str = ""
    source_rank: int = 0
    confidence: str = "medium"
    selection_status: str = "selected"
    fact_ids: list[str] = field(default_factory=list)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "Fact":
        return cls(
            claim_key=_text(value.get("claim_key")),
            subject_key=_text(value.get("subject_key")),
            attribute=_text(value.get("attribute")),
            value_raw=value.get("value_raw", ""),
            value_normalized=value.get("value_normalized", ""),
            unit=_text(value.get("unit")),
            period=_text(value.get("period")),
            source_ref=_text(value.get("source_ref")),
            source_rank=int(value.get("source_rank") or 0),
            confidence=_text(value.get("confidence")) or "medium",
            selection_status=_text(value.get("selection_status")) or "selected",
            fact_ids=parse_list(value.get("fact_ids")),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvidenceRegistry:
    """Canonical evidence IDs with scoped aliases for legacy module IDs."""

    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.records: dict[str, EvidenceRecord] = {}
        self.aliases: dict[str, str] = {}
        self._counters = {"F": 0, "E": 0}

    @staticmethod
    def _canonical(value: Any) -> str:
        raw = _text(value)
        return raw if re.fullmatch(r"[FE]-\d{3,}", raw) else ""

    def _next(self, prefix: str) -> str:
        prefix = prefix if prefix in self._counters else "F"
        self._counters[prefix] = max(
            self._counters[prefix],
            max(
                [int(item.split("-", 1)[1]) for item in self.records if item.startswith(prefix + "-") and item.split("-", 1)[1].isdigit()]
                or [0]
            ),
        )
        self._counters[prefix] += 1
        return f"{prefix}-{self._counters[prefix]:03d}"

    def _same_record(self, existing: EvidenceRecord, incoming: EvidenceRecord) -> bool:
        if existing.source_file and incoming.source_file and existing.source_file != incoming.source_file:
            return False
        if existing.source_locator and incoming.source_locator and existing.source_locator != incoming.source_locator:
            return False
        return True

    def register(
        self,
        *,
        preferred_id: str = "",
        source_kind: str = "module_artifact",
        source_file: str = "",
        pdf_page: Any = "",
        printed_page: Any = "",
        source_locator: Any = "",
        excerpt: Any = "",
        producer: str = "",
        confidence: str = "medium",
        claim_keys: Iterable[str] = (),
        aliases: Iterable[str] = (),
        prefix: str = "F",
    ) -> str:
        canonical = self._canonical(preferred_id)
        incoming = EvidenceRecord(
            evidence_id=canonical or "",
            source_kind=source_kind,
            source_file=_text(source_file),
            source_hash=_file_source_hash(self.run_dir, _text(source_file)),
            pdf_page=_text(pdf_page),
            printed_page=_text(printed_page),
            source_locator=_text(source_locator),
            excerpt=_text(excerpt),
            producer=_text(producer),
            confidence=_text(confidence) or "medium",
            claim_keys=[_text(key) for key in claim_keys if _text(key)],
        )
        if canonical and canonical in self.records:
            if not self._same_record(self.records[canonical], incoming):
                scoped = f"{_text(source_kind)}:{canonical}"
                existing_scoped = self.aliases.get(scoped)
                if existing_scoped:
                    canonical = existing_scoped
                else:
                    canonical = self._next(prefix)
                    incoming.evidence_id = canonical
                    self.records[canonical] = incoming
                    self.aliases[scoped] = canonical
            else:
                existing = self.records[canonical]
                existing.claim_keys = list(dict.fromkeys(existing.claim_keys + incoming.claim_keys))
                if not existing.excerpt and incoming.excerpt:
                    existing.excerpt = incoming.excerpt
        else:
            canonical = canonical or self._next(prefix)
            incoming.evidence_id = canonical
            self.records[canonical] = incoming
        for alias in aliases:
            alias_text = _text(alias)
            if not alias_text:
                continue
            if source_kind:
                self.aliases[f"{source_kind}:{alias_text}"] = canonical
            if alias_text not in self.records:
                self.aliases[alias_text] = canonical
        preferred_text = _text(preferred_id)
        if preferred_text:
            if source_kind:
                self.aliases[f"{source_kind}:{preferred_text}"] = canonical
            if preferred_text not in self.records:
                self.aliases[preferred_text] = canonical
        return canonical

    def resolve(self, value: Any, source_hint: str = "") -> str:
        raw = _text(value)
        if not raw:
            return ""
        if source_hint and f"{source_hint}:{raw}" in self.aliases:
            return self.aliases[f"{source_hint}:{raw}"]
        canonical = self._canonical(raw)
        if canonical and canonical in self.records:
            return canonical
        if raw in self.aliases:
            return self.aliases[raw]
        return ""

    def refs(self) -> list[str]:
        return sorted(self.records)

    def as_dict(self) -> dict[str, Any]:
        return {
            "records": {key: value.to_dict() for key, value in self.records.items()},
            "aliases": dict(sorted(self.aliases.items())),
        }


def _row_ref_values(row: Mapping[str, Any]) -> list[str]:
    values: list[str] = []
    for key in (
        "evidence_id",
        "evidence_ids",
        "page_evidence_id",
        "reference",
        "references",
        "evidence_ref",
        "evidence_refs",
    ):
        values.extend(parse_list(row.get(key)))
    return list(dict.fromkeys(values))


def _row_source_file(row: Mapping[str, Any]) -> str:
    return _text(_first(row, ["source_file", "source_files", "file", "source_document", "path", "file_name"]))


def _row_locator(row: Mapping[str, Any]) -> str:
    return _text(_first(row, ["source_locator", "source_anchor", "evidence_locator", "locator_text", "locator", "source_table", "source_figure"]))


def _register_row_evidence(
    registry: EvidenceRegistry,
    row: Mapping[str, Any],
    *,
    source_kind: str,
    producer: str,
    prefix: str = "F",
    claim_keys: Iterable[str] = (),
) -> list[str]:
    refs = _row_ref_values(row)
    claim_keys = list(claim_keys) + [
        _text(row.get("claim_key")),
        _text(row.get("fact_id")),
        _text(row.get("report_section")),
    ]
    preferred = next((item for item in refs if re.fullmatch(r"[FE]-\d{3,}", item)), "")
    aliases = [item for item in refs if item != preferred]
    if source_kind == "page_evidence" and preferred:
        aliases.append(preferred)
        preferred = ""
    excerpt = _first(row, ["excerpt", "claim_text", "claim", "ocr_text_excerpt", "text", "summary"])
    canonical = registry.register(
        preferred_id=preferred,
        source_kind=source_kind,
        source_file=_row_source_file(row),
        pdf_page=_first(row, ["pdf_page", "source_page", "page", "page_no", "pdf_page_no"]),
        printed_page=_first(row, ["printed_page", "report_page", "printed_page_no"]),
        source_locator=_row_locator(row),
        excerpt=excerpt,
        producer=producer or _text(row.get("producer")),
        confidence=_text(row.get("confidence")) or "medium",
        claim_keys=claim_keys,
        aliases=aliases,
        prefix=prefix,
    )
    return [canonical]


def canonicalize_refs(
    registry: EvidenceRegistry,
    values: Any,
    *,
    source_hint: str = "",
    source_kind: str = "module_artifact",
    source_file: str = "",
    source_locator: str = "",
    excerpt: str = "",
    producer: str = "",
    prefix: str = "E",
) -> list[str]:
    result: list[str] = []
    for value in parse_list(values):
        resolved = registry.resolve(value, source_hint)
        if not resolved and re.fullmatch(r"[FE]-\d{3,}", value):
            resolved = registry.register(
                preferred_id=value,
                source_kind=source_kind,
                source_file=source_file,
                source_locator=source_locator,
                excerpt=excerpt,
                producer=producer,
                prefix=prefix,
            )
        if not resolved and value:
            resolved = registry.register(
                source_kind=source_kind,
                source_file=source_file,
                source_locator=source_locator,
                excerpt=excerpt or value,
                producer=producer,
                prefix=prefix,
                aliases=[value],
            )
        if resolved and resolved not in result:
            result.append(resolved)
    return result


def normalize_fact(
    raw: Mapping[str, Any],
    *,
    registry: EvidenceRegistry,
    run_dir: Path,
    index: int,
    source_kind: str = "facts_file",
    producer: str = "facts",
) -> dict[str, Any]:
    category = _text(raw.get("category"))
    claim = _text(_first(raw, ["claim", "text", "description", "事实"]))
    subject = _text(_first(raw, ["subject", "subject_key", "entity", "主体", "对象"]))
    attribute = _text(_first(raw, ["attribute", "predicate", "field", "指标", "字段"]))
    if not subject and category.casefold() in {
        "project",
        "project_fact",
        "project_profile",
        "项目",
        "项目事实",
    }:
        subject = "project"
    if not attribute:
        attribute = {
            "project_profile": "项目事实",
            "project": "项目事实",
            "grid_access": "接入事实",
            "operator": "运营事实",
            "revenue": "收益事实",
            "credit": "征信事实",
            "ownership": "股权结构",
            "filing": "备案事实",
            "land": "土地事实",
            "epc": "EPC事实",
            "cashflow": "现金流事实",
        }.get(category.casefold(), "事实" if claim else "")
    fact_id = _text(raw.get("fact_id")) or f"FACT-{index:04d}"
    claim_key = _text(raw.get("claim_key")) or ":".join(
        part for part in [category or "fact", subject, attribute, fact_id if claim and not raw.get("value") else ""] if part
    ) or f"fact:{index:04d}"
    source_file = _row_source_file(raw)
    locator = _row_locator(raw) or _text(raw.get("evidence_locator"))
    evidence_ids = canonicalize_refs(
        registry,
        _first(raw, ["evidence_ids", "evidence_id", "reference", "evidence_refs", "evidence_ref"]),
        source_hint=source_kind,
        source_kind=source_kind,
        source_file=source_file,
        source_locator=locator,
        excerpt=_first(raw, ["excerpt", "claim", "text", "value"]),
        producer=producer,
        prefix="F" if source_kind in {"facts_file", "project_file"} else "E",
    )
    if not evidence_ids and locator:
        locator_ref = registry.resolve(locator)
        if locator_ref:
            evidence_ids = [locator_ref]
        else:
            evidence_ids = [
                registry.register(
                    source_kind=source_kind,
                    source_file=source_file,
                    source_locator=locator,
                    excerpt=_first(raw, ["excerpt", "claim", "text", "value"]),
                    producer=producer,
                    prefix="F" if source_kind in {"facts_file", "project_file"} else "E",
                )
            ]
    value_raw = _first(raw, ["value_raw", "value", "content", "事实", "claim", "text", "description"], claim)
    normalized = _text(raw.get("value_normalized")) or _text(value_raw)
    return {
        "fact_id": fact_id,
        "claim_key": claim_key,
        "subject_key": subject or _text(raw.get("subject_key")),
        "attribute": attribute,
        "value_raw": value_raw,
        "value_normalized": normalized,
        "unit": _text(raw.get("unit")),
        "period": _text(_first(raw, ["period", "data_period", "report_date", "引用年份/期间"])),
        "source_ref": evidence_ids[0] if evidence_ids else "",
        "source_refs": evidence_ids,
        "source_rank": int(raw.get("source_rank") or _source_rank(source_kind, producer)),
        "confidence": _text(raw.get("confidence")) or "medium",
        "selection_status": _text(raw.get("selection_status")) or "selected",
        "fact_ids": parse_list(raw.get("fact_ids")) or [fact_id],
        "source_file": source_file,
        "source_locator": locator,
        "producer": producer or _text(raw.get("producer")),
        "category": category,
        "quarantine_reason": _text(raw.get("quarantine_reason")),
        "raw": dict(raw),
    }


def _source_rank(source_kind: str, producer: str = "") -> int:
    text = f"{source_kind} {producer}".casefold()
    if any(token in text for token in ["professional", "module", "structured", "artifact"]):
        return 400
    if "facts" in text:
        return 350
    if any(token in text for token in ["csv", "markdown", "md"]):
        return 250
    if any(token in text for token in ["ocr", "vision", "page"]):
        return 150
    if any(token in text for token in ["reference", "benchmark"]):
        return 50
    return 200


def resolve_fact_candidates(facts: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Resolve same-value candidates and retain substantive conflicts."""

    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for fact in facts:
        raw = fact.get("raw", {})
        if raw.get("quarantine") or raw.get("is_other_project") or raw.get("project_match") is False:
            fact["selection_status"] = "quarantined"
            fact["quarantine_reason"] = fact.get("quarantine_reason") or "来源标记为其他项目或项目对应关系未确认"
            continue
        key = (
            _text(fact.get("claim_key")),
            _text(fact.get("period")),
            _text(fact.get("unit")),
        )
        groups.setdefault(key, []).append(fact)
    conflicts: list[dict[str, Any]] = []
    for key, candidates in groups.items():
        value_groups: dict[str, list[dict[str, Any]]] = {}
        for fact in candidates:
            value_groups.setdefault(_normalise_value(fact.get("value_normalized")), []).append(fact)
        if len(value_groups) == 1:
            combined_refs = list(dict.fromkeys(ref for fact in candidates for ref in fact.get("source_refs", [])))
            for fact in candidates:
                fact["selection_status"] = "merged" if len(candidates) > 1 else "selected"
                fact["source_refs"] = combined_refs
                fact["source_ref"] = combined_refs[0] if combined_refs else fact.get("source_ref", "")
        else:
            ordered = sorted(candidates, key=lambda item: (-int(item.get("source_rank", 0)), item.get("fact_id", "")))
            for fact in candidates:
                fact["selection_status"] = "conflicted"
            conflicts.append(
                {
                    "conflict_id": f"FACT-CONFLICT-{len(conflicts) + 1:03d}",
                    "claim_key": key[0],
                    "period": key[1],
                    "candidates": [
                        {
                            "fact_id": fact.get("fact_id", ""),
                            "value": fact.get("value_normalized", ""),
                            "source_rank": fact.get("source_rank", 0),
                            "evidence_ids": fact.get("source_refs", []),
                        }
                        for fact in ordered
                    ],
                    "selected_fact_id": "",
                    "resolution_status": "conflicted",
                    "evidence_ids": list(dict.fromkeys(ref for fact in candidates for ref in fact.get("source_refs", []))),
                }
            )
    return facts, conflicts


def _domain(
    status: str = "missing",
    *,
    facts: list[dict[str, Any]] | None = None,
    gaps: list[str] | None = None,
    conflicts: list[dict[str, Any]] | None = None,
    source_refs: Iterable[str] = (),
    records: Mapping[str, Any] | None = None,
    claim_policy: str = "scoped_claims_required",
) -> dict[str, Any]:
    return {
        "status": status,
        "claim_policy": claim_policy,
        "facts": facts or [],
        "gaps": list(dict.fromkeys(gaps or [])),
        "conflicts": conflicts or [],
        "source_refs": list(dict.fromkeys(ref for ref in source_refs if ref)),
        "records": dict(records or {}),
    }


def _status_for(has_data: bool, gaps: list[str], conflicts: list[dict[str, Any]] | None = None) -> str:
    if not has_data:
        return "missing"
    if conflicts or gaps:
        return "partial"
    return "ready"


def _has_payload(value: Any) -> bool:
    if isinstance(value, Mapping):
        return any(_has_payload(item) for item in value.values())
    if isinstance(value, (list, tuple, set)):
        return bool(value)
    return value not in (None, "", False)


def _policy_for(status: str, read_permission: str = "", conflicts: bool = False, stale: bool = False) -> str:
    if stale or status in {"invalid", "stale"}:
        return "technical_failure_only"
    candidates = [PERMISSION_RANK.get(read_permission, 1)] if read_permission else [1]
    if status == "missing":
        candidates.append(2)
    if status == "partial" or conflicts:
        candidates.append(2)
    rank = max(candidates)
    return {value: key for key, value in PERMISSION_RANK.items()}[rank]


def _permission_for_rows(rows: list[Mapping[str, Any]], default: str = "positive_claims_only") -> str:
    permissions = []
    for row in rows:
        permission = _text(row.get("report_permission") or row.get("permission"))
        if permission in VALID_PERMISSIONS:
            permissions.append(permission)
    if not permissions:
        return default
    return max(permissions, key=lambda item: PERMISSION_RANK[item])


def _critical_row(row: Mapping[str, Any]) -> bool:
    doc_class = _text(row.get("critical_doc_class"))
    return doc_class not in {"", "ordinary"} or _text(row.get("negative_claim_guard")).casefold() in {"true", "1", "yes"}


def _domain_for_doc(row: Mapping[str, Any]) -> str:
    required = set(parse_list(row.get("required_by_modules") or row.get("required_modules")))
    doc_class = _text(row.get("critical_doc_class") or row.get("document_role"))
    if "grid_access" in required or doc_class in {"grid_access_opinion", "grid_access_report", "grid_access", "grid_approval", "one_line_diagram"}:
        return "grid_access"
    if "credit" in required or doc_class == "credit_report":
        return "credit"
    if "policy" in required:
        return "policy"
    if "operator" in required:
        return "operator"
    if "feasibility" in required or doc_class in {"model", "feasibility_report", "feasibility"}:
        return "feasibility"
    if doc_class in {"contract"}:
        return "operator"
    return "read"


def _qa_text(matrix: Mapping[str, Any]) -> str:
    return " ".join(
        [
            _text(matrix.get("file_name")),
            _text(matrix.get("path")),
            _text(matrix.get("critical_doc_class")),
        ]
    )


def qa_package_for_matrix(matrix: Mapping[str, Any]) -> str:
    doc_class = _text(matrix.get("critical_doc_class"))
    text = _qa_text(matrix)
    if doc_class in {"grid_access_opinion", "grid_access_report", "grid_access", "grid_approval", "one_line_diagram"}:
        return "access"
    if doc_class in {"credit_report", "credit", "guarantee_material"}:
        return "credit"
    if doc_class in {"model", "feasibility_report", "feasibility"}:
        return "revenue_recheck" if any(token in text for token in ["现货收益", "政策brief", "逐日模型", "月度汇总", "情景投影", "model_"]) else "financial_model"
    if doc_class == "contract":
        if not any(token in text for token in ["合同", "协议", "EPC", "供货", "运维", "运营", "场地", "租赁", "承诺", "招标"]):
            return ""
        if any(token in text for token in ["运维", "运营"]):
            return "operation_contract"
        if any(token in text for token in ["EPC", "供货", "施工", "招标"]):
            return "epc_supply"
        if any(token in text for token in ["场地", "租赁", "用地"]):
            return "site_contract"
        return "other_contract"
    if doc_class == "certificate_bundle":
        if any(token in text for token in ["不动产", "产权", "土地", "用地"]):
            return "land_property"
        if any(token in text for token in ["营业执照", "开户", "身份证", "证照"]):
            return "entity_certificate"
        return ""
    if doc_class == "compliance_pack":
        if any(token in text for token in ["财务", "报表", "应收", "应付", "税"]):
            return "historical_finance"
        if any(token in text for token in ["备案", "纳规", "规划", "环评", "消防", "节能", "安评", "土地", "用地", "产权", "不动产"]):
            return "project_compliance"
        return "entity_compliance"
    return ""


def _qa_gap_rows(matrix_rows: list[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [
        row
        for row in matrix_rows
        if _text(row.get("report_permission")) in {"scoped_claims_required", "technical_failure_only"}
        or parse_list(row.get("critical_fields_missing"))
    ]


def qa_rows_from_runtime(
    run_dir: Path,
    matrix_rows: list[Mapping[str, Any]],
    run_status: Mapping[str, Any],
    *,
    registry: EvidenceRegistry | None = None,
) -> list[dict[str, Any]]:
    """Group technical matrix/jobs into business-facing QA packages.

    The compatibility path keeps the old three-argument function usable by
    existing callers.  The context path supplies a registry so each package
    points to the relevant canonical evidence ID.
    """

    matrix_by_file_id = {_text(row.get("file_id")): row for row in matrix_rows if _text(row.get("file_id"))}
    packages: dict[str, dict[str, Any]] = {}

    def bucket_for(package: str) -> dict[str, Any]:
        return packages.setdefault(package, {"matrices": {}, "jobs": [], "blocking_fields": set(), "source_files": []})

    for matrix in _qa_gap_rows(matrix_rows):
        package = qa_package_for_matrix(matrix)
        if not package:
            continue
        bucket = bucket_for(package)
        file_id = _text(matrix.get("file_id"))
        bucket["matrices"][file_id] = matrix
        bucket["blocking_fields"].update(parse_list(matrix.get("critical_fields_missing")))
        source = _text(matrix.get("path") or matrix.get("file_name"))
        if source and source not in bucket["source_files"]:
            bucket["source_files"].append(source)

    for job in run_status.get("unfinished_jobs", []) or []:
        if not isinstance(job, Mapping):
            continue
        file_id = _text(job.get("file_id"))
        matrix = matrix_by_file_id.get(file_id, {})
        package = qa_package_for_matrix(matrix)
        if not package:
            continue
        bucket = bucket_for(package)
        bucket["jobs"].append(dict(job))
        bucket["blocking_fields"].update(parse_list(job.get("blocking_fields")))
        source = _text(job.get("source_file"))
        if source and source not in bucket["source_files"]:
            bucket["source_files"].append(source)

    ordered = sorted(
        packages.items(),
        key=lambda item: (
            0 if QA_PACKAGE_PRIORITIES.get(item[0], "P1") == "P0" else 1,
            list(QA_PACKAGE_LABELS).index(item[0]) if item[0] in QA_PACKAGE_LABELS else 999,
        ),
    )
    rows: list[dict[str, Any]] = []
    for package, bucket in ordered:
        source_files = list(dict.fromkeys(bucket["source_files"]))
        file_ids = list(bucket["matrices"])
        for job in bucket["jobs"]:
            if _text(job.get("file_id")) and _text(job.get("file_id")) not in file_ids:
                file_ids.append(_text(job.get("file_id")))
        source_label = f"{QA_PACKAGE_LABELS.get(package, package)}（{len(source_files)}份）"
        if len(source_files) == 1:
            source_label = source_files[0]
        references: list[str] = []
        for matrix in bucket["matrices"].values():
            if registry:
                references.extend(
                    canonicalize_refs(
                        registry,
                        _first(matrix, ["evidence_ids", "evidence_id", "reference"]),
                        source_kind="read_matrix",
                        source_file=_text(matrix.get("path") or matrix.get("file_name")),
                        source_locator=_text(matrix.get("notes")),
                        excerpt=_text(matrix.get("critical_fields_missing")),
                        producer="ocr_preflight",
                        prefix="F",
                    )
                )
        if not references and registry and source_files:
            references.append(
                registry.register(
                    source_kind="read_matrix",
                    source_file=source_files[0],
                    excerpt=", ".join(sorted(bucket["blocking_fields"])),
                    producer="report_fusion_context",
                    prefix="F",
                )
            )
        reference = references[0] if references else ""
        technical_note = f"关联{len(bucket['jobs'])}项未闭合图像/视觉任务。" if bucket["jobs"] else ""
        rows.append(
            {
                "qa_id": f"QA-{len(rows) + 1:03d}",
                "qa_type": "unfinished_vision_job" if bucket["jobs"] else "ocr_gap",
                "qa_type_label": "业务补材料/核验",
                "business_package": package,
                "file_id": ";".join(file_ids),
                "source_file": source_label,
                "source_files": json.dumps(source_files, ensure_ascii=False),
                "question": QA_PACKAGE_QUESTIONS.get(package, "确认关键业务字段并补齐证据。") + (f" {technical_note}" if technical_note else ""),
                "business_question": QA_PACKAGE_QUESTIONS.get(package, "确认关键业务字段并补齐证据。"),
                "blocking_fields": json.dumps(sorted(bucket["blocking_fields"]), ensure_ascii=False),
                "owner_hint": QA_PACKAGE_OWNERS.get(package, "客户/项目方"),
                "priority": QA_PACKAGE_PRIORITIES.get(package, "P1"),
                "technical_job_count": str(len(bucket["jobs"])),
                "source_file_count": str(len(source_files)),
                "reference": reference,
                "evidence_ids": references or ([reference] if reference else []),
                "risk_ids": [],
                "gap_ids": [f"GAP-{len(rows) + 1:03d}"],
                "request_key": f"{package}|{'/'.join(sorted(bucket['blocking_fields']))}|{'/'.join(source_files)}",
            }
        )
    return rows


def qa_generation_summary(matrix_rows: list[Mapping[str, Any]], run_status: Mapping[str, Any], qa_rows: list[Mapping[str, Any]]) -> dict[str, Any]:
    technical_matrix_rows = _qa_gap_rows(matrix_rows)
    unfinished_jobs = [job for job in (run_status.get("unfinished_jobs", []) or []) if isinstance(job, Mapping)]
    matrix_keys = {_text(row.get("file_id")) or f"matrix-record-{idx}" for idx, row in enumerate(technical_matrix_rows, 1)}
    job_keys = {_text(job.get("file_id")) or f"vision-record-{idx}" for idx, job in enumerate(unfinished_jobs, 1)}
    unique = len(matrix_keys | job_keys)
    raw = len(technical_matrix_rows) + len(unfinished_jobs)
    return {
        "technical_matrix_gap_rows": len(technical_matrix_rows),
        "technical_unfinished_vision_jobs": len(unfinished_jobs),
        "technical_raw_record_count": raw,
        "technical_unique_file_count": unique,
        "technical_duplicate_record_count": max(0, raw - unique),
        "technical_work_item_count": unique,
        "business_candidate_file_count": len({
            _text(row.get("file_id"))
            for row in technical_matrix_rows
            if qa_package_for_matrix(row)
        }),
        "business_candidate_job_count": sum(
            1 for job in unfinished_jobs if qa_package_for_matrix(next((row for row in matrix_rows if _text(row.get("file_id")) == _text(job.get("file_id"))), {}))
        ),
        "business_qa_count": len(qa_rows),
        "merged_and_filtered_item_count": max(0, unique - len(qa_rows)),
        "generation_rule": "读取矩阵和vision_jobs是同一技术读取链条的两张台账；技术记录先按资料文件去重，再把业务相关文件按资料包合并为业务QA。两张台账的行数不直接相加为客户问题数。",
    }


def _risk_ref_values(row: Mapping[str, Any]) -> list[str]:
    values = []
    values.extend(parse_list(row.get("evidence_ids")))
    values.extend(parse_list(row.get("reference")))
    values.extend(parse_list(row.get("evidence_id")))
    values.extend(parse_list(row.get("evidence_ref")))
    values.extend(parse_list(row.get("evidence_refs")))
    return list(dict.fromkeys(values))


def normalize_risk_row(
    row: Mapping[str, Any],
    *,
    registry: EvidenceRegistry | None = None,
    index: int = 1,
    source_hint: str = "risk_register",
) -> dict[str, Any]:
    """Normalize current and legacy risk-register columns into one contract."""

    evidence_ids = _risk_ref_values(row)
    if registry:
        evidence_ids = canonicalize_refs(
            registry,
            evidence_ids,
            source_hint=source_hint,
            source_kind="risk_register",
            source_file=_text(row.get("source_file")),
            source_locator=_text(row.get("trigger_basis")),
            excerpt=_first(row, ["risk_point", "risk_fact", "risk"]),
            producer="risk_register",
            prefix="F",
        )
    risk_id = _text(row.get("risk_id")) or f"R-{index:03d}"
    category = _text(_first(row, ["category", "risk_category", "风险类别"])) or "待分类风险"
    risk_point = _text(_first(row, ["risk_point", "risk_fact", "risk_description", "risk", "风险点", "风险描述"])) or "风险事实待补"
    trigger_basis = _text(_first(row, ["trigger_basis", "basis", "触发依据"]))
    if not trigger_basis:
        trigger_basis = _text(row.get("source_file")) or "来源未形成明确触发依据"
    impact = _text(_first(row, ["impact", "lease_debt_impact", "debt_impact", "影响"]))
    if not impact:
        impact = "该风险可能影响项目现金流、运营边界或租赁债权回收，需结合资料进一步核实"
    recommended_action = _text(_first(row, ["recommended_action", "action", "mitigation_note", "核验动作", "建议核验动作"])) or "补充资料并复核"
    return {
        "risk_id": risk_id,
        "category": category,
        "risk_point": risk_point,
        "trigger_basis": trigger_basis,
        "impact": impact,
        "recommended_action": recommended_action,
        "fact_ids": parse_list(row.get("fact_ids")),
        "evidence_ids": evidence_ids,
        "status": _text(row.get("status")) or "open",
        "subject_key": _text(row.get("subject_key")),
        "affected_domain": _text(row.get("affected_domain")),
        "risk_key": _text(row.get("risk_key")) or risk_id,
        "qa_ids": parse_list(row.get("qa_ids")),
        "gap_ids": parse_list(row.get("gap_ids")),
        "request_key": _text(row.get("request_key")),
        "raw": dict(row),
    }


def c1_comparison_set_key(row: Mapping[str, Any]) -> tuple[str, ...]:
    """Return the method- and locator-isolated C1 comparison identity."""

    return tuple(
        _text(row.get(field))
        for field in C1_COMPARISON_KEY_FIELDS
    )


def _resolution(value: Any) -> Decimal:
    number = _parse_decimal(value)
    if number is None:
        return Decimal("1")
    exponent = number.as_tuple().exponent
    return Decimal("1").scaleb(exponent) if exponent < 0 else Decimal("1")


def normalize_c1_row(row: Mapping[str, Any], *, registry: EvidenceRegistry, index: int = 1) -> dict[str, Any]:
    """Normalize C1 rows and recalculate sign-safe thermal metrics."""

    normalized = dict(row)
    value = _parse_decimal(_first(row, ["monitored_value_mw", "monitored_value", "flow_mw", "flow", "station_load_mw"]))
    limit = _parse_decimal(_first(row, ["limit_mw", "limit", "capacity_mw", "capacity"]))
    source_locator = _row_locator(row)
    evidence_ids = canonicalize_refs(
        registry,
        _first(row, ["evidence_id", "evidence_ids", "page_evidence_id"]),
        source_kind="c1_artifact",
        source_file=_row_source_file(row),
        source_locator=source_locator,
        excerpt=_text(row.get("source_conflict")) or source_locator,
        producer="grid_access_c1",
        prefix="E",
    )
    if not evidence_ids:
        evidence_ids = [
            registry.register(
                source_kind="c1_artifact",
                source_file=_row_source_file(row),
                pdf_page=_first(row, ["pdf_page", "source_page", "page"]),
                printed_page=_first(row, ["printed_page", "report_page"]),
                source_locator=source_locator,
                excerpt=source_locator,
                producer="grid_access_c1",
                prefix="E",
            )
        ]
    normalized["evidence_id"] = evidence_ids[0]
    normalized["evidence_ids"] = evidence_ids
    normalized["source_locator"] = source_locator
    normalized["comparison_key"] = c1_comparison_set_key(normalized)
    normalized["source_signed_value_mw"] = _text(_first(row, ["monitored_value_mw", "monitored_value", "flow_mw", "flow"]))
    if value is not None and limit is not None and limit > 0:
        resolution = _parse_decimal(row.get("source_resolution_mw")) or max(_resolution(value), _resolution(limit))
        tolerance = _parse_decimal(row.get("boundary_tolerance_mw")) or resolution / Decimal("2")
        calculated = abs(value) / limit * Decimal("100")
        headroom = limit - abs(value)
        normalized["calculated_utilization_pct"] = format(calculated.normalize(), "f")
        normalized["headroom_mw"] = format(headroom.normalize(), "f")
        normalized["source_resolution_mw"] = format(resolution.normalize(), "f")
        normalized["boundary_tolerance_mw"] = format(tolerance.normalize(), "f")
        if headroom > tolerance:
            normalized["physical_status"] = normalized.get("physical_status") or "通过，有余量"
        elif abs(headroom) <= tolerance:
            normalized["physical_status"] = normalized.get("physical_status") or "触及边界"
        else:
            normalized["physical_status"] = normalized.get("physical_status") or "超限"
    reported_constraint = _parse_decimal(_first(row, ["reported_constraint_value_mw", "constraint_margin_mw", "constraint_value_mw", "constraint_value", "restricted_power_mw"]))
    semantics = _text(row.get("constraint_value_semantics"))
    if reported_constraint is not None and semantics in {"negative_means_restricted", "explicit_restricted_power"}:
        normalized["normalized_restricted_power_mw"] = format(
            (max(Decimal("0"), -reported_constraint) if semantics == "negative_means_restricted" else max(Decimal("0"), reported_constraint)).normalize(),
            "f",
        )
    elif not semantics or semantics not in {"negative_means_restricted", "explicit_restricted_power"}:
        normalized["normalized_restricted_power_mw"] = ""
    normalized["action"] = _normalise_action(_first(row, ["action", "storage_action", "condition"]))
    normalized["storage_power_mw"] = _text(_first(row, ["storage_power_mw", "storage_power", "power_mw"]))
    normalized["limit_mw"] = _text(_first(row, ["limit_mw", "limit", "capacity_mw", "capacity"]))
    normalized["monitored_value_mw"] = _text(_first(row, ["monitored_value_mw", "monitored_value", "flow_mw", "flow", "station_load_mw"]))
    return normalized


def _normalise_action(value: Any) -> str:
    raw = _text(value).casefold()
    if any(token in raw for token in ["baseline", "base", "基准", "原始", "不考虑储能"]):
        return "baseline"
    if any(token in raw for token in ["discharge", "放电", "放出", "放"]):
        return "discharge"
    if any(token in raw for token in ["charge", "充电", "充入", "充"]):
        return "charge"
    return raw


def _c1_hash_candidates(run_dir: Path, access_payload: dict[str, Any], manifest: Mapping[str, Any]) -> set[str]:
    candidates = set()
    file_hash = hash_file(run_dir / "modules" / "grid_access" / "grid_access_facts.json")
    if file_hash:
        candidates.add(file_hash)
    if access_payload:
        candidates.add(hash_json(access_payload))
    return candidates


def assess_c1_freshness(
    run_dir: Path,
    *,
    access_payload: dict[str, Any],
    assessment: Mapping[str, Any],
    manifest: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare artifact hashes with current access facts and source manifest."""

    artifact_hash = _normalise_hash(
        _first(assessment, ["source_hash", "grid_access_facts_hash", "input_hash"])
    )
    declared_manifest_hash = _normalise_hash(_first(assessment, ["source_reading_manifest_hash", "manifest_hash"]))
    candidates = _c1_hash_candidates(run_dir, access_payload, manifest)
    reasons: list[str] = []
    status = "fresh"
    if not assessment:
        return {
            "status": "not_run",
            "fresh": False,
            "artifact_source_hash": "",
            "current_hashes": sorted(candidates),
            "reasons": ["c1_support_assessment.json missing"],
        }
    access_hashes = {
        hash_file(run_dir / "modules" / "grid_access" / "grid_access_facts.json"),
        hash_json(access_payload) if access_payload else "",
    } - {""}
    if artifact_hash:
        if artifact_hash not in access_hashes:
            status = "stale"
            reasons.append("c1_support_assessment.source_hash does not match current access facts or manifest")
    else:
        status = "legacy_unverified"
        reasons.append("C1 artifact lacks source_hash; legacy rows are rendered with scoped wording")
    if declared_manifest_hash:
        actual_manifest_hash = hash_file(run_dir / SOURCE_MANIFEST)
        if declared_manifest_hash != actual_manifest_hash:
            status = "stale"
            reasons.append("C1 artifact manifest hash does not match current source_reading_manifest.json")
    return {
        "status": status,
        "fresh": status in {"fresh", "legacy_unverified"},
        "artifact_source_hash": artifact_hash,
        "current_hashes": sorted(candidates),
        "reasons": reasons,
    }


def _load_c1_context(
    run_dir: Path,
    access_payload: dict[str, Any],
    registry: EvidenceRegistry,
    manifest: Mapping[str, Any],
    diagnostics: list[Diagnostic],
) -> dict[str, Any]:
    c1_dir = run_dir / "modules" / "grid_access"
    assessment = _read_json(c1_dir / "c1_support_assessment.json")
    matrix = _read_csv(c1_dir / "c1_scenario_matrix.csv")
    summary = _read_text(c1_dir / "c1_summary.md")
    if not assessment and not matrix and not summary:
        return {
            "present": False,
            "status": "not_run",
            "support_status": "not_assessed",
            "coverage_status": "not_assessed",
            "reconciliation_status": "not_assessed",
            "freshness": {"status": "not_run", "fresh": False, "reasons": ["C1 artifacts absent"]},
            "assessment": {},
            "rows": [],
            "raw_rows": [],
            "summary": "",
            "comparison_sets": [],
            "takeaway_candidates": [],
        }
    declared_schema = _text(assessment.get("schema_version")) if assessment else ""
    if declared_schema and declared_schema != "grid_access_c1.v1":
        diagnostic = Diagnostic(
            "C1_INVALID_SCHEMA",
            f"C1 artifact schema_version={declared_schema}，无法按 grid_access_c1.v1 解释；正文仅使用A层事实。",
            severity="error",
            domain="grid_access",
            details={"declared_schema_version": declared_schema},
        )
        diagnostics.append(diagnostic)
        return {
            "present": True,
            "status": "invalid",
            "support_status": "not_assessed",
            "coverage_status": "not_assessed",
            "reconciliation_status": "not_assessed",
            "freshness": {"status": "invalid", "fresh": False, "reasons": ["unsupported C1 schema_version"]},
            "assessment": assessment,
            "rows": [],
            "raw_rows": matrix,
            "summary": summary,
            "comparison_sets": [],
            "takeaway_candidates": [],
            "blockers": ["invalid_schema_version"],
            "source_conflicts": [],
            "claim_policy": "technical_failure_only",
        }
    freshness = assess_c1_freshness(run_dir, access_payload=access_payload, assessment=assessment, manifest=manifest)
    if freshness["status"] == "stale":
        diagnostics.append(
            Diagnostic(
                "C1_STALE",
                "C1 artifact source_hash 与当前接入事实或 source_reading_manifest 不一致；正文仅使用 A 层事实。",
                domain="grid_access",
                details=freshness,
            )
        )
    elif freshness["status"] == "legacy_unverified":
        diagnostics.append(
            Diagnostic(
                "C1_LEGACY_HASH",
                "C1 artifact 缺少 source_hash，按旧运行目录兼容规则保留行级结果并使用范围性措辞。",
                domain="grid_access",
                details=freshness,
            )
        )
    rows = []
    if freshness["fresh"]:
        rows = [normalize_c1_row(row, registry=registry, index=index) for index, row in enumerate(matrix, 1)]
    normalized_assessment = dict(assessment)
    if rows:
        normalized_comparison_sets = []
        raw_comparison_sets = assessment.get("comparison_set", [])
        for index, group in enumerate(_group_c1_rows(rows)):
            item = raw_comparison_sets[index] if isinstance(raw_comparison_sets, list) and index < len(raw_comparison_sets) else {}
            normalized_comparison_sets.append(
                {
                    **(item if isinstance(item, Mapping) else {}),
                    "key": "|".join(c1_comparison_set_key(group[0])),
                    "comparison_key_fields": list(c1_comparison_set_key(group[0])),
                    "row_count": len(group),
                }
            )
        normalized_assessment["comparison_set"] = normalized_comparison_sets
    support = _text(assessment.get("support_status")) or ("supported" if rows else "unsupported")
    coverage = _text(assessment.get("coverage_status")) or "partial"
    reconciliation = _text(assessment.get("reconciliation_status")) or "not_assessed"
    conflicts = list(assessment.get("source_conflicts") or [])
    for row in rows:
        source_conflict = _text(row.get("source_conflict"))
        if source_conflict:
            conflicts.append(
                {
                    "conflict_id": f"C1-ROW-{len(conflicts) + 1:03d}",
                    "message": source_conflict,
                    "scenario_id": _text(row.get("scenario_id")),
                    "source_locator": _text(row.get("source_locator")),
                    "evidence_ids": row.get("evidence_ids", []),
                }
            )
    if conflicts and reconciliation == "clear":
        reconciliation = "conflicted"
    for conflict in conflicts:
        if not isinstance(conflict, dict):
            continue
        refs = canonicalize_refs(
            registry,
            conflict.get("evidence_ids") or conflict.get("references"),
            source_kind="c1_conflict",
            source_file=_text(conflict.get("source_file")),
            source_locator=_text(conflict.get("source_locator")),
            excerpt=_text(conflict.get("message")),
            producer="grid_access_c1",
            prefix="E",
        )
        if refs:
            conflict["evidence_ids"] = refs
    normalized_assessment["reconciliation_status"] = reconciliation
    comparison_sets: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for row in rows:
        comparison_sets.setdefault(c1_comparison_set_key(row), []).append(row)
    candidates = assessment.get("takeaway_candidates") or []
    if not candidates:
        candidates = _rank_c1_candidates(rows, coverage, reconciliation)
    return {
        "present": True,
        "status": "stale" if freshness["status"] == "stale" else "ready",
        "support_status": support,
        "coverage_status": coverage,
        "reconciliation_status": reconciliation,
        "freshness": freshness,
        "assessment": normalized_assessment,
        "rows": rows,
        "raw_rows": matrix,
        "summary": summary,
        "comparison_sets": [
            {"key": list(key), "rows": group}
            for key, group in comparison_sets.items()
        ],
        "takeaway_candidates": candidates,
        "blockers": list(assessment.get("blockers") or []),
        "source_conflicts": conflicts,
        "claim_policy": _c1_claim_policy(support, coverage, reconciliation, freshness["status"]),
    }


def _group_c1_rows(rows: list[Mapping[str, Any]]) -> list[list[Mapping[str, Any]]]:
    groups: dict[tuple[str, ...], list[Mapping[str, Any]]] = {}
    for row in rows:
        groups.setdefault(c1_comparison_set_key(row), []).append(row)
    return list(groups.values())


def _rank_c1_candidates(rows: list[dict[str, Any]], coverage: str, reconciliation: str) -> list[dict[str, Any]]:
    scored = []
    for row in rows:
        value = _parse_decimal(row.get("monitored_value_mw"))
        limit = _parse_decimal(row.get("limit_mw"))
        headroom = _parse_decimal(row.get("headroom_mw"))
        restricted = _parse_decimal(row.get("normalized_restricted_power_mw")) or Decimal("0")
        utilization = abs(value) / limit * Decimal("100") if value is not None and limit and limit > 0 else Decimal("0")
        score = (Decimal("100000") if restricted > 0 else Decimal("0"))
        if row.get("physical_status") == "超限":
            score += Decimal("90000")
        elif row.get("physical_status") == "触及边界":
            score += Decimal("80000")
        elif headroom is not None and headroom <= Decimal("2"):
            score += Decimal("70000") - headroom
        if row.get("source_conflict"):
            score += Decimal("60000")
        score += utilization
        scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], _text(item[1].get("scenario_id")), _text(item[1].get("source_locator"))))
    selected = []
    seen = set()
    wording = "most adverse" if coverage == "complete" and reconciliation == "clear" else "highest observed within covered rows"
    for _, row in scored:
        key = (_text(row.get("scenario_id")), _text(row.get("monitored_object")), _text(row.get("constraint_layer")), _text(row.get("analysis_method")))
        if key in seen:
            continue
        seen.add(key)
        item = dict(row)
        item["selection_wording"] = wording
        selected.append(item)
        if len(selected) >= 3:
            break
    return selected


def _c1_claim_policy(support: str, coverage: str, reconciliation: str, freshness: str) -> str:
    if freshness == "stale":
        return "technical_failure_only"
    if support != "supported":
        return "scoped_claims_required"
    if coverage == "complete" and reconciliation == "clear" and freshness == "fresh":
        return "strong_claims_allowed"
    return "scoped_claims_required"


def _classify_fact_domain(fact: Mapping[str, Any]) -> str:
    category = _text(fact.get("category")).casefold()
    subject = _text(fact.get("subject_key")).casefold()
    attribute = _text(fact.get("attribute")).casefold()
    text = " ".join([category, subject, attribute, _text(fact.get("producer")).casefold()])
    if (
        category in {"project", "project_fact", "project_profile", "项目", "项目事实"}
        or subject in {"project", "项目"}
        or any(token in attribute for token in ["项目名称", "项目地点", "项目地址", "项目规模", "建设规模", "项目状态", "省份", "项目类型"])
    ) and not any(token in attribute for token in ["项目公司", "承租人", "股东", "保证人"]):
        return "project"
    if any(token in text for token in ["operator", "运营", "兜底", "保底", "差额补足"]) and any(token in text for token in ["合同", "兜底", "保底", "运营", "operator"]):
        if attribute not in {"运营方", "运营主体", "operator"} or any(token in attribute for token in ["兜底", "保底", "合同", "费用", "可用率", "结算"]):
            return "operator"
    if any(token in text for token in ["party", "主体", "承租", "股东", "保证人", "运营方", "epc", "供货"]):
        return "parties"
    if any(token in text for token in ["资产", "asset", "备案", "filing", "土地", "land", "产权", "消防", "设备", "合规", "compliance", "certificate", "ownership"]):
        return "assets"
    if any(token in text for token in ["接入", "潮流", "断面", "变电站", "升压", "线路", "grid_access"]):
        return "grid_access"
    if any(token in text for token in ["征信", "债务", "担保", "信用", "credit"]):
        return "credit"
    if any(token in text for token in ["政策", "现货", "调频", "容量", "市场", "policy"]):
        return "policy"
    if any(token in text for token in ["运营", "合同", "兜底", "operator"]):
        return "operator"
    if any(token in text for token in ["收益", "可研", "投资", "模型", "feasibility", "revenue"]):
        return "feasibility"
    return "project"


def _party_records(payload: Mapping[str, Any], facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    parties = payload.get("parties")
    rows: list[dict[str, Any]] = []
    if isinstance(parties, list):
        rows.extend(dict(item) for item in parties if isinstance(item, Mapping))
    elif isinstance(parties, Mapping):
        for role_key, value in parties.items():
            if isinstance(value, Mapping):
                row = dict(value)
                row.setdefault("role", {
                    "lessee": "承租人",
                    "guarantor": "担保人/股东",
                    "operator": "运营方",
                    "ultimate_parent": "实控人/最终母公司",
                    "epc_contractor": "EPC承包方",
                    "design_institute": "可研报告编制单位",
                }.get(_text(role_key), _text(role_key) or "主体"))
                rows.append(row)
            elif value not in (None, ""):
                rows.append({"role": _text(role_key), "name": value})
    for role_key in ["lessee", "guarantor", "operator", "ultimate_parent", "epc_contractor", "design_institute"]:
        value = payload.get(role_key)
        if isinstance(value, Mapping):
            row = dict(value)
            row.setdefault("role", _text(role_key))
            rows.append(row)
    for fact in facts:
        domain = _classify_fact_domain(fact)
        if domain != "parties" or fact.get("selection_status") == "quarantined":
            continue
        rows.append(
            {
                "role": fact.get("attribute") or fact.get("category") or "主体",
                "name": fact.get("value_normalized") or fact.get("value_raw") or "",
                "notes": fact.get("source_locator", ""),
                "fact_ids": fact.get("fact_ids", []),
                "evidence_ids": fact.get("source_refs", []),
                "status": fact.get("selection_status", "selected"),
            }
        )
    dedup: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = (
            _text(row.get("role")),
            _text(row.get("name") or row.get("legal_name") or row.get("entity_name") or row.get("法人或自然人全称")),
        )
        if key == ("", ""):
            continue
        normalized = {
            "role": key[0] or "主体",
            "name": key[1],
            "type": _text(row.get("type")),
            "notes": _text(row.get("notes") or row.get("备注")),
            "fact_ids": parse_list(row.get("fact_ids")),
            "evidence_ids": parse_list(row.get("evidence_ids") or row.get("evidence_id")),
            "status": _text(row.get("status")) or "located",
        }
        if key in dedup:
            dedup[key]["fact_ids"] = list(dict.fromkeys(dedup[key]["fact_ids"] + normalized["fact_ids"]))
            dedup[key]["evidence_ids"] = list(dict.fromkeys(dedup[key]["evidence_ids"] + normalized["evidence_ids"]))
        else:
            dedup[key] = normalized
    return list(dedup.values())


def _asset_records(payload: Mapping[str, Any], facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [dict(item) for item in payload.get("assets", []) if isinstance(item, Mapping)] if isinstance(payload.get("assets"), list) else []
    for fact in facts:
        if _classify_fact_domain(fact) == "assets" and fact.get("selection_status") != "quarantined":
            rows.append(
                {
                    "category": fact.get("attribute") or fact.get("category") or "项目资产",
                    "details": {"value": fact.get("value_normalized") or fact.get("value_raw"), "source_locator": fact.get("source_locator", "")},
                    "source_file": fact.get("source_file", ""),
                    "fact_ids": fact.get("fact_ids", []),
                    "evidence_ids": fact.get("source_refs", []),
                    "status": fact.get("selection_status", "located"),
                }
            )
    return rows


def _legacy_access_items(payload: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    """Adapt the pre-v2 access summary into the v2 row-oriented contract."""

    access_items = payload.get("access_items")
    items = [dict(item) for item in access_items if isinstance(item, Mapping)] if isinstance(access_items, list) else []
    summary = payload.get("access_summary")
    summary_labels = {
        "voltage_level": "接入电压等级",
        "connection_point": "接入节点",
        "connection_lines": "送出线路",
        "interval_expansion": "站内扩建间隔",
        "line_investor": "线路/间隔投资归属",
        "first_connection": "首次并网目标",
        "approval_document": "接入批复",
        "approval_date": "批复日期",
        "approval_validity": "批复有效期",
        "early_warning": "区域接入预警",
    }
    if isinstance(summary, Mapping) and not items:
        for key, label in summary_labels.items():
            value = summary.get(key)
            if value in (None, ""):
                continue
            items.append(
                {
                    "item": label,
                    "located_info": value,
                    "risk_meaning": "该接入事实影响项目的工程边界、调度执行和收益结算。",
                    "evidence_ids": payload.get("evidence_ids") or payload.get("evidence_refs") or [],
                }
            )
    constraints = payload.get("constraints")
    if isinstance(constraints, list):
        for constraint in constraints:
            if isinstance(constraint, Mapping):
                items.append(
                    {
                        "item": _text(constraint.get("type")) or "接入约束",
                        "located_info": _first(constraint, ["description", "value", "claim"]),
                        "risk_meaning": f"约束严重度：{_text(constraint.get('severity')) or '待核'}；需要映射到可调用能力和现金流。",
                        "evidence_ids": constraint.get("evidence_ids") or constraint.get("evidence_id") or constraint.get("references") or [],
                    }
                )
    shared_rows: list[dict[str, Any]] = []
    shared = payload.get("shared_facilities") or payload.get("shared_facility_items")
    shared_labels = {
        "shared_booster_station": "共用升压站",
        "shared_outgoing_line": "共用送出线路",
        "shared_main_transformer": "共用主变",
        "shared_busbar": "共用母线",
        "image_layer_status": "接入图像层",
        "note": "共用设施补充说明",
    }
    if isinstance(shared, list):
        shared_rows = [dict(item) for item in shared if isinstance(item, Mapping)]
    elif isinstance(shared, Mapping):
        for key, value in shared.items():
            if key == "image_layer_status":
                continue
            if value in (None, ""):
                continue
            shared_rows.append(
                {
                    "item": shared_labels.get(_text(key), _text(key) or "共用设施"),
                    "located_info": value,
                    "impact": "共用设施状态影响计量、故障责任、检修窗口和运营扣减。",
                    "judgment": "以接网协议、一次接线图和计量方案复核。",
                    "question": "补充共用设施协议、故障责任和调度边界。",
                    "evidence_ids": payload.get("evidence_ids") or payload.get("evidence_refs") or [],
                }
            )
    image_status = _text(shared.get("image_layer_status")) if isinstance(shared, Mapping) else ""
    return items, shared_rows, image_status


def _source_refs_from_records(records: Any) -> list[str]:
    refs: list[str] = []
    if isinstance(records, Mapping):
        refs.extend(parse_list(records.get("evidence_ids") or records.get("evidence_id") or records.get("reference")))
        for value in records.values():
            refs.extend(_source_refs_from_records(value))
    elif isinstance(records, list):
        for record in records:
            refs.extend(_source_refs_from_records(record))
    return list(dict.fromkeys(refs))


def _canonicalize_record_refs(
    registry: EvidenceRegistry,
    rows: Any,
    *,
    source_kind: str,
    producer: str,
    prefix: str = "E",
) -> list[dict[str, Any]]:
    if isinstance(rows, Mapping):
        iterable = list(rows.values())
    elif isinstance(rows, list):
        iterable = rows
    else:
        return []
    result: list[dict[str, Any]] = []
    for raw in iterable:
        if not isinstance(raw, Mapping):
            continue
        row = dict(raw)
        if row.get("quarantine") or row.get("is_other_project") or row.get("project_match") is False:
            row["selection_status"] = "quarantined"
            row["quarantine_reason"] = _text(row.get("quarantine_reason")) or "来源标记为其他项目或项目对应关系未确认"
        source_file = _row_source_file(row)
        locator = _row_locator(row)
        refs = canonicalize_refs(
            registry,
            _first(row, ["evidence_ids", "evidence_id", "reference", "references", "evidence_ref", "evidence_refs", "benchmark_reference", "证据索引"]),
            source_kind=source_kind,
            source_file=source_file,
            source_locator=locator,
            excerpt=_first(row, ["claim", "claim_text", "summary", "excerpt", "source_title", "item"]),
            producer=producer,
            prefix=prefix,
        )
        if not refs and any(_text(row.get(key)) for key in ["source_title", "source_label", "summary", "item", "channel", "revenue_item", "claim", "source_file", "file_name", "annual_revenue_wan", "total_revenue"]):
            refs = [
                registry.register(
                    source_kind=source_kind,
                    source_file=source_file,
                    pdf_page=_first(row, ["pdf_page", "source_page", "page", "page_no"]),
                    printed_page=_first(row, ["printed_page", "report_page"]),
                    source_locator=locator,
                    excerpt=_first(row, ["claim", "claim_text", "summary", "excerpt", "source_title", "item"]),
                    producer=producer,
                    prefix=prefix,
                )
            ]
        if refs:
            row["evidence_ids"] = refs
            row["evidence_id"] = refs[0]
        result.append(row)
    return result


def _format_wan(value: Any, suffix: str = "万元/年") -> str:
    number = _parse_decimal(value)
    if number is None:
        return _text(value)
    text = format(number.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"{text}{suffix}"


def _adapt_revenue_model(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Map the pre-v2 revenue model names to the renderer's canonical rows."""

    model = dict(payload)
    channels = model.get("revenue_channels") or model.get("revenue_items")
    if not channels:
        channels = model.get("revenue_sources") or []
    if isinstance(channels, Mapping):
        channels = list(channels.values())
    adapted_channels: list[dict[str, Any]] = []
    for raw in channels if isinstance(channels, list) else []:
        if isinstance(raw, Mapping):
            row = dict(raw)
        else:
            row = {"channel": raw}
        item = _first(row, ["channel", "item", "revenue_item", "收益项"], "收益项待核")
        annual = _first(row, ["annual_revenue_wan", "annual_revenue", "value", "金额"])
        row.setdefault("channel", item)
        row.setdefault("file_calculated", annual not in (None, ""))
        row.setdefault("file_assumption", _format_wan(annual) if annual not in (None, "") else "未单独量化")
        row.setdefault("model_treatment", "待材料回测")
        if row.get("evidence_strength") and not row.get("notes"):
            row["notes"] = f"证据强度：{row['evidence_strength']}"
        adapted_channels.append(row)
    model["revenue_channels"] = adapted_channels
    costs = model.get("cost_items") or model.get("costs") or []
    if isinstance(costs, Mapping):
        costs = list(costs.values())
    model["cost_items"] = [item if isinstance(item, Mapping) else {"item": item} for item in costs if item not in (None, "")]
    return model


def _legacy_benchmark_rows(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Flatten legacy benchmark mappings into rows used by Sections 6 and 8."""

    comparison = payload.get("multi_source_revenue_comparison")
    rows: list[dict[str, Any]] = []
    if isinstance(comparison, list):
        rows.extend(dict(item) for item in comparison if isinstance(item, Mapping))
    elif isinstance(comparison, Mapping):
        for name, raw in comparison.items():
            if not isinstance(raw, Mapping):
                continue
            row = dict(raw)
            row.setdefault("source_label", {
                "design_institute": "可研报告",
                "guangdong_benchmark": "广东省 benchmark",
            }.get(_text(name), _text(name) or "参考来源"))
            row.setdefault("total_revenue", _format_wan(_first(row, ["annual_revenue_wan", "total_revenue"])))
            row.setdefault("revenue_structure", _first(row, ["main_driver", "main_revenue_model", "revenue_structure"]))
            row.setdefault("project_hint", _first(comparison, ["discrepancy_analysis"], "参考口径需结合本项目条件回测") if name == "guangdong_benchmark" else "与项目可研口径对照")
            rows.append(row)
    benchmark = payload.get("guangdong_province_benchmark")
    if isinstance(benchmark, Mapping) and not any(_text(row.get("source_label")) == "广东省 benchmark" for row in rows):
        row = dict(benchmark)
        row.setdefault("source_label", "广东省 benchmark")
        row.setdefault("total_revenue", _format_wan(_first(row, ["average_annual_revenue_wan", "total_revenue"])))
        row.setdefault("revenue_structure", _first(row, ["main_revenue_model", "revenue_structure"]))
        row.setdefault("project_hint", _first(row, ["discrepancy_note"], "参考口径需结合本项目条件回测"))
        rows.append(row)
    return rows


def _payload_conflicts(
    payload: Mapping[str, Any],
    *,
    registry: EvidenceRegistry,
    domain: str,
) -> list[dict[str, Any]]:
    """Normalize conflict records supplied by a professional module."""

    raw_conflicts = payload.get("source_conflicts") or payload.get("conflicts") or []
    if isinstance(raw_conflicts, Mapping):
        raw_conflicts = [raw_conflicts]
    conflicts: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_conflicts if isinstance(raw_conflicts, list) else [], 1):
        item = dict(raw) if isinstance(raw, Mapping) else {"message": _text(raw)}
        item.setdefault("conflict_id", f"{domain.upper()}-CONFLICT-{index:03d}")
        item.setdefault("claim_key", _text(item.get("claim")) or f"{domain}:source_conflict")
        refs = canonicalize_refs(
            registry,
            item.get("evidence_ids") or item.get("evidence_id") or item.get("references"),
            source_kind=f"{domain}_conflict",
            source_file=_text(item.get("source_file")),
            source_locator=_text(item.get("source_locator") or item.get("locator")),
            excerpt=_text(item.get("message") or item.get("text")),
            producer=domain,
            prefix="E",
        )
        if refs:
            item["evidence_ids"] = refs
        item.setdefault("resolution_status", "conflicted")
        conflicts.append(item)
    return conflicts


def _extract_project_facts(
    project_name: str,
    module_candidates: Mapping[str, Any],
    raw_facts: list[dict[str, Any]],
    access_payload: Mapping[str, Any],
    policy_payload: Mapping[str, Any],
    revenue_payload: Mapping[str, Any],
    deal_structure: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "project" and fact.get("selection_status") != "quarantined"]
    existing = {_text(fact.get("attribute")) for fact in facts}
    if "项目名称" not in existing:
        facts.append(
            {
                "fact_id": "FACT-PROJECT-NAME",
                "claim_key": "project:name",
                "subject_key": "project",
                "attribute": "项目名称",
                "value_raw": project_name,
                "value_normalized": project_name,
                "unit": "",
                "period": "",
                "source_ref": "",
                "source_refs": [],
                "source_rank": 100,
                "confidence": "medium",
                "selection_status": "selected",
                "fact_ids": ["FACT-PROJECT-NAME"],
                "source_file": "",
                "source_locator": "CLI --project-name",
                "producer": "report_fusion_context",
                "category": "project",
            }
        )
        existing.add("项目名称")
    deal_structure = deal_structure or {}
    capacity_mw = _scalar(_first(deal_structure, ["capacity_mw", "power_mw"]))
    capacity_mwh = _scalar(_first(deal_structure, ["capacity_mwh", "energy_mwh"]))
    if capacity_mw not in (None, "") and capacity_mwh not in (None, ""):
        deal_scale = f"{capacity_mw}MW/{capacity_mwh}MWh"
    else:
        deal_scale = _scalar(_first(deal_structure, ["capacity", "project_scale", "scale"]))
    structured_values = [
        ("项目名称", _scalar(_first(deal_structure, ["project_name", "name"])), "project:name:source"),
        ("省份", _scalar(_first(deal_structure, ["province", "region"])) or _scalar(_first(module_candidates, ["province", "region"])) or _scalar(_first(policy_payload, ["province"])) or _scalar(_first(revenue_payload, ["province"])), "project:province"),
        ("城市", _scalar(_first(deal_structure, ["city"])), "project:city"),
        ("区县", _scalar(_first(deal_structure, ["county", "district"])), "project:county"),
        ("项目地点", _scalar(_first(deal_structure, ["location", "address", "project_location"])), "project:location:source"),
        ("项目规模", deal_scale or _scalar(_first(access_payload, ["project_scale", "scale", "capacity"])) or _scalar(_first(revenue_payload, ["project_scale", "scale"])), "project:scale"),
        ("项目状态", _scalar(_first(module_candidates, ["project_status", "status"])), "project:status"),
    ]

    for attribute, value, claim_key in structured_values:
        if value and attribute not in existing:
            facts.append(
                {
                    "fact_id": f"FACT-{attribute}",
                    "claim_key": claim_key,
                    "subject_key": "project",
                    "attribute": attribute,
                    "value_raw": value,
                    "value_normalized": value,
                    "unit": "",
                    "period": "",
                    "source_ref": "",
                    "source_refs": [],
                    "source_rank": 100,
                    "confidence": "medium",
                    "selection_status": "selected",
                    "fact_ids": [f"FACT-{attribute}"],
                    "source_file": "",
                    "source_locator": "module_candidates/revenue/payload",
                    "producer": "report_fusion_context",
                    "category": "project",
                }
            )
            existing.add(attribute)
    return facts


def _domain_status_from_artifacts(
    name: str,
    *,
    data: Any,
    facts: list[dict[str, Any]],
    gaps: list[str],
    read_permission: str,
    conflicts: list[dict[str, Any]] | None = None,
    stale: bool = False,
) -> dict[str, Any]:
    has_data = _has_payload(data) or bool(facts)
    status = "stale" if stale else _status_for(has_data, gaps, conflicts)
    return _domain(
        status,
        facts=facts,
        gaps=gaps,
        conflicts=conflicts,
        source_refs=[ref for fact in facts for ref in fact.get("source_refs", [])],
        records=data if isinstance(data, Mapping) else {"items": data} if data else {},
        claim_policy=_policy_for(status, read_permission, bool(conflicts), stale),
    )


def has_business_inputs(run_dir: Path) -> bool:
    if all(_is_nonempty(run_dir / path) for path in SOURCE_READING_INPUTS):
        return any(_is_nonempty(run_dir / path) for path in BUSINESS_INPUTS)
    return _is_legacy_run_readable(run_dir)


def _is_legacy_run_readable(run_dir: Path) -> bool:
    """Recognise pre-v2 runs that have the original source/file ledgers."""

    return (
        _is_nonempty(run_dir / "file_index.jsonl")
        and _is_nonempty(run_dir / "run_status.json")
        and any(_is_nonempty(run_dir / path) for path in BUSINESS_INPUTS)
    )


def missing_gate_inputs(run_dir: Path) -> list[str]:
    missing = [path for path in SOURCE_READING_INPUTS if not _is_nonempty(run_dir / path)]
    if not any(_is_nonempty(run_dir / path) for path in BUSINESS_INPUTS):
        missing.extend(BUSINESS_INPUTS)
    return missing


def load_fusion_context(run_dir: Path, project_name: str) -> "FusionContextResult":
    """Load and resolve a v2 context from one scan run directory."""

    run_dir = Path(run_dir)
    diagnostics: list[Diagnostic] = []
    legacy_manifest = not _is_nonempty(run_dir / SOURCE_MANIFEST) and _is_legacy_run_readable(run_dir)
    if not has_business_inputs(run_dir):
        diagnostics.append(
            Diagnostic(
                "MISSING_BUSINESS_INPUTS",
                "report fusion 需要 source_reading_manifest 与至少一项业务中间产物。",
                severity="error",
                details={"missing_gate_inputs": missing_gate_inputs(run_dir)},
            )
        )
        context = FusionContext(
            run={"run_dir": str(run_dir), "project_name": project_name, "schema_version": SCHEMA_VERSION},
            domains={name: _domain("missing") for name in _domain_names()},
            read={"source_manifest": {}, "completeness_matrix": [], "page_evidence": [], "run_status": {}},
            evidence=EvidenceRegistry(run_dir),
            conflicts=[],
            freshness={"artifacts": {}, "stale_artifacts": []},
            diagnostics=diagnostics,
            qa=[],
        )
        return FusionContextResult(context=context, status="blocked", diagnostics=diagnostics)

    run_status = _read_json(run_dir / "run_status.json")
    manifest = _read_json(run_dir / SOURCE_MANIFEST)
    if legacy_manifest:
        manifest = {
            "schema_version": "legacy_source_reading_manifest",
            "status": "legacy_unverified",
            "legacy": True,
            "source": "file_index.jsonl/read_completeness_matrix.csv/run_status.json",
        }
        diagnostics.append(
            Diagnostic(
                "LEGACY_SOURCE_MANIFEST",
                "旧运行目录缺少 source_reading_manifest.json，已依据原始文件台账进入兼容读取；来源完整性按 legacy_unverified 处理。",
                domain="read",
            )
        )
    matrix_rows = _read_csv(run_dir / READ_MATRIX)
    page_rows = _read_csv(run_dir / PAGE_EVIDENCE)
    page_candidates = _read_jsonl(run_dir / "page_candidates.jsonl")
    vision_jobs = _read_jsonl(run_dir / "vision_jobs.jsonl")
    matrix_meta = _read_json(run_dir / "read_completeness_matrix.meta.json")
    permission_rows = matrix_rows + [
        row for row in (run_status.get("report_permissions", []) or []) if isinstance(row, Mapping)
    ]
    module_candidates = _read_json(run_dir / "module_candidates.json")
    access_payload = _read_json(run_dir / "modules" / "grid_access" / "grid_access_facts.json")
    policy_payload = _read_json(run_dir / "modules" / "policy" / "storage_policy_data.json")
    revenue_payload = _read_json(run_dir / "revenue_model.json")
    cashflow_terms = _read_json(run_dir / "cashflow_terms.json")
    facts_raw = _read_jsonl(run_dir / "facts.jsonl")
    evidence_rows = _read_csv(run_dir / "evidence_matrix.csv")
    risk_rows = _read_csv(run_dir / "risk_register.csv")
    registry = EvidenceRegistry(run_dir)

    for row in evidence_rows:
        _register_row_evidence(registry, row, source_kind="evidence_matrix", producer=_text(row.get("producer")) or "evidence_matrix", prefix="F")
    for row in page_rows:
        _register_row_evidence(registry, row, source_kind="page_evidence", producer=_text(row.get("producer")) or "page_evidence", prefix="F")

    raw_facts = [
        normalize_fact(row, registry=registry, run_dir=run_dir, index=index, source_kind="facts_file", producer=_text(row.get("producer")) or "facts")
        for index, row in enumerate(facts_raw, 1)
    ]
    raw_facts, fact_conflicts = resolve_fact_candidates(raw_facts)
    conflicts = list(fact_conflicts)
    qa_rows = qa_rows_from_runtime(run_dir, matrix_rows, run_status, registry=registry)
    qa_summary = qa_generation_summary(matrix_rows, run_status, qa_rows)
    deal_structure = _read_json(run_dir / "deal_structure.json")
    asset_payload = _read_json(run_dir / "project_asset_conditions.json")
    payload_conflicts = {
        "project": _payload_conflicts(deal_structure, registry=registry, domain="parties"),
        "assets": _payload_conflicts(asset_payload, registry=registry, domain="assets"),
        "grid_access": _payload_conflicts(access_payload, registry=registry, domain="grid_access"),
        "revenue": _payload_conflicts(revenue_payload, registry=registry, domain="revenue"),
        "policy": _payload_conflicts(policy_payload, registry=registry, domain="policy"),
    }
    for items in payload_conflicts.values():
        conflicts.extend(items)

    project_facts = _extract_project_facts(project_name, module_candidates, raw_facts, access_payload, policy_payload, revenue_payload, deal_structure)
    project_domain = _domain_status_from_artifacts(
        "project",
        data={"project_name": project_name, "project_type": _scalar(_first(module_candidates, ["project_type", "type"])) or _infer_project_type(access_payload, revenue_payload, policy_payload, raw_facts)},
        facts=project_facts,
        gaps=[],
        read_permission=_permission_for_rows(permission_rows),
        conflicts=[item for item in conflicts if item.get("claim_key", "").startswith("project:") or item in payload_conflicts["project"]],
    )

    parties = _canonicalize_record_refs(
        registry,
        _party_records(deal_structure, raw_facts),
        source_kind="deal_structure",
        producer="deal_structure",
        prefix="F",
    )
    party_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "parties"]
    party_gaps = ["主体角色、全称或责任边界未形成结构化记录"] if not parties else []
    parties_domain = _domain_status_from_artifacts(
        "parties", data={"parties": parties}, facts=party_facts, gaps=party_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "parties")), conflicts=payload_conflicts["project"]
    )
    parties_domain["records"]["parties"] = parties

    assets = _canonicalize_record_refs(
        registry,
        _asset_records(asset_payload, raw_facts),
        source_kind="asset_artifact",
        producer="project_asset_conditions",
        prefix="F",
    )
    asset_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "assets"]
    asset_gaps = list(asset_payload.get("missing_or_unlocated") or []) if asset_payload else []
    if not assets:
        asset_gaps.append("备案、接入批复、土地/产权、合规和设备资产尚未形成结构化记录")
    assets_domain = _domain_status_from_artifacts(
        "assets", data={"assets": assets}, facts=asset_facts, gaps=asset_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "assets")), conflicts=payload_conflicts["assets"]
    )
    assets_domain["records"]["assets"] = assets

    feasibility_payload = _read_json(run_dir / "modules" / "feasibility" / "feasibility_facts.json")
    revenue_audit = _read_json(run_dir / "modules" / "feasibility" / "revenue_audit.json")
    feasibility_text = _read_text(run_dir / "modules" / "feasibility" / "feasibility_extract.md")
    vintage_rows = _read_csv(run_dir / "modules" / "feasibility" / "data_vintage_table.csv")
    assumption_rows = _read_csv(run_dir / "modules" / "feasibility" / "revenue_assumption_table.csv")
    feasibility_records = {
        "payload": feasibility_payload,
        "extract": feasibility_text,
        "extract_tables": _read_markdown_tables(feasibility_text),
        "revenue_audit": revenue_audit,
        "data_vintage": vintage_rows,
        "revenue_assumptions": assumption_rows,
    }
    feasibility_records["revenue_assumptions"] = _canonicalize_record_refs(registry, (revenue_audit.get("revenue_assumptions") or revenue_audit.get("rows") or assumption_rows), source_kind="feasibility_artifact", producer="feasibility", prefix="F")
    feasibility_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "feasibility"]
    feasibility_gaps = []
    if not feasibility_text and not feasibility_payload and not revenue_audit and not feasibility_facts:
        feasibility_gaps.append("可研核心字段、版本日期和收益测算未形成结构化记录")
    elif not feasibility_records["revenue_assumptions"]:
        feasibility_gaps.append("收益项金额/公式/期间/处理口径未形成结构化表")
    feasibility_domain = _domain_status_from_artifacts(
        "feasibility", data=feasibility_records, facts=feasibility_facts, gaps=feasibility_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "feasibility")), conflicts=[]
    )

    c1 = _load_c1_context(run_dir, access_payload, registry, manifest, diagnostics)
    legacy_access_items, legacy_shared_facilities, legacy_image_status = _legacy_access_items(access_payload)
    shared_impact_rows = _read_csv(run_dir / "modules" / "grid_access" / "shared_facility_impact.csv")
    shared_question_text = _read_text(run_dir / "modules" / "grid_access" / "shared_facility_questions.md")
    access_items = _canonicalize_record_refs(registry, legacy_access_items, source_kind="grid_access_artifact", producer="grid_access", prefix="F")
    shared_facilities = _canonicalize_record_refs(
        registry,
        legacy_shared_facilities + shared_impact_rows,
        source_kind="grid_access_shared_facility",
        producer="grid_access",
        prefix="F",
    )
    access_records = dict(access_payload)
    access_records["access_items"] = access_items
    access_records["shared_facilities"] = shared_facilities
    access_records["shared_facility_questions"] = shared_question_text
    if legacy_image_status:
        access_records["access_image_layer"] = "partial"
    access_records["c1"] = c1
    access_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "grid_access"]
    access_gaps = []
    if not access_payload and not access_facts:
        access_gaps.append("接入节点、监测对象、断面和运行方式未形成结构化事实")
    if access_payload and not access_items and not c1.get("rows"):
        access_gaps.append("接入事实缺少可展示的项目/设备/断面记录")
    if c1.get("status") == "stale":
        access_gaps.append("C1 结果已过期，需要按当前接入事实重新运行")
    elif c1.get("status") == "invalid":
        access_gaps.append("C1 产物 schema 无法解释，需要按当前版本重新运行")
    access_domain = _domain_status_from_artifacts(
        "grid_access", data=access_records, facts=access_facts, gaps=access_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "grid_access")), conflicts=payload_conflicts["grid_access"] + c1.get("source_conflicts", []), stale=False
    )
    access_domain["records"]["c1"] = c1
    access_domain["records"]["access_image_layer"] = _access_image_layer(_rows_for_domain(matrix_rows, "grid_access"))

    revenue_model = _adapt_revenue_model(revenue_payload)
    revenue_channels = _canonicalize_record_refs(registry, revenue_model.get("revenue_channels") or revenue_model.get("revenue_items") or [], source_kind="revenue_artifact", producer="revenue_model", prefix="F")
    cost_items = _canonicalize_record_refs(registry, revenue_model.get("cost_items") or [], source_kind="revenue_artifact", producer="revenue_model", prefix="F")
    revenue_model["revenue_channels"] = revenue_channels
    revenue_model["cost_items"] = cost_items
    revenue_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) in {"feasibility", "policy"}]
    revenue_gaps = []
    if not revenue_channels and not revenue_audit:
        revenue_gaps.append("收益通道、实现条件和成本项未形成项目模型记录")
    revenue_domain = _domain_status_from_artifacts(
        "revenue", data={"model": revenue_model, "audit": revenue_audit}, facts=revenue_facts, gaps=revenue_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "revenue")), conflicts=payload_conflicts["revenue"]
    )
    revenue_domain["records"]["model"] = revenue_model
    revenue_domain["records"]["cashflow_terms"] = cashflow_terms
    revenue_domain["records"]["audit"] = revenue_audit
    benchmark_payload = _read_json(run_dir / "modules" / "policy" / "province_benchmark_data.json").get("multi_source_revenue_comparison") or _legacy_benchmark_rows(revenue_payload)
    revenue_domain["records"]["benchmark"] = _canonicalize_record_refs(
        registry,
        benchmark_payload,
        source_kind="benchmark_reference",
        producer="benchmark_runner",
        prefix="E",
    )

    policy_sources = _canonicalize_record_refs(registry, policy_payload.get("sources") or [], source_kind="policy_artifact", producer="policy_runner", prefix="E")
    policy_index = _read_csv(run_dir / "modules" / "policy" / "policy_source_index.csv")
    policy_index = _canonicalize_record_refs(registry, policy_index, source_kind="policy_index", producer="policy_runner", prefix="E")
    policy_reference_text = _read_text(run_dir / "modules" / "policy" / "province_benchmark_reference.md")
    policy_records = dict(policy_payload)
    policy_records.update({"sources": policy_sources, "source_index": policy_index, "benchmark_reference": policy_reference_text})
    policy_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "policy"]
    policy_gaps = []
    if not policy_sources and not policy_index and not policy_facts:
        policy_gaps.append("当前官方政策/市场规则来源未形成结构化索引")
    if _text(policy_payload.get("policy_official_search_status")) in {"blocked", "partial", "blocked_or_partial"}:
        policy_gaps.append("官方政策检索状态为部分完成，当前结论需继续核验")
    policy_domain = _domain_status_from_artifacts(
        "policy", data=policy_records, facts=policy_facts, gaps=policy_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "policy")), conflicts=payload_conflicts["policy"]
    )
    policy_domain["records"] = policy_records

    operator_extract = _read_text(run_dir / "modules" / "operator" / "operator_contract_extract.md")
    operator_obligations = _read_csv(run_dir / "modules" / "operator" / "operator_obligation_table.csv")
    operator_strength = _read_text(run_dir / "modules" / "operator" / "operator_strength_scan.md")
    operator_records = {
        "contract_extract": operator_extract,
        "obligations": _canonicalize_record_refs(registry, operator_obligations, source_kind="operator_artifact", producer="operator", prefix="F"),
        "strength_scan": operator_strength,
    }
    operator_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "operator"]
    operator_gaps = []
    if not operator_extract and not operator_obligations and not operator_facts:
        operator_gaps.append("运营主体、兜底金额、扣减和结算条款未形成结构化记录")
    operator_domain = _domain_status_from_artifacts(
        "operator", data=operator_records, facts=operator_facts, gaps=operator_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "operator")), conflicts=[]
    )
    operator_domain["records"] = operator_records

    credit_summary = _read_text(run_dir / "modules" / "credit" / "credit_summary.md")
    credit_records_json = _read_json(run_dir / "modules" / "credit" / "credit_facts.json")
    credit_rows = _read_csv(run_dir / "modules" / "credit" / "credit_debt_table.csv")
    guarantee_rows = _read_csv(run_dir / "modules" / "credit" / "credit_guarantee_table.csv")
    credit_records = {
        "summary": credit_summary,
        "facts": credit_records_json,
        "debt_rows": _canonicalize_record_refs(registry, credit_rows, source_kind="credit_artifact", producer="credit", prefix="F"),
        "guarantee_rows": _canonicalize_record_refs(registry, guarantee_rows, source_kind="credit_artifact", producer="credit", prefix="F"),
    }
    credit_facts = [fact for fact in raw_facts if _classify_fact_domain(fact) == "credit"]
    credit_gaps = []
    if not credit_summary and not credit_rows and not guarantee_rows and not credit_records_json and not credit_facts:
        credit_gaps.append("征信主体、直接债务、或有负债和保证责任尚未形成结构化记录")
    credit_domain = _domain_status_from_artifacts(
        "credit", data=credit_records, facts=credit_facts, gaps=credit_gaps, read_permission=_permission_for_rows(_rows_for_domain(permission_rows, "credit")), conflicts=[]
    )
    credit_domain["records"] = credit_records

    normalized_risks = [normalize_risk_row(row, registry=registry, index=index) for index, row in enumerate(risk_rows, 1)]
    for qa in qa_rows:
        existing = next((row for row in normalized_risks if row.get("risk_key") == qa.get("request_key")), None)
        if existing is None:
            existing = normalize_risk_row(
                {
                    "risk_id": f"R-QA-{qa.get('qa_id', '')}",
                    "category": "资料/判断缺口",
                    "risk_point": f"{qa.get('source_file', '')} 的 {qa.get('blocking_fields', '关键字段')} 未闭合。",
                    "trigger_basis": qa.get("business_question", ""),
                    "impact": "关键资料未闭合时，项目第一还款来源和运营条件只能作范围判断。",
                    "recommended_action": qa.get("business_question", "补齐资料并复核"),
                    "evidence_ids": qa.get("evidence_ids") or [qa.get("reference", "")],
                    "risk_key": qa.get("request_key"),
                    "qa_ids": [qa.get("qa_id", "")],
                    "gap_ids": qa.get("gap_ids", []),
                    "request_key": qa.get("request_key", ""),
                },
                registry=registry,
                index=len(normalized_risks) + 1,
            )
            normalized_risks.append(existing)
        existing["qa_ids"] = list(dict.fromkeys(parse_list(existing.get("qa_ids")) + [qa.get("qa_id", "")]))
        existing["gap_ids"] = list(dict.fromkeys(parse_list(existing.get("gap_ids")) + parse_list(qa.get("gap_ids"))))
        existing["request_key"] = qa.get("request_key", "")
        qa["risk_ids"] = list(dict.fromkeys(parse_list(qa.get("risk_ids")) + [existing.get("risk_id", "")]))
        qa["qa_ids"] = [qa.get("qa_id", "")]
    risk_domain = _domain_status_from_artifacts(
        "risks", data={"risks": normalized_risks}, facts=[], gaps=[] if normalized_risks else ["风险登记表未形成"], read_permission=_permission_for_rows(permission_rows), conflicts=[]
    )
    risk_domain["records"]["risks"] = normalized_risks

    read_permissions = _permission_records(matrix_rows, run_status)
    read = {
        "source_manifest": manifest,
        "completeness_matrix": matrix_rows,
        "completeness_matrix_meta": matrix_meta,
        "page_evidence": page_rows,
        "page_candidates": page_candidates,
        "vision_jobs": vision_jobs,
        "run_status": run_status,
        "permissions": read_permissions,
        "technical_gaps": _qa_gap_rows(matrix_rows),
        "unfinished_jobs": run_status.get("unfinished_jobs", []) or [],
        "qa_summary": qa_summary,
    }
    domains = {
        "project": project_domain,
        "parties": parties_domain,
        "assets": assets_domain,
        "feasibility": feasibility_domain,
        "grid_access": access_domain,
        "revenue": revenue_domain,
        "operator": operator_domain,
        "credit": credit_domain,
        "policy": policy_domain,
        "risks": risk_domain,
        "qa": _domain("ready", records={"rows": qa_rows, "summary": qa_summary}, claim_policy="positive_claims_only"),
    }
    for domain in domains.values():
        domain["source_refs"] = list(dict.fromkeys(domain.get("source_refs", []) + _source_refs_from_records(domain.get("records", {}))))
    module_gaps = []
    for name, domain in domains.items():
        module_gaps.extend({"domain": name, "gap": gap} for gap in domain.get("gaps", []))
    domains["project"]["records"]["module_gaps"] = module_gaps
    domains["module_gaps"] = _domain(
        "partial" if module_gaps else "ready",
        gaps=[item["gap"] for item in module_gaps],
        records={"items": module_gaps},
        claim_policy="scoped_claims_required" if module_gaps else "positive_claims_only",
    )
    domains["project"]["records"]["project_type"] = _scalar(domains["project"]["records"].get("project_type")) or _infer_project_type(access_payload, revenue_payload, policy_payload, raw_facts)

    stale_artifacts = []
    if c1.get("status") == "stale":
        stale_artifacts.append("modules/grid_access/c1_support_assessment.json")
    freshness = {
        "artifacts": {
            "c1": c1.get("freshness", {}),
            "source_reading_manifest": hash_file(run_dir / SOURCE_MANIFEST),
            "grid_access_facts": hash_file(run_dir / "modules" / "grid_access" / "grid_access_facts.json"),
        },
        "stale_artifacts": stale_artifacts,
    }
    input_manifest_hash = hash_json(
        {
            "files": {
                path: hash_file(run_dir / path)
                for path in sorted(set(SOURCE_READING_INPUTS + BUSINESS_INPUTS + [READ_MATRIX, PAGE_EVIDENCE, "run_status.json"]))
                if _is_nonempty(run_dir / path)
            }
        }
    )
    module_partial = any(
        domains[name].get("status") in {"partial", "missing", "stale", "invalid"}
        for name in ["parties", "assets", "feasibility", "grid_access", "revenue", "operator", "credit", "policy", "risks"]
    )
    report_stage = _text(run_status.get("report_stage_recommendation")) or ("partial_final" if _has_critical_partial(matrix_rows) or module_partial else "final")
    if (stale_artifacts or _has_critical_partial(matrix_rows) or module_partial) and report_stage == "final":
        report_stage = "partial_final"
    run = {
        "run_dir": str(run_dir),
        "project_name": project_name,
        "project_type": domains["project"]["records"].get("project_type") or "unknown",
        "mode": _text(run_status.get("run_mode")) or _text(manifest.get("run_mode")) or "standard",
        "generated_at": _text(run_status.get("generated_at")),
        "input_manifest_hash": input_manifest_hash,
        "report_stage": report_stage if report_stage else ("partial_final" if stale_artifacts or _has_critical_partial(matrix_rows) else "final"),
    }
    all_conflicts = list(conflicts)
    all_conflicts.extend(item for item in c1.get("source_conflicts", []) if item not in all_conflicts)
    context = FusionContext(
        run=run,
        domains=domains,
        read=read,
        evidence=registry,
        conflicts=all_conflicts,
        freshness=freshness,
        diagnostics=diagnostics,
        qa=qa_rows,
    )
    status = "partial" if any(domain.get("status") in {"partial", "missing", "stale", "invalid"} for domain in domains.values()) or diagnostics else "ready"
    return FusionContextResult(context=context, status=status, diagnostics=diagnostics)


def _rows_for_domain(rows: list[Mapping[str, Any]], domain: str) -> list[Mapping[str, Any]]:
    selected = []
    for row in rows:
        if _domain_for_doc(row) == domain or domain in set(parse_list(row.get("required_by_modules"))):
            selected.append(row)
    return selected


def _permission_records(matrix_rows: list[Mapping[str, Any]], run_status: Mapping[str, Any]) -> dict[str, Any]:
    records = []
    for row in matrix_rows:
        permission = _text(row.get("report_permission"))
        if permission in VALID_PERMISSIONS:
            records.append(
                {
                    "file_id": _text(row.get("file_id")),
                    "document_role": _text(row.get("critical_doc_class")),
                    "permission": permission,
                    "blocking_fields": parse_list(row.get("critical_fields_missing")),
                    "qa_required": permission in {"scoped_claims_required", "technical_failure_only"},
                }
            )
    for row in run_status.get("report_permissions", []) or []:
        if isinstance(row, Mapping) and _text(row.get("file_id")) and not any(item["file_id"] == _text(row.get("file_id")) for item in records):
            records.append(dict(row))
    return {
        "rows": records,
        "global": _permission_for_rows(matrix_rows, default="positive_claims_only"),
    }


def _has_critical_partial(rows: list[Mapping[str, Any]]) -> bool:
    return any(
        _critical_row(row)
        and (_text(row.get("read_completeness")) in {"partial", "failed", "text_only"} or _text(row.get("page_image_status")) in {"required", "pending", "partial", "failed"})
        for row in rows
    )


def _access_image_layer(rows: list[Mapping[str, Any]]) -> str:
    if not rows:
        return "unknown"
    if any(
        _text(row.get("page_image_status")) in {"required", "pending", "partial", "failed"}
        or _text(row.get("read_completeness")) in {"partial", "failed", "text_only"}
        or _text(row.get("negative_claim_guard")).casefold() in {"true", "1", "yes"}
        for row in rows
    ):
        return "partial"
    return "complete"


def _infer_project_type(access_payload: Mapping[str, Any], revenue_payload: Mapping[str, Any], policy_payload: Mapping[str, Any], facts: list[Mapping[str, Any]]) -> str:
    text = " ".join(
        _text(value)
        for payload in [access_payload, revenue_payload, policy_payload]
        for value in (payload.values() if isinstance(payload, Mapping) else [])
    ) + " " + " ".join(_text(fact.get("value_normalized")) for fact in facts)
    if any(token in text for token in ["电网侧", "独立储能", "共享储能", "储能电站", "接入系统"]):
        return "grid_storage"
    if any(token in text for token in ["工商业光伏", "分布式光伏", "屋顶", "自发自用"]):
        return "commercial_pv"
    if any(token in text for token in ["用户侧储能", "谷充峰放", "厂区负荷"]):
        return "commercial_storage"
    if any(token in text for token in ["重卡", "充电站", "换电站"]):
        return "heavy_truck_charging"
    return "unknown"


@dataclass
class FusionContext:
    run: dict[str, Any]
    domains: dict[str, dict[str, Any]]
    read: dict[str, Any]
    evidence: EvidenceRegistry
    conflicts: list[dict[str, Any]]
    freshness: dict[str, Any]
    diagnostics: list[Diagnostic]
    qa: list[dict[str, Any]]

    @property
    def schema_version(self) -> str:
        return SCHEMA_VERSION

    @property
    def evidence_registry(self) -> EvidenceRegistry:
        return self.evidence

    @property
    def c1(self) -> dict[str, Any]:
        return self.domains.get("grid_access", {}).get("records", {}).get("c1", {})

    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]

    def domain(self, name: str) -> dict[str, Any]:
        return self.domains.get(name, _domain("missing"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "run": self.run,
            "domains": self.domains,
            "read": self.read,
            "evidence": self.evidence.as_dict(),
            "conflicts": self.conflicts,
            "freshness": self.freshness,
            "diagnostics": [item.to_dict() if isinstance(item, Diagnostic) else item for item in self.diagnostics],
        }


@dataclass
class FusionContextResult:
    context: FusionContext
    status: str
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def schema_version(self) -> str:
        return SCHEMA_VERSION

    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "context": self.context.to_dict(),
            "diagnostics": [item.to_dict() if isinstance(item, Diagnostic) else item for item in self.diagnostics],
        }


def _domain_names() -> list[str]:
    return ["project", "parties", "assets", "feasibility", "grid_access", "revenue", "operator", "credit", "policy", "risks", "qa", "module_gaps"]


__all__ = [
    "BUSINESS_INPUTS",
    "C1_COMPARISON_KEY_FIELDS",
    "Diagnostic",
    "EvidenceRecord",
    "EvidenceRegistry",
    "Fact",
    "FusionContext",
    "FusionContextResult",
    "SCHEMA_VERSION",
    "assess_c1_freshness",
    "canonicalize_refs",
    "c1_comparison_set_key",
    "hash_file",
    "hash_json",
    "has_business_inputs",
    "load_fusion_context",
    "missing_gate_inputs",
    "normalize_c1_row",
    "normalize_fact",
    "normalize_risk_row",
    "qa_generation_summary",
    "qa_package_for_matrix",
    "qa_rows_from_runtime",
    "resolve_fact_candidates",
]
