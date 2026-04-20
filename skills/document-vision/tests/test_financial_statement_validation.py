from __future__ import annotations

import sys
import unittest
from pathlib import Path


REPO_ROOT = Path("/Users/vamlevord/Developer/document-vision")
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from audit_report.validation import (  # noqa: E402
    canonicalize_label,
    compare_values,
    extract_single_column_statement_rows,
    extract_table_records,
    extract_two_up_balance_rows,
    find_statement_page,
    record_map_for_truth,
    normalize_numeric_text,
)


class FinancialStatementValidationTests(unittest.TestCase):
    def test_normalize_numeric_text_repairs_common_ocr_noise(self) -> None:
        self.assertEqual(normalize_numeric_text("34,298,757,991,44"), "34,298,757,991.44")
        self.assertEqual(normalize_numeric_text("1$,483,906,742.66"), "18,483,906,742.66")
        self.assertEqual(normalize_numeric_text("I,147,882,409.36"), "1,147,882,409.36")

    def test_canonicalize_label_maps_common_statement_variants(self) -> None:
        self.assertEqual(canonicalize_label("IS", "减：营业成本"), "二、营业成本")
        self.assertEqual(canonicalize_label("IS", "如：营业外收入"), "加：营业外收入")
        self.assertEqual(canonicalize_label("BS", "其他范动资产"), "其他流动资产")
        self.assertEqual(canonicalize_label("CFS", "经营活动现金范出小计"), "经营活动现金流出小计")

    def test_extract_single_column_statement_rows_assigns_values_to_year_headers(self) -> None:
        lines = [
            {"text": "2024年度", "x": 960.0, "y": 466.0},
            {"text": "2023年度", "x": 1140.0, "y": 466.0},
            {"text": "销售商品、提供劳务收到的现金", "x": 476.0, "y": 523.0},
            {"text": "48,491,642,757.17", "x": 933.0, "y": 524.0},
            {"text": "34,298,757,991,44", "x": 1112.0, "y": 525.0},
        ]

        records = extract_single_column_statement_rows(lines, statement_kind="CFS")

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["label"], "销售商品、提供劳务收到的现金")
        self.assertEqual(records[0]["values"], {"2024": "48,491,642,757.17", "2023": "34,298,757,991.44"})

    def test_extract_two_up_balance_rows_splits_left_and_right_records(self) -> None:
        lines = [
            {"text": "2024-12-31", "x": 543.0, "y": 491.0},
            {"text": "2023-12-31", "x": 683.0, "y": 491.0},
            {"text": "2024-12-31", "x": 1030.0, "y": 492.0},
            {"text": "2023-12-31", "x": 1169.0, "y": 492.0},
            {"text": "应收账款", "x": 356.0, "y": 646.0},
            {"text": "18,451,148,914.16", "x": 527.0, "y": 645.0},
            {"text": "1$,483,906,742.66", "x": 666.0, "y": 646.0},
            {"text": "应付账款", "x": 827.0, "y": 647.0},
            {"text": "21,582,308,011.01", "x": 1012.0, "y": 645.0},
            {"text": "24,926,723,250.17", "x": 1150.0, "y": 646.0},
        ]

        records = extract_two_up_balance_rows(lines)

        self.assertEqual(
            records,
            [
                {"label": "应收账款", "values": {"2024": "18,451,148,914.16", "2023": "18,483,906,742.66"}},
                {"label": "应付账款", "values": {"2024": "21,582,308,011.01", "2023": "24,926,723,250.17"}},
            ],
        )

    def test_find_statement_page_prefers_actual_statement_page_over_audit_narrative(self) -> None:
        bundle = {
            "pages": [
                {
                    "page_index": 1,
                    "text": "我们审计了财务报表，包括2023年度的利润表、现金流量表。",
                    "line_candidates": [{"text": "我们审计了财务报表，包括2023年度的利润表、现金流量表。"}],
                },
                {
                    "page_index": 4,
                    "text": "远景能源有限公司\n2023年度利润表\n会年企02表\n金额单位：元",
                    "line_candidates": [
                        {"text": "远景能源有限公司"},
                        {"text": "2023年度利润表"},
                        {"text": "会年企02表"},
                        {"text": "金额单位：元"},
                    ],
                },
            ]
        }

        page = find_statement_page(bundle, "利润表")

        self.assertEqual(page["page_index"], 4)

    def test_extract_two_up_balance_rows_carries_forward_split_label(self) -> None:
        lines = [
            {"text": "2023-12-31", "x": 473.0, "y": 312.0},
            {"text": "2022-12-31", "x": 670.0, "y": 312.0},
            {"text": "2023-12-31", "x": 1155.0, "y": 312.0},
            {"text": "2022-12-31", "x": 1354.0, "y": 312.0},
            {"text": "其他权益工具投", "x": 235.0, "y": 735.0},
            {"text": "324,317,591.44", "x": 520.0, "y": 760.0},
            {"text": "271,957,285.55", "x": 662.0, "y": 760.0},
        ]

        records = extract_two_up_balance_rows(lines)

        self.assertEqual(
            records,
            [
                {
                    "label": "其他权益工具投资",
                    "values": {"2022": "271,957,285.55", "2023": "324,317,591.44"},
                }
            ],
        )

    def test_record_map_for_truth_prefers_more_specific_duplicate_label_source(self) -> None:
        records = extract_table_records(
            [
                ["项目", "行", "本期发生额", "累计发生额"],
                ["管理费用", "11", "-", "0.01"],
                ["管理费用（新）", "13", "603,099,875.43", "1,936,181,112.42"],
            ],
            statement_kind="IS",
            year_labels=("2025",),
            label_col=0,
            value_cols=(3,),
        )

        mapped = record_map_for_truth(records, "IS", ["管理费用"], source_name="2025利润表")

        self.assertEqual(mapped["管理费用"]["2025"].value, "1,936,181,112.42")

    def test_compare_values_allows_sub_yuan_tolerance(self) -> None:
        self.assertEqual(compare_values("1,936,181,112.42", "1,936,181,112.43"), "exact_match")


if __name__ == "__main__":
    unittest.main()
