from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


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
        self.assertEqual("0", record["谷段电量"])
        self.assertEqual("0", record["深谷电量"])
        self.assertEqual("0", record["深谷电价"])


if __name__ == "__main__":
    unittest.main()
