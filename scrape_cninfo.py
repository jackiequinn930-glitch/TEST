#!/usr/bin/env python3
"""Scrape financial metrics from cninfo quarterly/annual reports.

This script downloads recent report PDFs for the specified companies and
extracts operating revenue, operating profit, and total assets.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

import pdfplumber
import requests

BASE_URL = "https://www.cninfo.com.cn"

REPORT_TYPES = {
    "一季度报告": "category_yjdbg_szsh",
    "半年度报告": "category_bndbg_szsh",
    "三季度报告": "category_sjdbg_szsh",
    "年度报告": "category_ndbg_szsh",
}

COMPANIES = [
    ("300039", "上海凯宝"),
    ("002412", "汉森制药"),
    ("002873", "新天药业"),
    ("002424", "贵州百灵"),
    ("603439", "贵州三力"),
    ("600771", "广誉远"),
    ("002566", "益盛药业"),
    ("600594", "益佰制药"),
    ("002737", "葵花药业"),
    ("002317", "众生药业"),
    ("600613", "神奇制药"),
    ("002349", "精华制药"),
    ("300181", "佐力药业"),
    ("002082", "万邦德"),
    ("000623", "吉林敖东"),
    ("300147", "香雪制药"),
    ("600993", "马应龙"),
    ("600976", "健民集团"),
    ("600557", "康缘药业"),
    ("605199", "葫芦娃"),
    ("002275", "桂林三金"),
    ("600479", "千金药业"),
    ("002287", "奇正藏药"),
    ("002907", "华森制药"),
    ("603998", "方盛制药"),
    ("600080", "金花股份"),
    ("600222", "太龙药业"),
    ("002644", "佛慈制药"),
    ("600332", "白云山"),
    ("000999", "华润三九"),
    ("603858", "步长制药"),
    ("000538", "云南白药"),
    ("002603", "以岭药业"),
    ("600085", "同仁堂"),
    ("600566", "济川药业"),
    ("600535", "天士力"),
    ("600572", "康恩贝"),
    ("600129", "太极集团"),
    ("000650", "仁和药业"),
    ("600422", "昆药集团"),
    ("300026", "红日药业"),
    ("600252", "中恒集团"),
    ("600436", "片仔癀"),
    ("000423", "东阿阿胶"),
    ("600750", "江中药业"),
    ("603567", "珍宝岛"),
    ("600351", "亚宝药业"),
    ("000989", "九芝堂"),
    ("600285", "羚锐制药"),
    ("002728", "特一药业"),
    ("002864", "盘龙药业"),
    ("300878", "维康药业"),
    ("002750", "龙津药业"),
    ("002198", "嘉应制药"),
]


@dataclass
class Announcement:
    title: str
    announcement_time: str
    adjunct_url: str
    report_type: str


@dataclass
class FinancialResult:
    operating_revenue: str | None
    operating_profit: str | None
    total_assets: str | None


def get_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (compatible; cninfo-scraper/1.0)",
            "Referer": BASE_URL,
        }
    )
    return session


def get_stock_org_id(session: requests.Session, code: str) -> str:
    response = session.get(f"{BASE_URL}/new/stock/stock", params={"searchkey": code})
    response.raise_for_status()
    data = response.json()
    for entry in data:
        if entry.get("code") == code:
            return entry.get("orgId")
    raise ValueError(f"未找到股票 {code} 的 orgId")


def get_column(code: str) -> str:
    return "sse" if code.startswith("6") else "szse"


def query_latest_report(
    session: requests.Session,
    code: str,
    org_id: str,
    report_type: str,
) -> Announcement | None:
    category = REPORT_TYPES[report_type]
    payload = {
        "pageNum": 1,
        "pageSize": 10,
        "tabName": "fulltext",
        "column": get_column(code),
        "stock": f"{code},{org_id}",
        "category": category,
    }
    response = session.post(f"{BASE_URL}/new/hisAnnouncement/query", data=payload)
    response.raise_for_status()
    data = response.json()
    announcements = data.get("announcements") or []
    for item in announcements:
        title = item.get("announcementTitle", "")
        if report_type in title:
            return Announcement(
                title=title,
                announcement_time=item.get("announcementTime", ""),
                adjunct_url=item.get("adjunctUrl", ""),
                report_type=report_type,
            )
    return None


def extract_financials_from_text(text: str) -> FinancialResult:
    def find_first(label_variants: Iterable[str]) -> str | None:
        for label in label_variants:
            pattern = re.compile(rf"{re.escape(label)}[^\d\-]*([-]?\d[\d,\.]+)")
            match = pattern.search(text)
            if match:
                return match.group(1)
        return None

    operating_revenue = find_first(["营业收入", "营业总收入"])
    operating_profit = find_first(["营业利润"])
    total_assets = find_first(["资产总计", "总资产", "资产总额"])
    return FinancialResult(
        operating_revenue=operating_revenue,
        operating_profit=operating_profit,
        total_assets=total_assets,
    )


def parse_pdf(content: bytes) -> FinancialResult:
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    return extract_financials_from_text(text)


def fetch_pdf(session: requests.Session, adjunct_url: str) -> bytes:
    url = f"https://static.cninfo.com.cn/{adjunct_url}"
    response = session.get(url)
    response.raise_for_status()
    return response.content


def format_date(timestamp_ms: str) -> str:
    if not timestamp_ms:
        return ""
    try:
        dt = datetime.fromtimestamp(int(timestamp_ms) / 1000)
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return ""


def main() -> None:
    session = get_session()
    rows = []
    for code, name in COMPANIES:
        try:
            org_id = get_stock_org_id(session, code)
        except ValueError as exc:
            print(f"{code} 获取 orgId 失败: {exc}")
            continue

        for report_type in REPORT_TYPES:
            announcement = query_latest_report(session, code, org_id, report_type)
            if not announcement:
                print(f"{code} 未找到 {report_type} 报告")
                continue
            try:
                pdf_content = fetch_pdf(session, announcement.adjunct_url)
                financials = parse_pdf(pdf_content)
            except Exception as exc:  # noqa: BLE001
                print(f"{code} {report_type} 解析失败: {exc}")
                financials = FinancialResult(None, None, None)

            rows.append(
                {
                    "股票代码": code,
                    "公司名称": name,
                    "报告类型": announcement.report_type,
                    "报告标题": announcement.title,
                    "公告日期": format_date(announcement.announcement_time),
                    "营业收入": financials.operating_revenue,
                    "营业利润": financials.operating_profit,
                    "资产总值": financials.total_assets,
                    "报告链接": f"https://static.cninfo.com.cn/{announcement.adjunct_url}",
                }
            )

    with open("cninfo_financials.csv", "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "股票代码",
                "公司名称",
                "报告类型",
                "报告标题",
                "公告日期",
                "营业收入",
                "营业利润",
                "资产总值",
                "报告链接",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
