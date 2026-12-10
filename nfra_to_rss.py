#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
抓取 NFRA（国家金融监督管理总局）官网后台 JSON API，生成标准 RSS 文件。
GRCX 无法直接读网页，但能读 RSS；本脚本在 GitHub Actions 里先跑一次，
把 NFRA 的 News / Rules 两个栏目转成 RSS，再由本地 HTTP server 提供给 GRCX。

无需第三方库，只用 Python 标准库。
"""
import json
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

API = "https://www.nfra.gov.cn/cbircweb/DocInfo/SelectDocByItemIdAndChild"
DETAIL = "https://www.nfra.gov.cn/en/view/pages/ItemDetail.html?docId={doc_id}&itemId={item_id}&generaltype=0"
FEEDS = {
    "nfra-news.xml": (980, "NFRA - News and Events"),
    "nfra-rules.xml": (981, "NFRA - Rules and Regulations"),
}
OUT = Path("nfra-rss")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; GRCX/0.1)",
    "Referer": "https://www.nfra.gov.cn/",
}
PAGE_SIZE = 18  # 每类抓最近 18 条，足以覆盖每日新增


def fetch(item_id: int, n: int = PAGE_SIZE):
    url = f"{API}?itemId={item_id}&pageSize={n}&pageIndex=1"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("rptCode") != 200:
        raise RuntimeError(f"NFRA API error for itemId={item_id}: {data.get('msg')}")
    return data.get("data", {}).get("rows", [])


def build_rss(rows, item_id: int, title: str) -> str:
    items = []
    for row in rows:
        doc_id = row.get("docId")
        if not doc_id:
            continue
        t = row.get("docTitle") or row.get("docSubtitle") or "(untitled)"
        date = row.get("publishDate", "")
        link = DETAIL.format(doc_id=doc_id, item_id=item_id)
        summary = row.get("docSummary") or t
        items.append(
            "    <item>\n"
            f"      <title>{escape(t)}</title>\n"
            f"      <link>{escape(link)}</link>\n"
            f"      <guid isPermaLink=\"true\">{escape(link)}</guid>\n"
            f"      <pubDate>{escape(date)}</pubDate>\n"
            f"      <description>{escape(summary)}</description>\n"
            "    </item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        f"    <title>{escape(title)}</title>\n"
        "    <link>https://www.nfra.gov.cn/en/</link>\n"
        f"    <description>{escape(title)}</description>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


def main():
    OUT.mkdir(exist_ok=True)
    for filename, (item_id, title) in FEEDS.items():
        rows = fetch(item_id)
        (OUT / filename).write_text(build_rss(rows, item_id, title), encoding="utf-8")
        print(f"[OK] {filename}: {len(rows)} items (itemId={item_id})")


if __name__ == "__main__":
    main()
