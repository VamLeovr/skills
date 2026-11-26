from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "extract_sgcc.py"


def load_module():
    spec = importlib.util.spec_from_file_location("extract_sgcc", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ExtractSGCCBillTest(unittest.TestCase):
    def test_billing_period_end_month_overrides_source_name_month(self) -> None:
        module = load_module()
        rows = [
            "电费账单",
            "账单周期 | 2026-04-01 | 至 | 2026-04-23",
            "户名 | 江西佳维诚铝箔有限公司",
            "本期电量 | 441408千瓦时 | 本期电费 | 308082.90元 | 账单发行日期 | 2026.04.23",
        ]

        self.assertEqual("2026-04", module.overview_billing_period_month(rows))

    def test_classifies_total_row_allocated_meter(self) -> None:
        module = load_module()
        block = module.MeterBlock(
            meter_id="587856",
            tariff="用电户-35千伏-大工业用电-工商业两部制",
            rows=[
                "电能表编号：587856，电价：用电户-35千伏-大工业用电-工商业两部制",
                "①市场化购电电费 | 零售交易电费 | 总 | 5878883 | 0.370554 | 2178443.61",
                "容量补偿电费 | 尖峰 | 1242665 | 0.141000 | 175215.77",
                "费用、阻塞费用 | 优发优购曲线匹配偏差、发电侧返还 | 总 | 5878883 | 0.017097 | 100511.26",
                "③输配电量电费 | 电量电费 | 总 | 5878883 | 0.134100 | 788358.21",
                "上网环节线损代理采购损益 | 总 | 5878883 | -0.000900 | -5290.99",
                "电价交叉补贴新增损益 | 总 | 5878883 | 0.013500 | 79364.92",
                "容量补偿电价峰谷损益 | 总 | 5878883 | -0.005300 | -31158.08",
                "煤电容量电费 | 尖峰 | 1242665 | 0.032400 | 40262.35",
            ],
        )

        self.assertEqual("total_row_allocated", module.classify_meter_pricing_model(block))

    def test_standard_segmented_bill_keeps_standard_model(self) -> None:
        module = load_module()
        block = module.MeterBlock(
            meter_id="433000100000041280622",
            tariff="大工业用电（1～10KV)",
            rows=[
                "电能表编号：433000100000041280622，电价：大工业用电（1～10KV)",
                "正向有功 (尖峰) | 7756",
                "市场化购电电费 | 零售交易电费 | 总 | 1226302 | 568209.83",
                "尖峰 | 250344 | 0.90017 | 225352.16",
                "上网环节线损费用 | 上网环节线损费用 | 总 | 1226302 | 33883.59",
                "尖峰 | 250344 | 0.05368 | 13438.47",
                "输配电费 | 总 | 1226302 | 211954.09",
                "尖峰 | 250344 | 0.32525 | 81424.39",
                "系统运行费用 | 总 | 1226302 | 47229.77",
                "尖峰 | 250344 | 0.07482 | 18730.74",
            ],
        )

        self.assertEqual("standard_segmented", module.classify_meter_pricing_model(block))

    def test_extracts_total_row_allocated_bill_with_expected_weighted_price(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="禹王蛋白4MW",
            folder_path="/tmp/禹王蛋白4MW",
            source_pdf="2025-08-禹蛋.pdf",
            page_rows=[
                [
                    "本期电费 | 5931949.08元",
                    "合计 | ￥5931949.08",
                ],
                [
                    "0.194)) | 受电点：山东禹王生态食业有限公司受电点（电能表编号：606090、930314、587856（定比 | 5931949.08元",
                    "电能表编号：587856，电价：用电户-35千伏-大工业用电-工商业两部制",
                    "电费明细",
                    "①市场化购电电费 | 零售交易电费 | 总 | 5878883 | 0.370554 | 2178443.61",
                    "容量补偿电费 | 尖峰 | 1242665 | 0.141000 | 175215.77",
                    "峰 | 497220 | 0.119900 | 59616.68",
                    "平 | 2858928 | 0.070500 | 201554.42",
                    "谷 | 1280070 | 0.021200 | 27137.48",
                    "费用、阻塞费用 | 优发优购曲线匹配偏差、发电侧返还 | 总 | 5878883 | 0.017097 | 100511.26",
                    "②上网环节线损费用 | 上网环节线损费用 | 尖峰 | 1242665 | 0.024200 | 30072.49",
                    "峰 | 497220 | 0.020600 | 10242.73",
                    "平 | 2858928 | 0.012100 | 34593.03",
                    "谷 | 1280070 | 0.003600 | 4608.25",
                    "③输配电量电费 | 电量电费 | 总 | 5878883 | 0.134100 | 788358.21",
                    "④系统运行费用 | 抽水蓄能容量电费 | 尖峰 | 1242665 | 0.008800 | 10935.45",
                    "峰 | 497220 | 0.007500 | 3729.15",
                    "平 | 2858928 | 0.004400 | 12579.28",
                    "谷 | 1280070 | 0.001300 | 1664.09",
                    "上网环节线损代理采购损益 | 总 | 5878883 | -0.000900 | -5290.99",
                    "电价交叉补贴新增损益 | 总 | 5878883 | 0.013500 | 79364.92",
                    "容量补偿电价峰谷损益 | 总 | 5878883 | -0.005300 | -31158.08",
                    "煤电容量电费 | 尖峰 | 1242665 | 0.032400 | 40262.35",
                    "峰 | 497220 | 0.027500 | 13673.55",
                    "平 | 2858928 | 0.016200 | 46314.63",
                    "谷 | 1280070 | 0.004900 | 6272.34",
                    "5政府性基金及附加 | 可再生能源附加 | 总 | 5878883 | 0.019000 | 111698.78",
                    "国家重大水利工程建设基金 | 总 | 5878883 | 0.001968 | 11569.64",
                    "大中型水库移民后期扶持资金（中央 | 总 | 5878883 | 0.006200 | 36449.07",
                    "电能表编号：930314，电价：用电户-35千伏-大工业用电-工商业两部制",
                    "电费明细",
                    "①市场化购电电费 | 零售交易电费 | 总 | 2684010 | 0.370554 | 994570.64",
                    "容量补偿电费 | 尖峰 | 567340 | 0.141000 | 79994.94",
                    "峰 | 227006 | 0.119900 | 27218.02",
                    "平 | 1305247 | 0.070500 | 92019.91",
                    "谷 | 584417 | 0.021200 | 12389.64",
                    "优发优购曲线匹配偏差、发电侧返还",
                    "总 | 2684010 | 0.017097 | 45888.52",
                    "费用、阻塞费用",
                    "②上网环节线损费用 | 上网环节线损费用 | 尖峰 | 567340 | 0.024200 | 13729.63",
                    "峰 | 227006 | 0.020600 | 4676.32",
                    "平 | 1305247 | 0.012100 | 15793.49",
                    "谷 | 584417 | 0.003600 | 2103.90",
                    "③输配电量电费 | 电量电费 | 总 | 2684010 | 0.134100 | 359925.74",
                    "④系统运行费用 | 抽水蓄能容量电费 | 尖峰 | 567340 | 0.008800 | 4992.59",
                    "峰 | 227006 | 0.007500 | 1702.55",
                    "平 | 1305247 | 0.004400 | 5743.09",
                    "谷 | 584417 | 0.001300 | 759.74",
                    "上网环节线损代理采购损益 | 总 | 2684010 | -0.000900 | -2415.61",
                    "电价交叉补贴新增损益 | 总 | 2684010 | 0.013500 | 36234.14",
                    "容量补偿电价峰谷损益 | 总 | 2684010 | -0.005300 | -14225.25",
                    "煤电容量电费 | 尖峰 | 567340 | 0.032400 | 18381.82",
                    "峰 | 227006 | 0.027500 | 6242.67",
                    "平 | 1305247 | 0.016200 | 21145.00",
                    "谷 | 584417 | 0.004900 | 2863.64",
                    "5政府性基金及附加 | 可再生能源附加 | 总 | 2684010 | 0.019000 | 50996.19",
                    "国家重大水利工程建设基金 | 总 | 2684010 | 0.001968 | 5282.13",
                    "大中型水库移民后期扶持资金（中央",
                    "总 | 2684010 | 0.006200 | 16640.86",
                    "电能表编号：606090，电价：用电户-35千伏-大工业用电-工商业两部制",
                    "电费明细",
                    "小计： | ￥0",
                ],
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-08", record["month"])
        self.assertEqual("5931949.08", record["total_fee"])
        self.assertEqual("8562893", record["total_quantity"])
        self.assertEqual("1810005", record["尖峰电量"])
        self.assertEqual("0.762619", record["尖峰电价"])
        self.assertEqual("724226", record["峰段电量"])
        self.assertEqual("0.731719", record["峰段电价"])
        self.assertEqual("4164175", record["平段电量"])
        self.assertEqual("0.659419", record["平段电价"])
        self.assertEqual("1864487", record["谷段电量"])
        self.assertEqual("0.587219", record["谷段电价"])
        self.assertEqual("0", record["深谷电量"])
        self.assertEqual("0", record["深谷电价"])

    def test_extracts_new_style_bill_with_resident_common_rate(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="4、电费单",
            folder_path="/tmp/4、电费单",
            source_pdf="株洲兆源机电科技有限公司2025-7.pdf",
            page_rows=[
                [
                    "本期电费",
                    "1026222.9元",
                    "合计 | ￥1026222.9",
                ],
                [
                    "电能表编号：433000100000041280622，电价：大工业用电（1～10KV)",
                    "正向有功 (尖峰) | 7756",
                    "正向有功 (峰) | 7991",
                    "正向有功 (平) | 11747",
                    "正向有功 (谷) | 12804",
                    "市场化购电电费 | 零售交易电费 | 总 | 1226302 | 568209.83",
                    "尖峰 | 250344 | 0.90017 | 225352.16",
                    "峰 | 131409 | 0.75014 | 98575.15",
                    "平 | 305353 | 0.46884 | 143161.7",
                    "谷 | 539196 | 0.18754 | 101120.82",
                    "上网环节线损费用 | 上网环节线损费用 | 总 | 1226302 | 33883.59",
                    "尖峰 | 250344 | 0.05368 | 13438.47",
                    "峰 | 131409 | 0.04474 | 5879.24",
                    "平 | 305353 | 0.02796 | 8537.67",
                    "谷 | 539196 | 0.01118 | 6028.21",
                    "输配电费 | 总 | 1226302 | 211954.09",
                    "尖峰 | 250344 | 0.32525 | 81424.39",
                    "峰 | 131409 | 0.27104 | 35617.09",
                    "平 | 305353 | 0.1694 | 51726.79",
                    "谷 | 539196 | 0.06776 | 36535.92",
                    "系统运行费用 | 总 | 1226302 | 47229.77",
                    "尖峰 | 250344 | 0.07482 | 18730.74",
                    "峰 | 131409 | 0.06235 | 8193.35",
                    "平 | 305353 | 0.03897 | 11899.61",
                    "谷 | 539196 | 0.01559 | 8406.07",
                    "政府性基金及附加 | 农网还贷 | 总 | 1226302 | 0.02 | 24526.04",
                    "重大水利工程建设基金 | 总 | 1226302 | 0.00105 | 1287.62",
                    "可再生能源附加 | 总 | 1226302 | 0.019 | 23299.74",
                    "大中型水库移民后期扶持资金（中央） | 总 | 1226302 | 0.0062 | 7603.08",
                ],
                [
                    "电能表编号：433000100000036631995，电价：居民合表-居民（1～10KV)",
                    "正向有功 (尖峰) | 7756",
                    "正向有功 (峰) | 7991",
                    "正向有功 (平) | 11747",
                    "正向有功 (谷) | 12804",
                    "政府性基金及附加 | 农网还贷 | 总 | 40298 | 0.02 | 805.96",
                    "重大水利工程建设基金 | 总 | 40298 | 0.00105 | 42.31",
                    "可再生能源附加 | 总 | 40298 | 0.001 | 40.3",
                    "大中型水库移民后期扶持资金（中央） | 总 | 40298 | 0.0062 | 249.85",
                    "目录电费 | 目录电费 | 总 | 40298 | 0.56075 | 22597.1",
                ],
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-07", record["month"])
        self.assertEqual("1026222.9", record["total_fee"])
        self.assertEqual("1266600", record["total_quantity"])
        self.assertEqual("258100", record["尖峰电量"])
        self.assertEqual("1.375794", record["尖峰电价"])
        self.assertEqual("139400", record["峰段电量"])
        self.assertEqual("1.140956", record["峰段电价"])
        self.assertEqual("317100", record["平段电量"])
        self.assertEqual("0.745403", record["平段电价"])
        self.assertEqual("552000", record["谷段电量"])
        self.assertEqual("0.334367", record["谷段电价"])
        self.assertEqual("0", record["深谷电量"])
        self.assertEqual("0", record["深谷电价"])

    def test_extracts_old_style_bill_aliases_and_negative_system_rates(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="4、电费单",
            folder_path="/tmp/4、电费单",
            source_pdf="株洲兆源机电科技有限公司2024-10.pdf",
            page_rows=[
                [
                    "=总电费(元)",
                    "955365.6",
                ],
                [
                    "计量点20037877981（表号：433000100000041280622)",
                    "购电费 | 购电费",
                    "大工业用电(1～10KV）(峰) | 409781 | 0.73514 | 301246.4",
                    "大工业用电(1～10KV）(平) | 390095 | 0.45946 | 179233.05",
                    "大工业用电(1～10KV）(谷) | 513732 | 0.18378 | 94413.67",
                    "输配电量电费 | 输配电量电费",
                    "大工业用电输配电价（1～10KV）（峰） | 409781 | 0.27104 | 111067.04",
                    "大工业用电输配电价（1～10KV）（平） | 390095 | 0.1694 | 66082.09",
                    "大工业用电输配电价（1～10KV）（谷） | 513732 | 0.06776 | 34810.48",
                    "上网环节线损费用 | 上网环节线损费用",
                    "大工业用电(1～10KV）(峰) | 409781 | 0.04357 | 17854.16",
                    "大工业用电(1～10KV）(平) | 390095 | 0.02723 | 10622.29",
                    "大工业用电(1～10KV）(谷) | 513732 | 0.01089 | 5594.54",
                    "系统运行费 | 系统运行费",
                    "系统运行费用 (峰) | 409781 | -0.02771 | -11355.03",
                    "系统运行费用 (平) | 390095 | -0.01732 | -6756.45",
                    "系统运行费用 (谷) | 513732 | -0.00693 | -3560.16",
                    "政府基金及附加 | 政府性基金及附加",
                    "可再生能源附加 | 1313608 | 0.019 | 24958.56",
                    "国家重大水利工程建设基金 | 1313608 | 0.00105 | 1379.29",
                    "库区移民基金 | 1313608 | 0.0062 | 8144.37",
                    "农网还贷 | 1313608 | 0.02 | 26272.16",
                ],
                [
                    "计量点20037881556（表号：433000100000036631995)",
                    "目录电费 | 目录电费",
                    "居民合表-居民(1～10KV）(平) | 11692 | 0.56075 | 6556.29",
                    "政府基金及附加 | 政府性基金及附加",
                    "国家重大水利工程建设基金 | 11692 | 0.00105 | 12.28",
                    "库区移民基金 | 11692 | 0.0062 | 72.49",
                    "农网还贷 | 11692 | 0.02 | 233.84",
                    "可再生能源附加 | 11692 | 0.001 | 11.69",
                ],
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2024-10", record["month"])
        self.assertEqual("955365.6", record["total_fee"])
        self.assertEqual("1325300", record["total_quantity"])
        self.assertEqual("0", record["尖峰电量"])
        self.assertEqual("0", record["尖峰电价"])
        self.assertEqual("409781", record["峰段电量"])
        self.assertEqual("1.06829", record["峰段电价"])
        self.assertEqual("401787", record["平段电量"])
        self.assertEqual("0.682226", record["平段电价"])
        self.assertEqual("513732", record["谷段电量"])
        self.assertEqual("0.30175", record["谷段电价"])
        self.assertEqual("0", record["深谷电量"])
        self.assertEqual("0", record["深谷电价"])

    def test_extracts_deep_valley_without_merging_it_into_valley(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="4、电费单",
            folder_path="/tmp/4、电费单",
            source_pdf="株洲兆源机电科技有限公司2025-8.pdf",
            page_rows=[
                [
                    "本期电费",
                    "157元",
                    "合计 | ￥157",
                ],
                [
                    "电能表编号：433000100000041280622，电价：大工业用电（1～10KV)",
                    "正向有功 (尖峰) | 10",
                    "正向有功 (峰) | 20",
                    "正向有功 (平) | 30",
                    "正向有功 (谷) | 40",
                    "正向有功 (深谷) | 50",
                    "市场化购电电费 | 零售交易电费 | 总 | 150 | 120",
                    "尖峰 | 10 | 1.0 | 10",
                    "峰 | 20 | 0.9 | 18",
                    "平 | 30 | 0.8 | 24",
                    "谷 | 40 | 0.7 | 28",
                    "深谷 | 50 | 0.6 | 30",
                    "上网环节线损费用 | 上网环节线损费用 | 总 | 150 | 12.5",
                    "尖峰 | 10 | 0.1 | 1",
                    "峰 | 20 | 0.1 | 2",
                    "平 | 30 | 0.1 | 3",
                    "谷 | 40 | 0.1 | 4",
                    "深谷 | 50 | 0.05 | 2.5",
                    "输配电费 | 总 | 150 | 26",
                    "尖峰 | 10 | 0.2 | 2",
                    "峰 | 20 | 0.2 | 4",
                    "平 | 30 | 0.2 | 6",
                    "谷 | 40 | 0.2 | 8",
                    "深谷 | 50 | 0.1 | 5",
                    "系统运行费用 | 总 | 150 | 4.4",
                    "尖峰 | 10 | 0.03 | 0.3",
                    "峰 | 20 | 0.03 | 0.6",
                    "平 | 30 | 0.03 | 0.9",
                    "谷 | 40 | 0.03 | 1.2",
                    "深谷 | 50 | 0.02 | 1",
                    "政府性基金及附加 | 农网还贷 | 总 | 150 | 0.02 | 3",
                ],
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-08", record["month"])
        self.assertEqual("150", record["total_quantity"])
        self.assertEqual("40", record["谷段电量"])
        self.assertEqual("1.05", record["谷段电价"])
        self.assertEqual("50", record["深谷电量"])
        self.assertEqual("0.79", record["深谷电价"])

    def test_standard_segmented_bill_prefers_detail_quantities_over_total_quantity_component_rows(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="湖南瑞吉",
            folder_path="/tmp/湖南瑞吉",
            source_pdf="4301681981422-202508.pdf",
            page_rows=[
                [
                    "本期电费 | 440896.57元",
                    "合计 | ￥440896.57",
                ],
                [
                    "电能表编号：433000100000033176884，电价：大工业用电（1～10KV)",
                    "正向有功 (总) | 469069",
                    "正向有功 (尖峰) | 169409",
                    "正向有功 (峰) | 101261",
                    "正向有功 (谷) | 160280",
                    "正向有功 (平) | 38119",
                    "市场化购电电费 | 零售交易电费 | 总 | 469069 | 242873.93",
                    "尖峰 | 169409 | 0.79102 | 134005.91",
                    "峰 | 101261 | 0.65918 | 66749.23",
                    "平 | 38119 | 0.41199 | 15704.65",
                    "谷 | 160280 | 0.1648 | 26414.14",
                    "上网环节线损费用 | 上网环节线损费用 | 总 | 469069 | 19854.54",
                    "尖峰 | 169409 | 0.04996 | 8463.67",
                    "峰 | 101261 | 0.04163 | 4215.5",
                    "平 | 38119 | 0.02602 | 991.86",
                    "谷 | 160280 | 0.01041 | 1668.51",
                    "输配电费 | 总 | 469069 | 139008.05",
                    "尖峰 | 169409 | 0.45274 | 76698.23",
                    "峰 | 101261 | 0.37728 | 38203.75",
                    "平 | 38119 | 0.2358 | 8988.46",
                    "谷 | 160280 | 0.09432 | 15117.61",
                    "系统运行费用 | 总 | 469069 | 26643.12",
                    "平 | 469069 | 0.0568 | 26643.12",
                    "政府性基金及附加 | 农网还贷 | 总 | 469069 | 0.02 | 9381.38",
                    "重大水利工程建设基金 | 总 | 469069 | 0.00105 | 492.51",
                    "可再生能源附加 | 总 | 469069 | 0.019 | 8912.31",
                    "大中型水库移民后期扶持资金（中央） | 总 | 469069 | 0.0062 | 2908.24",
                ],
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-08", record["month"])
        self.assertEqual("469069", record["total_quantity"])
        self.assertEqual("169409", record["尖峰电量"])
        self.assertEqual("101261", record["峰段电量"])
        self.assertEqual("38119", record["平段电量"])
        self.assertEqual("160280", record["谷段电量"])

    def test_system_component_row_does_not_overwrite_locked_detail_quantity(self) -> None:
        module = load_module()
        meter = module.MeterAccumulator()

        module.parse_detail_quantity_row(
            meter,
            tokens=module.row_tokens("正向有功 (平) | 38119"),
            row_text="正向有功 (平) | 38119",
        )
        meter.current_component = "system"
        module.parse_segment_rate_row(
            meter,
            tokens=module.row_tokens("平 | 469069 | 0.0568 | 26643.12"),
            row_text="平 | 469069 | 0.0568 | 26643.12",
        )

        self.assertEqual("38119", module.decimal_to_str(meter.chosen_quantities()["平段"]))

    def test_energy_component_row_can_still_supply_quantity_when_detail_row_is_partial(self) -> None:
        module = load_module()
        meter = module.MeterAccumulator()

        module.parse_detail_quantity_row(
            meter,
            tokens=module.row_tokens("正向有功 (平) | 11747"),
            row_text="正向有功 (平) | 11747",
        )
        meter.current_component = "energy"
        module.parse_segment_rate_row(
            meter,
            tokens=module.row_tokens("平 | 305353 | 0.46884 | 143161.7"),
            row_text="平 | 305353 | 0.46884 | 143161.7",
        )

        self.assertEqual("305353", module.decimal_to_str(meter.component_quantities["平段"]))

    def test_directory_component_row_can_supply_quantity_for_resident_tariff(self) -> None:
        module = load_module()
        meter = module.MeterAccumulator()

        module.parse_detail_quantity_row(
            meter,
            tokens=module.row_tokens("正向有功 (平) | 11747"),
            row_text="正向有功 (平) | 11747",
        )
        meter.current_component = "directory"
        module.parse_segment_rate_row(
            meter,
            tokens=module.row_tokens("居民合表-居民(1～10KV）(平) | 11692 | 0.56075 | 6556.29"),
            row_text="居民合表-居民(1～10KV）(平) | 11692 | 0.56075 | 6556.29",
        )

        self.assertEqual("11692", module.decimal_to_str(meter.component_quantities["平段"]))

    def test_summary_only_bill_is_skipped(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="4、电费单",
            folder_path="/tmp/4、电费单",
            source_pdf="株洲兆源机电科技有限公司2025-1.jpg",
            page_rows=[
                [
                    "国家电网",
                    "电费账单",
                    "本期电量 | 825400千瓦时",
                    "本期电费 | 698835.12元",
                    "2.峰谷比例",
                    "本期您用电的峰谷分时比例为18.88%、11.51%、29.53%、40.08%",
                    "合计 | ￥698835.12",
                ]
            ],
        )

        self.assertIsNone(record)
        self.assertEqual("缺失分时电价明细", reason)

    def test_text_pdf_cross_cycle_bill_uses_current_period_overview_quantity(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="江西佳维诚铝箔有限公司电费清单",
            folder_path="/tmp/江西佳维诚铝箔有限公司电费清单",
            source_pdf="3600339796517202512月账单1767352157326(1).pdf",
            page_rows=[
                [
                    "电 | 费 | 账 | 单",
                    "账单周期 | 户号 | 3600339796517 | 用电类别 | 大工业用电",
                    "2025-12-01 | 电压等级 | 交流10kV",
                    "2026-01-01 | 用电地址 | 市场化属性 | 市场化零售客户",
                    "本期电量 | 153792千瓦时 | 本期电费 | 127916.09元 | 账单发行日期 | 2026.01.01",
                    "账单概况 | 单位：千瓦时、千伏安（千瓦）、元 | 用能分析",
                    "工商业电费： | 153792 | 128596.94 | 本月您的电量为153792千瓦时，较上期环比",
                    "其中： | ( | 1 | ) | 市场化交易电费 | 68334.93",
                    "( | 2 | ) | 上网环节线损费用 | 1 | 2 | 3 | 9 | 8 | . | 7 | 2",
                    "其中： | 电度输配电费 | 23154.6 | 本期您用电的峰谷分时比例为:尖峰 | 0%、峰",
                    "( | 4 | ) | 系统运行费 | 5187.56",
                    "其中： | 抽水蓄能容量电费折合度电水平 | 510.90",
                    "上网环节线损代理采购损益折合度电水平 | -42.91",
                    "电价交叉补贴新增损益折合度电水平 | -2936.97",
                    "煤电容量电费折合度电水平 | 2789.47",
                    "辅助服务费用折合度电水平 | 0.00",
                    "新能源机制电量差价电费折合度电水平 | 8837.36",
                    "其他费用折合度电水平 | -3970.29",
                    "( | 5 | ) | 政府性基金及附加 | 4105.34",
                    "功率因数调整电费 | -680.85",
                    "合计 | 127916.09元 | 3 | . | 功率因数",
                    "本期您用电的峰谷电量为:尖峰 | 0千瓦时、峰",
                    "0千瓦时、平 | 153792千瓦时、谷 | 0千瓦时、",
                    "深谷 | 0千瓦时；",
                ],
                [
                    "账单详情",
                    "(1)市场化交易电费 | 零售交易电费 | 636352 | 0.441942 | 281230.67",
                    "-483027 | 0.441183 | -213103.30",
                    "(3)输配电量电费 | 电度输配电费 | 336 | 0.1616 | 54.30",
                    "152989 | 0.1505 | 23024.84",
                ],
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-12", record["month"])
        self.assertEqual("127916.09", record["total_fee"])
        self.assertEqual("153792", record["total_quantity"])
        self.assertEqual("0", record["尖峰电量"])
        self.assertEqual("153792", record["平段电量"])
        self.assertEqual("0", record["谷段电量"])
        self.assertEqual("0.735937", record["平段电价"])

    def test_text_pdf_overview_bill_uses_system_total_and_strips_service_website_tail(self) -> None:
        module = load_module()
        record, reason = module.extract_bill_record(
            folder_name="江西佳维诚铝箔有限公司电费清单",
            folder_path="/tmp/江西佳维诚铝箔有限公司电费清单",
            source_pdf="2025年10月.pdf",
            page_rows=[
                [
                    "电 | 费 | 账 | 单",
                    "本期电量 | 12312千瓦时 | 本期电费 | 23497.23元 | 账单发行日期 | 2025.11.01",
                    "账单概况 | 单位：千瓦时、千伏安（千瓦）、元 | 用能分析",
                    "其中： | ( | 1 | ) | 市场化交易电费 | 5335.2",
                    "( | 2 | ) | 上网环节线损费用 | 233.66",
                    "( | 3 | ) | 输配电费 | 14958.81",
                    "其中： | 电度输配电费 | 1866.28",
                    "( | 4 | ) | 系统运行费 | 344.27",
                    "其中： | 抽水蓄能容量电费折合度电水平 | 47.39",
                    "上网环节线损代理采购损益折合度电水平 | -82.65",
                    "电价交叉补贴新增损益折合度电水平 | -258.43",
                    "煤电容量电费折合度电水平 | 266.41",
                    "辅助服务费用折合度电水平 | 0",
                    "峰谷分时电价损益折合度电水平 | 101.33",
                    "其他费用折合度电水平 | 270.22",
                    "( | 5 | ) | 政府性基金及附加 | 3 | 2 | 9 | . | 3 | 7 | 9 | 5 | 5 | 9 | 8 | 网站",
                    "合计 | 23497.23",
                    "本期您用电的峰谷电量为:尖峰 | 0千瓦时、峰",
                    "0千瓦时、平 | 12312千瓦时、谷 | 0千瓦时、",
                    "深谷 | 0千瓦时；",
                ],
            ],
        )

        self.assertIsNone(reason)
        assert record is not None
        self.assertEqual("2025-10", record["month"])
        self.assertEqual("23497.23", record["total_fee"])
        self.assertEqual("12312", record["total_quantity"])
        self.assertEqual("0", record["尖峰电量"])
        self.assertEqual("0", record["峰段电量"])
        self.assertEqual("12312", record["平段电量"])
        self.assertEqual("0.658608", record["平段电价"])
        self.assertEqual("0", record["谷段电量"])
        self.assertEqual("0", record["深谷电量"])
        self.assertEqual("0", record["market_cumulative_quantity"])

    def test_text_pdf_overview_bill_extracts_market_cumulative_quantity_from_keyword_window(self) -> None:
        module = load_module()
        rows = [
            "电费账单",
            "账单周期 | 2026-05-01 | 至 | 2026-06-01",
            "户名 | 江西佳维诚铝箔有限公司",
            "本期电量 | 256392千瓦时 | 本期电费 | 206988.03元 | 账单发行日期 | 2026.06.02",
            "上网环节线损费用 | 总 | 935944 | 0.017799 | 16658.87",
            "其中： | ( | 1 | ) | 市场化交易电费 | 122893.83",
            "合计 | 206988.03",
            "本期您用电的峰谷电量为:尖峰 | 0千瓦时、峰 | 0千瓦时、平 | 256392千瓦时、谷 | 0千瓦时、深谷 | 0千瓦时；",
        ]

        self.assertEqual("935944", str(module.text_pdf_market_cumulative_quantity(rows)))

    def test_text_pdf_overview_bill_extracts_customer_name(self) -> None:
        module = load_module()
        rows = [
            "电费账单",
            "账单周期 | 2025-10-01 | 至 | 2025-10-31",
            "户名 | 江西佳维诚铝箔有限公司",
            "本期电量 | 12312千瓦时 | 本期电费 | 23497.23元 | 账单发行日期 | 2025.11.01",
        ]

        self.assertEqual("江西佳维诚铝箔有限公司", module.overview_customer_name(rows))


if __name__ == "__main__":
    unittest.main()
