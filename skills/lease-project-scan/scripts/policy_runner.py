#!/usr/bin/env python3
import argparse
import csv
import json
from pathlib import Path


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in header})


def normalize_source(index: int, row: dict) -> dict:
    channels = row.get("applicable_revenue_channel") or row.get("channels") or []
    if isinstance(channels, str):
        channels = [item.strip() for item in channels.replace("，", ",").split(",") if item.strip()]
    return {
        "source_id": f"POL-{index:03d}",
        "source_title": row.get("title") or row.get("source_title") or "",
        "issuer": row.get("issuer") or row.get("发布主体") or "",
        "publish_date": row.get("date") or row.get("publish_date") or "",
        "official_url": row.get("url") or row.get("official_url") or "",
        "applicable_revenue_channel": channels,
        "summary": row.get("summary") or row.get("摘要") or "",
        "is_official": bool(row.get("official", row.get("is_official", True))),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Structure official grid-storage policy scan outputs.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--province", required=True)
    args = parser.parse_args()

    policy_dir = args.run / "modules" / "policy"
    policy_dir.mkdir(parents=True, exist_ok=True)
    payload = load_json(policy_dir / "policy_search_results.json")
    sources = [
        normalize_source(index, row)
        for index, row in enumerate(payload.get("results", []), start=1)
        if row.get("official", row.get("is_official", True))
    ]
    data = {
        "province": args.province,
        "source_count": len(sources),
        "sources": sources,
    }
    (policy_dir / "storage_policy_data.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_csv(
        policy_dir / "policy_source_index.csv",
        ["source_id", "source_title", "issuer", "publish_date", "official_url", "applicable_revenue_channel", "summary", "is_official"],
        [
            {
                **source,
                "applicable_revenue_channel": json.dumps(source["applicable_revenue_channel"], ensure_ascii=False),
            }
            for source in sources
        ],
    )
    lines = ["# Storage Policy Scan", "", "| 来源 | 发文主体 | 日期 | 收益通道 | URL |", "| :--- | :--- | :--- | :--- | :--- |"]
    for source in sources:
        lines.append(
            f"| {source['source_title']} | {source['issuer']} | {source['publish_date']} | {'、'.join(source['applicable_revenue_channel'])} | {source['official_url']} |"
        )
    (policy_dir / "storage_policy_scan.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
