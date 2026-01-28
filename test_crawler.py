"""
测试脚本 - 测试网页爬取功能
运行: python test_crawler.py
"""

import asyncio
import sys
from pathlib import Path

# 添加当前目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent))

from tools.web_crawler import WebCrawler


async def test_crawler():
    """测试网页爬取"""
    print("=" * 60)
    print("Testing Web Crawler")
    print("=" * 60)

    url = "https://www.hal.ac.jp/tokyo/enter"
    print(f"\nTarget URL: {url}")
    print("Fetching page...\n")

    async with WebCrawler() as crawler:
        result = await crawler.fetch_page(url)

        print(f"Success: {result['success']}")

        if not result['success']:
            print(f"Error: {result.get('error', 'Unknown error')}")
            return

        print(f"Title: {result.get('title', 'N/A')}")
        print(f"Text length: {len(result.get('text', ''))} characters")
        print(f"Links found: {len(result.get('links', []))}")
        print(f"PDF links: {len(result.get('pdf_links', []))}")

        # 查找入试相关链接
        admission_links = crawler.find_admission_links(result.get('links', []), url)
        print(f"\nAdmission-related links: {len(admission_links)}")

        for link in admission_links[:10]:
            print(f"  - {link['text'][:30]}: {link['href']}")

        if result.get('pdf_links'):
            print(f"\nPDF links found:")
            for pdf in result['pdf_links'][:5]:
                print(f"  - {pdf.get('text', 'N/A')[:30]}: {pdf.get('href', 'N/A')}")


if __name__ == "__main__":
    asyncio.run(test_crawler())
