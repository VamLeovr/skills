import importlib.util
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parent / "rename_invoices.py"
SPEC = importlib.util.spec_from_file_location("rename_invoices", SCRIPT_PATH)
rename_invoices = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(rename_invoices)


class RailNamingTests(unittest.TestCase):
    def test_extract_rail_details_uses_station_names_and_travel_date(self) -> None:
        text = """
发票号码:26429165848003225029
广州南站
Guangzhounan
20:05开 02车10D号
电子发票（铁路电子客票）
C7711
开票日期:2026年04月16日
珠海站
Zhuhai
2026年04月14日
票价:￥70.00
"""

        self.assertEqual(
            rename_invoices.extract_details("高铁", "rail.pdf", text),
            ("广州南", "珠海", "0414"),
        )

    def test_extract_rail_details_handles_two_stations_on_one_line(self) -> None:
        text = """
电子发票（铁路电子客票）
开票日期:2026年04月16日
虎门站 深圳北站
G6337
Humen Shenzhenbei
2026年04月13日 18:43开 07车02C号
"""

        self.assertEqual(
            rename_invoices.extract_details("高铁", "rail.pdf", text),
            ("虎门", "深圳北", "0413"),
        )

    def test_build_target_name_for_rail_includes_route_and_date(self) -> None:
        used_names = set()

        self.assertEqual(
            rename_invoices.build_target_name("高铁", "广州南", "珠海", "0414", used_names),
            "高铁-广州南-珠海-0414.pdf",
        )


if __name__ == "__main__":
    unittest.main()
