from __future__ import annotations

import argparse
import traceback
from datetime import datetime
from typing import List

from dateutil import parser as date_parser

from .ctrip_scraper import CtripFlightScraper
from .exporter import ExcelExporter
from .logic_store import ConvenienceLogicStore
from .models import FlightRecord, SearchRequest
from .pair_manager import SearchPairManager


def _validate_date(date_text: str) -> str:
    return date_parser.parse(date_text).strftime("%Y-%m-%d")


def _validate_time(time_text: str | None) -> str | None:
    if not time_text:
        return None
    return datetime.strptime(time_text, "%H:%M").strftime("%H:%M")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ctrip flight scraper by Selenium")
    parser.add_argument("--origin", required=False, help="出发城市")
    parser.add_argument("--destination", required=False, help="到达城市")
    parser.add_argument("--date", required=False, help="出发日期，支持 2026-05-01")
    parser.add_argument("--start-time", required=False, help="起飞时间下限，格式 HH:MM")
    parser.add_argument("--end-time", required=False, help="起飞时间上限，格式 HH:MM")
    parser.add_argument("--headless", action="store_true", help="无头模式启动浏览器")
    parser.add_argument("--output", required=False, help="输出文件名（xlsx）")

    parser.add_argument("--add-rule-city", required=False, help="便捷逻辑：主城市")
    parser.add_argument("--add-rule-nearby", required=False, help="便捷逻辑：新增附近城市")
    parser.add_argument("--remove-rule-city", required=False, help="便捷逻辑：主城市")
    parser.add_argument("--remove-rule-nearby", required=False, help="便捷逻辑：删除附近城市")
    parser.add_argument("--show-rules", action="store_true", help="查看当前便捷逻辑")
    parser.add_argument(
        "--disable-convenience",
        action="store_true",
        help="关闭地理扩散便捷逻辑，仅抓取 origin -> destination",
    )
    return parser


def handle_logic_management(args: argparse.Namespace) -> bool:
    store = ConvenienceLogicStore()
    if args.show_rules:
        print(store.load_logic())
        return True

    if args.add_rule_city and args.add_rule_nearby:
        store.add_rule(args.add_rule_city, args.add_rule_nearby)
        print("已新增便捷逻辑。")
        return True

    if args.remove_rule_city and args.remove_rule_nearby:
        store.remove_rule(args.remove_rule_city, args.remove_rule_nearby)
        print("已删除便捷逻辑。")
        return True

    return False


def run_scraping(args: argparse.Namespace) -> None:
    if not (args.origin and args.destination and args.date):
        raise ValueError("抓取模式需要 --origin --destination --date")

    request = SearchRequest(
        origin=args.origin,
        destination=args.destination,
        date=_validate_date(args.date),
        start_time=_validate_time(args.start_time),
        end_time=_validate_time(args.end_time),
    )

    logic_store = ConvenienceLogicStore()
    pair_manager = SearchPairManager(logic_store.load_logic())
    pairs = pair_manager.build_pairs(request, enable_convenience=not args.disable_convenience)
    print(f"待抓取城市对数量: {len(pairs)}")

    scraper: CtripFlightScraper | None = None
    scraper = CtripFlightScraper(headless=args.headless)
    all_records: List[FlightRecord] = []
    try:
        for pair in pairs:
            print(f"抓取中: {pair.origin} -> {pair.destination}")
            records = scraper.scrape_one_pair(request, pair)
            all_records.extend(records)
            print(f"  已获取 {len(records)} 条记录")
        exporter = ExcelExporter()
        output_path = exporter.export(all_records, filename=args.output)
        print(f"导出完成: {output_path}")
    except Exception:
        if scraper is not None:
            scraper.log_exception()
        print("--- Exception traceback ---\n" + traceback.format_exc())
        raise
    finally:
        if scraper is not None:
            scraper.close()


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if handle_logic_management(args):
        return
    run_scraping(args)


if __name__ == "__main__":
    main()
