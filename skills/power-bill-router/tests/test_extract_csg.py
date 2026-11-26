from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path
import tempfile
import subprocess


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "extract_csg.py"


def load_module():
    spec = importlib.util.spec_from_file_location("extract_csg", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ExtractCSGBillTest(unittest.TestCase):
    def test_iter_rendered_pages_walks_every_pdf_page(self) -> None:
        module = load_module()

        class FakeRenderedPage:
            def __init__(self, index: int) -> None:
                self.index = index

            def to_pil(self) -> str:
                return f"image-{self.index}"

        class FakePage:
            def __init__(self, index: int) -> None:
                self.index = index

            def render(self, scale: float):
                self.scale = scale
                return FakeRenderedPage(self.index)

        class FakeDocument:
            def __init__(self, path: str) -> None:
                self.path = path

            def __len__(self) -> int:
                return 3

            def __getitem__(self, index: int) -> FakePage:
                return FakePage(index)

        previous = sys.modules.get("pypdfium2")
        sys.modules["pypdfium2"] = types.SimpleNamespace(PdfDocument=FakeDocument)
        try:
            pages = list(module.iter_rendered_pages(Path("/tmp/bill.pdf"), scale=3.0))
        finally:
            if previous is None:
                del sys.modules["pypdfium2"]
            else:
                sys.modules["pypdfium2"] = previous

        self.assertEqual([("page 1", "image-0"), ("page 2", "image-1"), ("page 3", "image-2")], pages)

    def test_component_state_distinguishes_absent_and_present(self) -> None:
        module = load_module()
        lines = [
            module.OCRLine(text="电能电费（平）", x=240, y=760),
            module.OCRLine(text="0.343444", x=740, y=760),
            module.OCRLine(text="基金及附加费", x=240, y=1020),
            module.OCRLine(text="0.041825", x=740, y=1020),
        ]

        state = module.resolve_component_state(lines, "输配电费", ("输配电费（平）", "输配电费（总）"), 740)

        self.assertEqual("absent_on_page", state["state"])
        self.assertIsNone(state["value"])

    def test_raw_columns_preserve_warning_metadata_for_aggregation(self) -> None:
        module = load_module()

        self.assertIn("row_status", module.RAW_COLUMNS)
        self.assertIn("missing_fields", module.RAW_COLUMNS)
        self.assertIn("invalid_fields", module.RAW_COLUMNS)
        self.assertIn("source_page", module.RAW_COLUMNS)

    def test_partial_segment_price_reports_missing_components(self) -> None:
        module = load_module()
        components = {
            "energy": {"value": module.Decimal("0.343444"), "state": "present", "label": "电能电费（平）"},
            "transmission": {"value": None, "state": "absent_on_page", "label": "输配电费"},
            "line_loss": {"value": None, "state": "absent_on_page", "label": "上网环节线损电费"},
            "system": {"value": None, "state": "absent_on_page", "label": "系统运行费"},
            "fund": {"value": module.Decimal("0.041825"), "state": "present", "label": "基金及附加费"},
        }

        value, status, reasons = module.assemble_segment_price_with_confidence("平段", components)

        self.assertEqual("0.385269", value)
        self.assertEqual("partial", status)
        self.assertIn("未列出输配电费", reasons)
        self.assertIn("未列出上网环节线损电费", reasons)

    def test_blocked_segment_price_when_energy_missing(self) -> None:
        module = load_module()
        components = {
            "energy": {"value": None, "state": "unreadable", "label": "电能电费（平）"},
            "transmission": {"value": module.Decimal("0.105400"), "state": "present", "label": "输配电费（总）"},
            "line_loss": {"value": module.Decimal("0.018597"), "state": "present", "label": "上网环节线损电费"},
            "system": {"value": None, "state": "absent_on_page", "label": "系统运行费"},
            "fund": {"value": module.Decimal("0.041825"), "state": "present", "label": "基金及附加费"},
        }

        value, status, reasons = module.assemble_segment_price_with_confidence("平段", components)

        self.assertEqual("-", value)
        self.assertEqual("blocked", status)
        self.assertIn("OCR未读出电能电费（平）", reasons)

    def test_extracts_billed_usage_for_non_summer_bill(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="c1栋7087",
            folder_path="/tmp/c1栋7087",
            source_pdf="0946000056697087-202501-0-1762496844469.pdf",
            lines=[
                {"text": "电费分类", "x": 1188.5, "y": 1127.3},
                {"text": "计费电量", "x": 1378.1, "y": 1126.6},
                {"text": "单价（元/kWh)", "x": 1527.0, "y": 1126.6},
                {"text": "金额（元)", "x": 1679.1, "y": 1126.0},
                {"text": "尖期电能量电费", "x": 1158.7, "y": 1218.1},
                {"text": "0", "x": 1307.1, "y": 1218.7},
                {"text": "0", "x": 1458.6, "y": 1218.7},
                {"text": "峰期电能量电费", "x": 1158.1, "y": 1248.4},
                {"text": "36720", "x": 1329.9, "y": 1247.7},
                {"text": "0.718987", "x": 1494.0, "y": 1248.4},
                {"text": "平期电能量电费", "x": 1158.1, "y": 1278.6},
                {"text": "36590", "x": 1330.5, "y": 1278.6},
                {"text": "0.469926", "x": 1494.7, "y": 1278.0},
                {"text": "谷期电能量电费", "x": 1158.7, "y": 1308.9},
                {"text": "17250", "x": 1330.5, "y": 1308.3},
                {"text": "0.150376", "x": 1494.7, "y": 1308.9},
                {"text": "尖期输配电费", "x": 1147.3, "y": 1337.3},
                {"text": "0", "x": 1457.9, "y": 1338.6},
                {"text": "峰期输配电费", "x": 1145.4, "y": 1368.2},
                {"text": "0.2786", "x": 1482.0, "y": 1366.9},
                {"text": "平期输配电费", "x": 1146.1, "y": 1398.5},
                {"text": "0.1804", "x": 1483.9, "y": 1398.5},
                {"text": "谷期输配电费", "x": 1147.3, "y": 1428.7},
                {"text": "0.0567", "x": 1483.3, "y": 1428.1},
                {"text": "基金及附加费", "x": 1147.3, "y": 1518.9},
                {"text": "0.02766875", "x": 1504.8, "y": 1517.6},
                {"text": "系统运行费(尖)", "x": 1156.2, "y": 1578.8},
                {"text": "0", "x": 1458.6, "y": 1578.2},
                {"text": "系统运行费(峰)", "x": 1155.6, "y": 1609.1},
                {"text": "0.0567", "x": 1482.6, "y": 1608.5},
                {"text": "系统运行费(平)", "x": 1155.6, "y": 1639.4},
                {"text": "0.0367", "x": 1483.3, "y": 1639.4},
                {"text": "系统运行费(谷)", "x": 1154.9, "y": 1668.4},
                {"text": "0.0115", "x": 1483.9, "y": 1669.0},
                {"text": "应结电费", "x": 1160.6, "y": 2016.2},
                {"text": "Y91016.95", "x": 1364.1, "y": 2027.8},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-01", record["month"])
        self.assertEqual("91016.95", record["total_fee"])
        self.assertEqual("90560", record["total_quantity"])
        self.assertEqual("0", record["尖峰电量"])
        self.assertEqual("0", record["尖峰电价"])
        self.assertEqual("36720", record["峰段电量"])
        self.assertEqual("1.081956", record["峰段电价"])
        self.assertEqual("36590", record["平段电量"])
        self.assertEqual("0.714695", record["平段电价"])
        self.assertEqual("17250", record["谷段电量"])
        self.assertEqual("0.246245", record["谷段电价"])
        self.assertEqual("0", record["深谷电量"])
        self.assertEqual("0", record["深谷电价"])

    def test_extracts_southern_grid_pdf_page2_parenthesized_segment_labels(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="杰腾",
            folder_path="/tmp/杰腾",
            source_pdf="0304000502092099账单202510.pdf",
            lines=[
                {"text": "用电类别：大工业用电", "x": 120, "y": 120},
                {"text": "用电开始时间：20251001", "x": 360, "y": 130},
                {"text": "电量", "x": 600, "y": 300},
                {"text": "电价", "x": 760, "y": 300},
                {"text": "金额", "x": 920, "y": 300},
                {"text": "(1)电能电费(尖)", "x": 220, "y": 350},
                {"text": "3086.16", "x": 600, "y": 350},
                {"text": "0.83572300", "x": 760, "y": 350},
                {"text": "(2)电能电费(峰)", "x": 220, "y": 380},
                {"text": "23640.84", "x": 600, "y": 380},
                {"text": "0.67357400", "x": 760, "y": 380},
                {"text": "(3)电能电费(平)", "x": 220, "y": 410},
                {"text": "18385.00", "x": 600, "y": 410},
                {"text": "0.40033700", "x": 760, "y": 410},
                {"text": "(4)电能电费(谷)", "x": 220, "y": 440},
                {"text": "4029.00", "x": 600, "y": 440},
                {"text": "0.15832800", "x": 760, "y": 440},
                {"text": "(5)输配电费(尖)", "x": 220, "y": 470},
                {"text": "0.26780000", "x": 760, "y": 470},
                {"text": "(6)输配电费(峰)", "x": 220, "y": 500},
                {"text": "0.21420000", "x": 760, "y": 500},
                {"text": "(7)输配电费(平)", "x": 220, "y": 530},
                {"text": "0.12600000", "x": 760, "y": 530},
                {"text": "(8)输配电费(谷)", "x": 220, "y": 560},
                {"text": "0.04790000", "x": 760, "y": 560},
                {"text": "(9)上网环节线损电费(尖)", "x": 220, "y": 590},
                {"text": "0.03210000", "x": 760, "y": 590},
                {"text": "(10)上网环节线损电费(峰)", "x": 220, "y": 620},
                {"text": "0.02570000", "x": 760, "y": 620},
                {"text": "(11)上网环节线损电费(平)", "x": 220, "y": 650},
                {"text": "0.01510000", "x": 760, "y": 650},
                {"text": "(12)上网环节线损电费(谷)", "x": 220, "y": 680},
                {"text": "0.00570000", "x": 760, "y": 680},
                {"text": "(13)系统运行费用(尖)", "x": 220, "y": 710},
                {"text": "0.09990000", "x": 760, "y": 710},
                {"text": "(14)系统运行费用(峰)", "x": 220, "y": 740},
                {"text": "0.07990000", "x": 760, "y": 740},
                {"text": "(15)系统运行费用(平)", "x": 220, "y": 770},
                {"text": "0.04700000", "x": 760, "y": 770},
                {"text": "(16)系统运行费用(谷)", "x": 220, "y": 800},
                {"text": "0.01790000", "x": 760, "y": 800},
                {"text": "基金及附加费", "x": 220, "y": 860},
                {"text": "0.02766875", "x": 760, "y": 860},
                {"text": "应收电费合计（小写）：51976.69元", "x": 260, "y": 1040},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-10", record["month"])
        self.assertEqual("3086.16", record["尖峰电量"])
        self.assertEqual("1.263192", record["尖峰电价"])
        self.assertEqual("23640.84", record["峰段电量"])
        self.assertEqual("1.021043", record["峰段电价"])
        self.assertEqual("18385", record["平段电量"])
        self.assertEqual("0.616106", record["平段电价"])
        self.assertEqual("4029", record["谷段电量"])
        self.assertEqual("0.257497", record["谷段电价"])

    def test_extracts_summer_peak_and_peak_rows_without_merging_them(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="c1栋7087",
            folder_path="/tmp/c1栋7087",
            source_pdf="0946000056697087-202506-0-1762496842820.pdf",
            lines=[
                {"text": "电费分类", "x": 1188.5, "y": 1127.3},
                {"text": "计费电量", "x": 1378.1, "y": 1126.6},
                {"text": "单价（元/kWh)", "x": 1527.0, "y": 1126.6},
                {"text": "金额（元)", "x": 1679.1, "y": 1126.0},
                {"text": "尖期电能量电费", "x": 1158.7, "y": 1218.1},
                {"text": "12410", "x": 1330.5, "y": 1218.1},
                {"text": "0.880592", "x": 1493.4, "y": 1218.7},
                {"text": "峰期电能量电费", "x": 1158.1, "y": 1248.4},
                {"text": "81580", "x": 1329.2, "y": 1248.4},
                {"text": "0.734593", "x": 1493.4, "y": 1247.7},
                {"text": "平期电能量电费", "x": 1158.1, "y": 1278.6},
                {"text": "85150", "x": 1329.2, "y": 1278.6},
                {"text": "0.480126", "x": 1494.7, "y": 1278.6},
                {"text": "谷期电能量电费", "x": 1158.7, "y": 1308.9},
                {"text": "36880", "x": 1330.5, "y": 1308.3},
                {"text": "0.15364", "x": 1489.0, "y": 1308.9},
                {"text": "尖期输配电费", "x": 1147.3, "y": 1337.3},
                {"text": "0.3407", "x": 1482.6, "y": 1338.6},
                {"text": "峰期输配电费", "x": 1145.4, "y": 1368.2},
                {"text": "0.2710", "x": 1483.9, "y": 1368.8},
                {"text": "平期输配电费", "x": 1146.7, "y": 1398.5},
                {"text": "0.1780", "x": 1483.9, "y": 1398.5},
                {"text": "谷期输配电费", "x": 1147.3, "y": 1428.7},
                {"text": "0.0567", "x": 1483.9, "y": 1428.1},
                {"text": "基金及附加费", "x": 1147.3, "y": 1518.9},
                {"text": "0.02766875", "x": 1504.8, "y": 1517.6},
                {"text": "系统运行费(尖)", "x": 1156.2, "y": 1578.8},
                {"text": "0.0443", "x": 1483.9, "y": 1578.8},
                {"text": "系统运行费(峰)", "x": 1155.6, "y": 1609.1},
                {"text": "0.0354", "x": 1483.9, "y": 1608.5},
                {"text": "系统运行费(平)", "x": 1155.6, "y": 1639.4},
                {"text": "0.0229", "x": 1483.3, "y": 1638.7},
                {"text": "系统运行费(谷)", "x": 1154.9, "y": 1668.4},
                {"text": "0.0072", "x": 1483.9, "y": 1669.0},
                {"text": "应结电费", "x": 1160.6, "y": 2016.2},
                {"text": "Y197008.49", "x": 1369.8, "y": 2027.8},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("216020", record["total_quantity"])
        self.assertEqual("12410", record["尖峰电量"])
        self.assertEqual("1.293261", record["尖峰电价"])
        self.assertEqual("81580", record["峰段电量"])
        self.assertEqual("1.068662", record["峰段电价"])
        self.assertEqual("0", record["深谷电量"])
        self.assertEqual("0", record["深谷电价"])

    def test_extracts_independent_deep_valley_rows(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="c1栋7087",
            folder_path="/tmp/c1栋7087",
            source_pdf="0946000056697087-202507-0-1762496842820.pdf",
            lines=[
                {"text": "电费分类", "x": 1188.5, "y": 1127.3},
                {"text": "计费电量", "x": 1378.1, "y": 1126.6},
                {"text": "单价（元/kWh)", "x": 1527.0, "y": 1126.6},
                {"text": "金额（元)", "x": 1679.1, "y": 1126.0},
                {"text": "尖期电能量电费", "x": 1158.7, "y": 1218.1},
                {"text": "0", "x": 1307.1, "y": 1218.7},
                {"text": "0", "x": 1458.6, "y": 1218.7},
                {"text": "峰期电能量电费", "x": 1158.1, "y": 1248.4},
                {"text": "100", "x": 1329.9, "y": 1247.7},
                {"text": "0.6", "x": 1494.0, "y": 1248.4},
                {"text": "平期电能量电费", "x": 1158.1, "y": 1278.6},
                {"text": "200", "x": 1330.5, "y": 1278.6},
                {"text": "0.4", "x": 1494.7, "y": 1278.0},
                {"text": "谷期电能量电费", "x": 1158.7, "y": 1308.9},
                {"text": "300", "x": 1330.5, "y": 1308.3},
                {"text": "0.2", "x": 1494.7, "y": 1308.9},
                {"text": "深期电能量电费", "x": 1158.7, "y": 1338.9},
                {"text": "400", "x": 1330.5, "y": 1338.3},
                {"text": "0.1", "x": 1494.7, "y": 1338.9},
                {"text": "峰期输配电费", "x": 1145.4, "y": 1368.2},
                {"text": "0.1", "x": 1482.0, "y": 1366.9},
                {"text": "平期输配电费", "x": 1146.1, "y": 1398.5},
                {"text": "0.05", "x": 1483.9, "y": 1398.5},
                {"text": "谷期输配电费", "x": 1147.3, "y": 1428.7},
                {"text": "0.02", "x": 1483.3, "y": 1428.1},
                {"text": "深期输配电费", "x": 1147.3, "y": 1458.7},
                {"text": "0.01", "x": 1483.3, "y": 1458.1},
                {"text": "深期线损电费", "x": 1147.3, "y": 1488.7},
                {"text": "0.005", "x": 1483.3, "y": 1488.1},
                {"text": "基金及附加费", "x": 1147.3, "y": 1518.9},
                {"text": "0.01", "x": 1504.8, "y": 1517.6},
                {"text": "系统运行费(峰)", "x": 1155.6, "y": 1609.1},
                {"text": "0.02", "x": 1482.6, "y": 1608.5},
                {"text": "系统运行费(平)", "x": 1155.6, "y": 1639.4},
                {"text": "0.015", "x": 1483.3, "y": 1639.4},
                {"text": "系统运行费(谷)", "x": 1154.9, "y": 1668.4},
                {"text": "0.01", "x": 1483.9, "y": 1669.0},
                {"text": "系统运行费(深)", "x": 1154.9, "y": 1698.4},
                {"text": "0.005", "x": 1483.9, "y": 1699.0},
                {"text": "应结电费", "x": 1160.6, "y": 2016.2},
                {"text": "Y321.5", "x": 1364.1, "y": 2027.8},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-07", record["month"])
        self.assertEqual("1000", record["total_quantity"])
        self.assertEqual("300", record["谷段电量"])
        self.assertEqual("0.24", record["谷段电价"])
        self.assertEqual("400", record["深谷电量"])
        self.assertEqual("0.13", record["深谷电价"])

    def test_summary_bill_is_skipped(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="丰泽7075",
            folder_path="/tmp/丰泽7075",
            source_pdf="0946000056697075-202507-0-1762497258802.pdf",
            lines=[
                {"text": "电费分类", "x": 1188.5, "y": 1127.3},
                {"text": "计费电量", "x": 1377.4, "y": 1127.3},
                {"text": "单价（元/kWh)", "x": 1527.0, "y": 1127.3},
                {"text": "金额（元)", "x": 1679.8, "y": 1126.0},
                {"text": "以上小计", "x": 1122.0, "y": 1218.7},
                {"text": "549712", "x": 1335.6, "y": 1218.1},
                {"text": "445491.57", "x": 1651.3, "y": 1218.1},
                {"text": "应结电费", "x": 1160.6, "y": 2016.2},
                {"text": "Y445491.57", "x": 1369.2, "y": 2027.8},
            ],
        )

        self.assertIsNone(record)
        self.assertEqual("总账单/附页汇总单", reason)

    def test_zero_total_fee_detail_bill_is_not_skipped(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="丰润楼电费账单7099",
            folder_path="/tmp/丰润楼电费账单7099",
            source_pdf="0946000056697099-202501-1-1762496242343.pdf",
            lines=[
                {"text": "电费分类", "x": 1188.5, "y": 1127.3},
                {"text": "计费电量", "x": 1378.1, "y": 1126.6},
                {"text": "单价（元/kWh)", "x": 1527.0, "y": 1126.6},
                {"text": "金额（元)", "x": 1679.1, "y": 1126.0},
                {"text": "尖期电能量电费", "x": 1159.4, "y": 1217.4},
                {"text": "0", "x": 1307.7, "y": 1218.7},
                {"text": "0", "x": 1458.6, "y": 1218.7},
                {"text": "峰期电能量电费", "x": 1158.7, "y": 1248.4},
                {"text": "0", "x": 1307.1, "y": 1248.4},
                {"text": "0", "x": 1457.9, "y": 1248.4},
                {"text": "平期电能量电费", "x": 1158.7, "y": 1278.6},
                {"text": "0", "x": 1306.4, "y": 1278.0},
                {"text": "0", "x": 1458.6, "y": 1278.6},
                {"text": "谷期电能量电费", "x": 1158.7, "y": 1308.9},
                {"text": "0", "x": 1307.1, "y": 1308.3},
                {"text": "0", "x": 1457.9, "y": 1308.3},
                {"text": "基金及附加费", "x": 1147.3, "y": 1518.9},
                {"text": "0.02766875", "x": 1505.5, "y": 1517.0},
                {"text": "以上小计", "x": 1122.6, "y": 1549.2},
                {"text": "应结电费", "x": 1160.6, "y": 2016.2},
                {"text": "Y0", "x": 1329.2, "y": 2027.2},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("0", record["total_fee"])
        self.assertEqual("0", record["total_quantity"])
        self.assertEqual("0", record["尖峰电量"])
        self.assertEqual("0", record["峰段电量"])
        self.assertEqual("0", record["平段电量"])

    def test_ignores_header_user_totals_and_uses_notice_page_totals(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="监管区",
            folder_path="/tmp/监管区",
            source_pdf="监管区-202503-工业.jpg",
            lines=[
                {"text": "电量合计：526960.00千瓦时", "x": 260, "y": 120},
                {"text": "电费合计：399245.14元", "x": 260, "y": 150},
                {"text": "电费信息", "x": 100, "y": 600},
                {"text": "计费电量", "x": 620, "y": 640},
                {"text": "单价（元/kWh)", "x": 780, "y": 640},
                {"text": "金额（元)", "x": 930, "y": 640},
                {"text": "电能电费（尖峰）", "x": 240, "y": 680},
                {"text": "0.00", "x": 620, "y": 680},
                {"text": "0", "x": 780, "y": 680},
                {"text": "电能电费（峰）", "x": 240, "y": 720},
                {"text": "41832.00", "x": 620, "y": 720},
                {"text": "0.594350", "x": 780, "y": 720},
                {"text": "电能电费（平）", "x": 240, "y": 760},
                {"text": "47656.00", "x": 620, "y": 760},
                {"text": "0.384000", "x": 780, "y": 760},
                {"text": "电能电费（谷）", "x": 240, "y": 800},
                {"text": "39424.00", "x": 620, "y": 800},
                {"text": "0.173650", "x": 780, "y": 800},
                {"text": "输配电费（峰）", "x": 240, "y": 840},
                {"text": "0.105400", "x": 780, "y": 840},
                {"text": "上网环节线损电费（峰）", "x": 240, "y": 880},
                {"text": "0.018068", "x": 780, "y": 880},
                {"text": "基金及附加费单价", "x": 240, "y": 920},
                {"text": "0.041825", "x": 780, "y": 920},
                {"text": "计量点电费小计（小写）：116832.37元", "x": 260, "y": 1100},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("116832.37", record["total_fee"])
        self.assertEqual("128912", record["total_quantity"])
        self.assertEqual("41832", record["峰段电量"])
        self.assertEqual("47656", record["平段电量"])
        self.assertEqual("39424", record["谷段电量"])

    def test_skips_residential_notice_pages(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="居民页",
            folder_path="/tmp/居民页",
            source_pdf="resident-202501.jpg",
            lines=[
                {"text": "用电类别：居民合表", "x": 240, "y": 240},
                {"text": "电费信息", "x": 100, "y": 600},
                {"text": "计费电量", "x": 620, "y": 640},
                {"text": "单价（元/kWh)", "x": 780, "y": 640},
                {"text": "金额（元)", "x": 930, "y": 640},
                {"text": "峰期电能量电费", "x": 240, "y": 720},
                {"text": "100.00", "x": 620, "y": 720},
                {"text": "0.500000", "x": 780, "y": 720},
                {"text": "计量点电费小计（小写）：50.00元", "x": 260, "y": 1100},
            ],
        )

        self.assertIsNone(record)
        self.assertEqual("居民类账单", reason)

    def test_non_residential_pages_are_not_misclassified_as_residential(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="非居民页",
            folder_path="/tmp/非居民页",
            source_pdf="non-resident-202501.jpg",
            lines=[
                {"text": "用电类别：非居民", "x": 240, "y": 240},
                {"text": "电费信息", "x": 100, "y": 600},
                {"text": "计费电量", "x": 620, "y": 640},
                {"text": "单价（元/kWh)", "x": 780, "y": 640},
                {"text": "金额（元)", "x": 930, "y": 640},
                {"text": "电能电费（尖峰）", "x": 240, "y": 680},
                {"text": "0.00", "x": 620, "y": 680},
                {"text": "0", "x": 780, "y": 680},
                {"text": "电能电费（峰）", "x": 240, "y": 720},
                {"text": "100.00", "x": 620, "y": 720},
                {"text": "0.500000", "x": 780, "y": 720},
                {"text": "电能电费（平）", "x": 240, "y": 760},
                {"text": "200.00", "x": 620, "y": 760},
                {"text": "0.400000", "x": 780, "y": 760},
                {"text": "电能电费（谷）", "x": 240, "y": 800},
                {"text": "300.00", "x": 620, "y": 800},
                {"text": "0.200000", "x": 780, "y": 800},
                {"text": "基金及附加费", "x": 240, "y": 920},
                {"text": "0.010000", "x": 780, "y": 920},
                {"text": "计量点电费小计（小写）：130.00元", "x": 260, "y": 1100},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("600", record["total_quantity"])

    def test_skips_notice_pages_when_quality_is_too_low(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="低质量页",
            folder_path="/tmp/低质量页",
            source_pdf="low-quality-202501.jpg",
            lines=[
                {"text": "电费信息", "x": 100, "y": 600},
                {"text": "计费电量", "x": 620, "y": 640},
                {"text": "单价（元/kWh)", "x": 780, "y": 640},
                {"text": "金额（元)", "x": 930, "y": 640},
                {"text": "峰期电能量电费", "x": 240, "y": 720},
                {"text": "0.500000", "x": 780, "y": 720},
            ],
        )

        self.assertIsNone(record)
        self.assertEqual("缺失应结电费", reason)

    def test_month_can_be_inferred_from_notice_filename(self) -> None:
        module = load_module()
        self.assertEqual("2025-03", module.month_from_source_pdf("监管区2025-03 工业.jpg"))
        self.assertEqual("2025-01", module.month_from_source_pdf("202501.jpg"))
        self.assertEqual("2025-01", module.month_from_source_pdf("2025-1-1.jpg"))

    def test_main_loop_skips_unreadable_image_files_without_aborting_batch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bills"
            root.mkdir(parents=True)
            (root / "202501.jpg").write_bytes(b"fake-image")

            manifest = Path(tmp) / "manifest.csv"
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            manifest.write_text(
                "folder_name,folder_path,pdf_count,input_kind\n"
                f"sample,{root},1,directory\n",
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--manifest",
                    str(manifest),
                    "--raw-output",
                    str(raw),
                    "--skipped-output",
                    str(skipped),
                ],
                capture_output=True,
                text=True,
            )

            with skipped.open(newline="", encoding="utf-8") as handle:
                skipped_rows = list(__import__("csv").DictReader(handle))

        self.assertEqual(0, result.returncode)
        self.assertEqual(1, len(skipped_rows))
        self.assertEqual("202501.jpg", skipped_rows[0]["source_pdf"])
        self.assertIn("OCR渲染失败", skipped_rows[0]["reason"])

    def test_total_only_notice_page_produces_total_only_record_with_blank_period_columns(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="贵阳总量页",
            folder_path="/tmp/贵阳总量页",
            source_pdf="贵阳轨道交通三号线1月电费单(新添寨).pdf",
            lines=[
                {"text": "用电开始时间：20250101", "x": 120, "y": 120},
                {"text": "用电结束时间：20250131", "x": 360, "y": 120},
                {"text": "电费信息", "x": 100, "y": 600},
                {"text": "计费电量", "x": 620, "y": 640},
                {"text": "单价（元/kWh)", "x": 780, "y": 640},
                {"text": "金额（元)", "x": 930, "y": 640},
                {"text": "电能电费（总）", "x": 240, "y": 720},
                {"text": "2000.00", "x": 620, "y": 720},
                {"text": "0.500000", "x": 780, "y": 720},
                {"text": "输配电费（总）", "x": 240, "y": 760},
                {"text": "2000.00", "x": 620, "y": 760},
                {"text": "0.100000", "x": 780, "y": 760},
                {"text": "计量点电费小计（小写）：1200.00元", "x": 260, "y": 1100},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-01", record["month"])
        self.assertEqual("1200", record["total_fee"])
        self.assertEqual("2000", record["total_quantity"])
        self.assertEqual("-", record["尖峰电量"])
        self.assertEqual("-", record["尖峰电价"])
        self.assertEqual("-", record["峰段电量"])
        self.assertEqual("-", record["峰段电价"])
        self.assertEqual("-", record["平段电量"])
        self.assertEqual("-", record["平段电价"])
        self.assertEqual("-", record["谷段电量"])
        self.assertEqual("-", record["谷段电价"])
        self.assertEqual("-", record["深谷电量"])
        self.assertEqual("-", record["深谷电价"])

    def test_trailing_page_is_skipped_without_creating_a_bill_record(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="7月工业用电清单",
            folder_path="/tmp/7月工业用电清单",
            source_pdf="7月工业用电清单.pdf",
            lines=[
                {"text": "应收电费合计（小写）：454720.99元", "x": 860, "y": 80},
                {"text": "平均电价：0.77262152元/千瓦时", "x": 120, "y": 120},
                {"text": "用电状况", "x": 90, "y": 220},
                {"text": "信息公告", "x": 680, "y": 220},
                {"text": "第1页(共2页)", "x": 520, "y": 1460},
            ],
        )

        self.assertIsNone(record)
        self.assertEqual("尾页/附页补充信息", reason)

    def test_guangxi_may_total_only_page_keeps_total_semantics(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="监管区",
            folder_path="/tmp/监管区",
            source_pdf="监管区2025-05 工业.jpg",
            lines=[
                {"text": "用电开始时间：20250501", "x": 100, "y": 90},
                {"text": "用电结束时间：20250531", "x": 320, "y": 90},
                {"text": "电费信息", "x": 100, "y": 600},
                {"text": "计费电量", "x": 620, "y": 640},
                {"text": "单价（元/kWh)", "x": 780, "y": 640},
                {"text": "金额（元)", "x": 930, "y": 640},
                {"text": "电能电费（总）", "x": 240, "y": 720},
                {"text": "78792.00", "x": 620, "y": 720},
                {"text": "0.594350", "x": 780, "y": 720},
                {"text": "输配电费（总）", "x": 240, "y": 760},
                {"text": "78792.00", "x": 620, "y": 760},
                {"text": "0.105400", "x": 780, "y": 760},
                {"text": "计量点电费小计（小写）：108191.46元", "x": 260, "y": 1120},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-05", record["month"])
        self.assertEqual("108191.46", record["total_fee"])
        self.assertEqual("78792", record["total_quantity"])
        self.assertEqual("-", record["尖峰电量"])
        self.assertEqual("-", record["峰段电量"])
        self.assertEqual("-", record["平段电量"])
        self.assertEqual("-", record["谷段电量"])
        self.assertEqual("-", record["深谷电量"])

    def test_guangxi_detail_page_with_status_and_announcement_is_not_misclassified_as_trailing(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="监管区",
            folder_path="/tmp/监管区",
            source_pdf="监管区2025-03 工业.jpg",
            lines=[
                {"text": "用电开始时间：20250301", "x": 120, "y": 90},
                {"text": "用电结束时间：20250331", "x": 360, "y": 112},
                {"text": "计量点电费信息", "x": 180, "y": 585},
                {"text": "计量点编号：1111111111556185", "x": 910, "y": 585},
                {"text": "计费电量", "x": 560, "y": 626},
                {"text": "电价（元/千瓦时）", "x": 740, "y": 626},
                {"text": "金额（元）", "x": 935, "y": 626},
                {"text": "电能电费（尖峰）", "x": 240, "y": 680},
                {"text": "0.00", "x": 560, "y": 680},
                {"text": "0", "x": 740, "y": 680},
                {"text": "电能电费（峰）", "x": 240, "y": 720},
                {"text": "41832.00", "x": 560, "y": 720},
                {"text": "0.594350", "x": 740, "y": 720},
                {"text": "电能电费（平）", "x": 240, "y": 760},
                {"text": "47656.00", "x": 560, "y": 760},
                {"text": "0.384000", "x": 740, "y": 760},
                {"text": "电能电费（谷）", "x": 240, "y": 800},
                {"text": "39424.00", "x": 560, "y": 800},
                {"text": "0.173650", "x": 740, "y": 800},
                {"text": "输配电费（总）", "x": 240, "y": 840},
                {"text": "128912.00", "x": 560, "y": 840},
                {"text": "0.105400", "x": 740, "y": 840},
                {"text": "上网环节线损电费", "x": 240, "y": 880},
                {"text": "128912.00", "x": 560, "y": 880},
                {"text": "0.018068", "x": 740, "y": 880},
                {"text": "基金及附加费", "x": 240, "y": 1020},
                {"text": "128912.00", "x": 560, "y": 1020},
                {"text": "0.041825", "x": 740, "y": 1020},
                {"text": "计量点电费小计（小写）：116832.37元", "x": 260, "y": 1210},
                {"text": "用电状况", "x": 120, "y": 1280},
                {"text": "信息公告", "x": 650, "y": 1280},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-03", record["month"])
        self.assertEqual("116832.37", record["total_fee"])
        self.assertEqual("128912", record["total_quantity"])

    def test_guangxi_detail_page_accepts_real_ocr_header_aliases(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="监管区",
            folder_path="/tmp/监管区",
            source_pdf="监管区2025-03 工业.jpg",
            lines=[
                {"text": "用电开始时间：20250301", "x": 120, "y": 90},
                {"text": "用电结束时间：20250331", "x": 360, "y": 112},
                {"text": "计量点电费信息", "x": 180, "y": 585},
                {"text": "电量（千瓦时）", "x": 560, "y": 626},
                {"text": "电价（元/千瓦时）", "x": 740, "y": 626},
                {"text": "金额（元）", "x": 935, "y": 626},
                {"text": "(1)电能电费(尖峰）", "x": 240, "y": 680},
                {"text": "0.00", "x": 560, "y": 680},
                {"text": "0", "x": 740, "y": 680},
                {"text": "(2)电能电费(峰)", "x": 240, "y": 720},
                {"text": "41832.00", "x": 560, "y": 720},
                {"text": "0.594350", "x": 740, "y": 720},
                {"text": "(3)电能电费(平)", "x": 240, "y": 760},
                {"text": "47656.00", "x": 560, "y": 760},
                {"text": "0.384000", "x": 740, "y": 760},
                {"text": "(4)电能电费（谷）", "x": 240, "y": 800},
                {"text": "39424.00", "x": 560, "y": 800},
                {"text": "0.173650", "x": 740, "y": 800},
                {"text": "（5）输配电费（总）", "x": 240, "y": 840},
                {"text": "128912.00", "x": 560, "y": 840},
                {"text": "0.105400", "x": 740, "y": 840},
                {"text": "(6)上网环节线损电费", "x": 240, "y": 880},
                {"text": "128912.00", "x": 560, "y": 880},
                {"text": "0.018068", "x": 740, "y": 880},
                {"text": "(13)基金及附加费", "x": 240, "y": 1020},
                {"text": "128912.00", "x": 560, "y": 1020},
                {"text": "0.041825", "x": 740, "y": 1020},
                {"text": "计量点电费小计（小写）：116832.37元", "x": 260, "y": 1210},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-03", record["month"])
        self.assertEqual("116832.37", record["total_fee"])
        self.assertEqual("128912", record["total_quantity"])
        self.assertEqual("41832", record["峰段电量"])
        self.assertEqual("47656", record["平段电量"])
        self.assertEqual("39424", record["谷段电量"])
        self.assertNotEqual("", record["峰段电价"])
        self.assertNotEqual("", record["平段电价"])
        self.assertNotEqual("", record["谷段电价"])

    def test_total_form_components_are_applied_to_every_segment_price(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="监管区",
            folder_path="/tmp/监管区",
            source_pdf="监管区2025-10 工业1.jpg",
            lines=[
                {"text": "用电开始时间：20251001", "x": 120, "y": 90},
                {"text": "用电结束时间：20251031", "x": 360, "y": 112},
                {"text": "计量点电费信息", "x": 180, "y": 585},
                {"text": "电量（千瓦时）", "x": 560, "y": 626},
                {"text": "电价（元/千瓦时）", "x": 740, "y": 626},
                {"text": "金额（元）", "x": 935, "y": 626},
                {"text": "(2)电能电费(峰)", "x": 240, "y": 720},
                {"text": "36904.00", "x": 560, "y": 720},
                {"text": "0.448394", "x": 740, "y": 720},
                {"text": "(3)电能电费(平)", "x": 240, "y": 760},
                {"text": "43400.00", "x": 560, "y": 760},
                {"text": "0.343444", "x": 740, "y": 760},
                {"text": "(4)电能电费(谷)", "x": 240, "y": 800},
                {"text": "36680.00", "x": 560, "y": 800},
                {"text": "0.133094", "x": 740, "y": 800},
                {"text": "（5）输配电费（总）", "x": 240, "y": 840},
                {"text": "116984.00", "x": 560, "y": 840},
                {"text": "0.105400", "x": 740, "y": 840},
                {"text": "(6)上网环节线损电费", "x": 240, "y": 880},
                {"text": "116984.00", "x": 560, "y": 880},
                {"text": "0.018597", "x": 740, "y": 880},
                {"text": "(13)基金及附加费", "x": 240, "y": 1020},
                {"text": "116984.00", "x": 560, "y": 1020},
                {"text": "0.041825", "x": 740, "y": 1020},
                {"text": "计量点电费小计（小写）：104298.40元", "x": 260, "y": 1210},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("0.614216", record["峰段电价"])
        self.assertEqual("0.509266", record["平段电价"])
        self.assertEqual("0.298916", record["谷段电价"])

    def test_implausible_total_fee_is_rejected_instead_of_emitted(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="监管区",
            folder_path="/tmp/监管区",
            source_pdf="监管区2025-10 工业.jpg",
            lines=[
                {"text": "用电开始时间：20251001", "x": 120, "y": 90},
                {"text": "用电结束时间：20251031", "x": 360, "y": 112},
                {"text": "计量点电费信息", "x": 180, "y": 585},
                {"text": "电量（千瓦时）", "x": 560, "y": 626},
                {"text": "电价（元/千瓦时）", "x": 740, "y": 626},
                {"text": "金额（元）", "x": 935, "y": 626},
                {"text": "(2)电能电费(峰)", "x": 240, "y": 720},
                {"text": "28840.00", "x": 560, "y": 720},
                {"text": "0.448394", "x": 740, "y": 720},
                {"text": "(3)电能电费(平)", "x": 240, "y": 760},
                {"text": "51576.00", "x": 560, "y": 760},
                {"text": "0.343444", "x": 740, "y": 760},
                {"text": "(4)电能电费（谷）", "x": 240, "y": 800},
                {"text": "10920.00", "x": 560, "y": 800},
                {"text": "0.133094", "x": 740, "y": 800},
                {"text": "（5）输配电费（总）", "x": 240, "y": 840},
                {"text": "91336.00", "x": 560, "y": 840},
                {"text": "0.105400", "x": 740, "y": 840},
                {"text": "(6)上网环节线损电费", "x": 240, "y": 880},
                {"text": "91336.00", "x": 560, "y": 880},
                {"text": "0.018597", "x": 740, "y": 880},
                {"text": "(13)基金及附加费", "x": 240, "y": 1020},
                {"text": "91336.00", "x": 560, "y": 1020},
                {"text": "0.041825", "x": 740, "y": 1020},
                {"text": "计量点电费小计（小写）：3元", "x": 260, "y": 1210},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("-", record["total_fee"])
        self.assertEqual("blocked", record["total_fee_status"])
        self.assertIn("总电费与分项金额严重不符", record["invalid_fields"])

    def test_parse_payable_total_ignores_formula_explanation_lines(self) -> None:
        module = load_module()
        value = module.parse_payable_total(
            [
                module.OCRLine(text="计量点电费信息", x=180, y=585),
                module.OCRLine(text="金额（元）", x=961, y=605.5),
                module.OCRLine(text="金额（元）", x=961, y=1051.5),
                module.OCRLine(text="金额（元）", x=959.5, y=1115.0),
                module.OCRLine(text="3650.90", x=287.5, y=1211.0),
                module.OCRLine(text="1032.92", x=961.5, y=1211.0),
                module.OCRLine(
                    text="3、计量点电费小计=（1)+(2)+(3)+（4+(5)+（6)+（7）+(8)+(9)+（10)+（11)+（12)+（13)+（14)+（15)+",
                    x=771.0,
                    y=1338.0,
                ),
                module.OCRLine(text="口计量点电费小计（小写）：114383.33元", x=525.0, y=1251.0),
            ]
        )

        self.assertEqual(module.Decimal("114383.33"), value)

    def test_parse_payable_total_can_use_amount_band_second_pass_when_full_page_misses(self) -> None:
        module = load_module()
        base_lines = [
            module.OCRLine(text="计量点电费信息", x=180, y=585),
            module.OCRLine(text="金额（元）", x=961, y=605.5),
            module.OCRLine(text="金额（元）", x=961, y=1051.5),
            module.OCRLine(text="金额（元）", x=959.5, y=1115.0),
            module.OCRLine(text="3650.90", x=287.5, y=1211.0),
            module.OCRLine(text="1032.92", x=961.5, y=1211.0),
            module.OCRLine(
                text="3、计量点电费小计=（1)+(2)+(3)+（4+(5)+（6)+（7）+(8)+(9)+（10)+（11)+（12)+（13)+（14)+（15)+",
                x=771.0,
                y=1338.0,
            ),
        ]
        amount_band_lines = [
            module.OCRLine(text="十（小写）：114383.33元口口口", x=403.4, y=660.0),
            module.OCRLine(text="口口口计量点电费小计（大写）：壹拾壹万肆仟叁佰捌拾叁圆叁角叁分", x=2488.3, y=659.1),
        ]

        value = module.parse_payable_total(base_lines, amount_band_lines=amount_band_lines)

        self.assertEqual(module.Decimal("114383.33"), value)

    def test_extract_bill_record_uses_amount_band_fallback_for_payable_total(self) -> None:
        module = load_module()
        original_parse = module.parse_payable_total
        original_extract_band = getattr(module, "extract_amount_band_lines")

        def fake_parse(lines, *, amount_band_lines=None):
            if amount_band_lines is None:
                return None
            return module.Decimal("114383.33")

        def fake_extract_band(lines):
            return [
                module.OCRLine(text="十（小写）：114383.33元口口口", x=403.4, y=660.0),
                module.OCRLine(text="口口口计量点电费小计（大写）：壹拾壹万肆仟叁佰捌拾叁圆叁角叁分", x=2488.3, y=659.1),
            ]

        module.parse_payable_total = fake_parse
        module.extract_amount_band_lines = fake_extract_band
        try:
            record, reason = module.extract_bill_record(
                folder_name="监管区",
                folder_path="/tmp/监管区",
                source_pdf="监管区2025-10 工业.jpg",
                lines=[
                    {"text": "用电开始时间：20251001", "x": 120, "y": 90},
                    {"text": "用电结束时间：20251031", "x": 360, "y": 112},
                    {"text": "计量点电费信息", "x": 180, "y": 585},
                    {"text": "电量（千瓦时）", "x": 560, "y": 626},
                    {"text": "电价（元/千瓦时）", "x": 740, "y": 626},
                    {"text": "金额（元）", "x": 935, "y": 626},
                    {"text": "(2)电能电费(峰)", "x": 240, "y": 720},
                    {"text": "28840.00", "x": 560, "y": 720},
                    {"text": "0.448394", "x": 740, "y": 720},
                    {"text": "(3)电能电费(平)", "x": 240, "y": 760},
                    {"text": "51576.00", "x": 560, "y": 760},
                    {"text": "0.343444", "x": 740, "y": 760},
                    {"text": "(4)电能电费（谷）", "x": 240, "y": 800},
                    {"text": "10920.00", "x": 560, "y": 800},
                    {"text": "0.133094", "x": 740, "y": 800},
                    {"text": "（5）输配电费（总）", "x": 240, "y": 840},
                    {"text": "91336.00", "x": 560, "y": 840},
                    {"text": "0.105400", "x": 740, "y": 840},
                    {"text": "(6)上网环节线损电费", "x": 240, "y": 880},
                    {"text": "91336.00", "x": 560, "y": 880},
                    {"text": "0.018597", "x": 740, "y": 880},
                    {"text": "(13)基金及附加费", "x": 240, "y": 1020},
                    {"text": "91336.00", "x": 560, "y": 1020},
                    {"text": "0.041825", "x": 740, "y": 1020},
                    {"text": "金额（元）", "x": 961, "y": 1115.0},
                    {"text": "1032.92", "x": 961.5, "y": 1211.0},
                    {"text": "用电状况栏ElectricityConsumptionStatus", "x": 170.0, "y": 1278.0},
                    {"text": "信息公告栏ServiceInformationAnnouncement", "x": 681.5, "y": 1277.5},
                    {"text": "3、计量点电费小计=（1)+(2)+(3)+（4+(5)+（6)+（7）+(8)+(9)+（10)+（11)+（12)+（13)+（14)+（15)+", "x": 771.0, "y": 1338.0},
                ],
            )
        finally:
            module.parse_payable_total = original_parse
            module.extract_amount_band_lines = original_extract_band

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("114383.33", record["total_fee"])

    def test_partial_real_bill_page_is_emitted_not_skipped(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="警体馆",
            folder_path="/tmp/警体馆",
            source_pdf="202501.jpg",
            lines=[
                {"text": "用电开始时间：20250101", "x": 120, "y": 90},
                {"text": "用电结束时间：20250131", "x": 360, "y": 112},
                {"text": "计量点电费信息", "x": 180, "y": 585},
                {"text": "计量点电费小计（小写）：44197.14元", "x": 260, "y": 1210},
                {"text": "电能电费（总）", "x": 240, "y": 720},
                {"text": "62970.00", "x": 560, "y": 720},
                {"text": "0.500000", "x": 740, "y": 720},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-01", record["month"])
        self.assertEqual("44197.14", record["total_fee"])
        self.assertEqual("-", record["平段电量"])
        self.assertEqual("-", record["平段电价"])
        self.assertEqual("partial", record["row_status"])

    def test_detail_branch_preserves_row_and_marks_partial_fields(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="detail-partial",
            folder_path="/tmp/detail-partial",
            source_pdf="detail-partial.jpg",
            lines=[
                {"text": "用电开始时间：20250501", "x": 120, "y": 90},
                {"text": "用电结束时间：20250531", "x": 360, "y": 112},
                {"text": "计量点电费信息", "x": 180, "y": 585},
                {"text": "计费电量", "x": 560, "y": 626},
                {"text": "电价（元/千瓦时）", "x": 740, "y": 626},
                {"text": "金额（元）", "x": 935, "y": 626},
                {"text": "(2)电能电费(峰)", "x": 240, "y": 720},
                {"text": "36904.00", "x": 560, "y": 720},
                {"text": "0.448394", "x": 740, "y": 720},
                {"text": "(3)电能电费(平)", "x": 240, "y": 760},
                {"text": "43400.00", "x": 560, "y": 760},
                {"text": "0.343444", "x": 740, "y": 760},
                {"text": "(4)电能电费（谷）", "x": 240, "y": 800},
                {"text": "36680.00", "x": 560, "y": 800},
                {"text": "0.133094", "x": 740, "y": 800},
                {"text": "(13)基金及附加费", "x": 240, "y": 1020},
                {"text": "116984.00", "x": 560, "y": 1020},
                {"text": "0.041825", "x": 740, "y": 1020},
                {"text": "计量点电费小计（小写）：104298.40元", "x": 260, "y": 1210},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("partial", record["row_status"])
        self.assertEqual("104298.4", record["total_fee"])
        self.assertEqual("116984", record["total_quantity"])
        self.assertEqual("36904", record["峰段电量"])
        self.assertEqual("partial", record["峰段电价_status"])
        self.assertEqual("0.490219", record["峰段电价"])
        self.assertIn("峰段电价", record["missing_fields"])
        self.assertIn("未列出输配电费", record["invalid_fields"])

    def test_detail_branch_keeps_row_when_payable_total_is_missing(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="detail-missing-total",
            folder_path="/tmp/detail-missing-total",
            source_pdf="0304000502092099账单202510.pdf",
            lines=[
                {"text": "用电开始时间：20251001", "x": 120, "y": 90},
                {"text": "用电结束时间：20251031", "x": 360, "y": 112},
                {"text": "用电类别：", "x": 80, "y": 160},
                {"text": "大工业用电", "x": 260, "y": 160},
                {"text": "计量点电费信息", "x": 180, "y": 585},
                {"text": "计费电量", "x": 560, "y": 626},
                {"text": "电价（元/千瓦时）", "x": 740, "y": 626},
                {"text": "金额（元）", "x": 935, "y": 626},
                {"text": "(2)电能电费(峰)", "x": 240, "y": 720},
                {"text": "23640.84", "x": 560, "y": 720},
                {"text": "0.448394", "x": 740, "y": 720},
                {"text": "(3)电能电费(平)", "x": 240, "y": 760},
                {"text": "18385.00", "x": 560, "y": 760},
                {"text": "0.343444", "x": 740, "y": 760},
                {"text": "(4)电能电费（谷）", "x": 240, "y": 800},
                {"text": "4029.00", "x": 560, "y": 800},
                {"text": "0.133094", "x": 740, "y": 800},
                {"text": "(19)基金及附加费", "x": 240, "y": 1020},
                {"text": "1359.67", "x": 935, "y": 1020},
                {"text": "0.02766875", "x": 740, "y": 1020},
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("partial", record["row_status"])
        self.assertEqual("-", record["total_fee"])
        self.assertIn("total_fee", record["missing_fields"])
        self.assertEqual("2025-10", record["month"])
        self.assertEqual("23640.84", record["峰段电量"])

    def test_extract_amount_band_lines_collects_lines_between_bill_table_and_footer(self) -> None:
        module = load_module()
        lines = [
            module.OCRLine(text="计量点电费信息", x=180, y=585),
            module.OCRLine(text="金额（元）", x=961, y=605.5),
            module.OCRLine(text="3650.90", x=287.5, y=1211.0),
            module.OCRLine(text="1032.92", x=961.5, y=1211.0),
            module.OCRLine(text="十（小写）：114383.33元口口口", x=403.4, y=1251.0),
            module.OCRLine(text="口口口计量点电费小计（大写）：壹拾壹万肆仟叁佰捌拾叁圆叁角叁分", x=2488.3, y=1251.0),
            module.OCRLine(text="用电状况栏ElectricityConsumptionStatus", x=170.0, y=1278.0),
            module.OCRLine(text="信息公告栏ServiceInformationAnnouncement", x=681.5, y=1277.5),
            module.OCRLine(text="3、计量点电费小计=（1)+(2)+(3)", x=771.0, y=1338.0),
        ]

        amount_band_lines = module.extract_amount_band_lines(lines)

        texts = [line.text for line in amount_band_lines]
        self.assertIn("十（小写）：114383.33元口口口", texts)
        self.assertIn("口口口计量点电费小计（大写）：壹拾壹万肆仟叁佰捌拾叁圆叁角叁分", texts)
        self.assertNotIn("用电状况栏ElectricityConsumptionStatus", texts)
        self.assertNotIn("3、计量点电费小计=（1)+(2)+(3)", texts)

    def test_render_amount_band_ocr_lines_crops_and_uses_second_pass_ocr(self) -> None:
        module = load_module()
        lines = [
            module.OCRLine(text="金额（元）", x=900, y=1100),
            module.OCRLine(text="计量点电费小计（小写）：114383.33元", x=400, y=1219),
            module.OCRLine(text="计量点电费小计（大写）：壹拾壹万肆仟叁佰捌拾叁圆叁角叁分", x=760, y=1219),
            module.OCRLine(text="用电状况", x=120, y=1280),
            module.OCRLine(text="信息公告", x=680, y=1278),
        ]

        class FakeImage:
            def __init__(self, size):
                self.size = size

            def crop(self, rect):
                left, top, right, bottom = rect
                return FakeImage((right - left, bottom - top))

            def resize(self, size):
                return FakeImage(size)

        image = FakeImage((1000, 1500))

        class FakeOCR:
            def __init__(self):
                self.calls = []

            def __call__(self, img):
                self.calls.append(img.size)
                return (
                    [
                        (
                            [(0, 0), (100, 0), (100, 20), (0, 20)],
                            "计量点电费小计（小写）：114383.33元",
                            0.99,
                        )
                    ],
                    None,
                )

        fake_ocr = FakeOCR()
        amount_band_lines = module.render_amount_band_ocr_lines(image, lines, fake_ocr)

        self.assertEqual(1, len(fake_ocr.calls))
        self.assertEqual(4000, fake_ocr.calls[0][0])
        self.assertGreater(fake_ocr.calls[0][1], 0)
        self.assertEqual(1, len(amount_band_lines))
        self.assertIn("114383.33", amount_band_lines[0].text)


if __name__ == "__main__":
    unittest.main()
