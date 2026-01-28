"""
Web Crawler Tool - 网页爬取工具
使用 Playwright 支持 JavaScript 渲染的页面
"""

import asyncio
import re
from typing import Optional, List, Dict, Any
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, Page, Browser
from langchain_core.tools import tool


class WebCrawler:
    """网页爬取器，支持JavaScript渲染"""

    def __init__(self, headless: bool = True, timeout: int = 60000):
        self.headless = headless
        self.timeout = timeout
        self._browser: Optional[Browser] = None
        self._playwright = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def start(self):
        """启动浏览器"""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)

    async def close(self):
        """关闭浏览器"""
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def fetch_page(self, url: str, wait_for_selector: Optional[str] = None) -> Dict[str, Any]:
        """
        获取页面内容

        Args:
            url: 目标URL
            wait_for_selector: 等待特定元素出现

        Returns:
            包含HTML内容、文本内容和链接的字典
        """
        if not self._browser:
            await self.start()

        page = await self._browser.new_page()

        try:
            # 设置日语支持的User-Agent
            await page.set_extra_http_headers({
                "Accept-Language": "ja-JP,ja;q=0.9,en-US;q=0.8,en;q=0.7"
            })

            # 使用 domcontentloaded 而不是 networkidle，更快更可靠
            await page.goto(url, timeout=self.timeout, wait_until="domcontentloaded")
            # 额外等待一小段时间让JS执行
            await page.wait_for_timeout(2000)

            if wait_for_selector:
                await page.wait_for_selector(wait_for_selector, timeout=self.timeout)

            # 获取HTML内容
            html_content = await page.content()

            # 获取纯文本内容
            text_content = await page.evaluate("() => document.body.innerText")

            # 获取页面标题
            title = await page.title()

            # 提取所有链接
            links = await self._extract_links(page, url)

            # 检测PDF链接
            pdf_links = [link for link in links if link.get("href", "").lower().endswith(".pdf")]

            return {
                "url": url,
                "title": title,
                "html": html_content,
                "text": text_content,
                "links": links,
                "pdf_links": pdf_links,
                "success": True
            }

        except Exception as e:
            return {
                "url": url,
                "error": str(e),
                "success": False
            }
        finally:
            await page.close()

    async def _extract_links(self, page: Page, base_url: str) -> List[Dict[str, str]]:
        """提取页面中的所有链接"""
        links = await page.evaluate("""
            () => {
                const links = [];
                document.querySelectorAll('a[href]').forEach(a => {
                    links.push({
                        href: a.href,
                        text: a.innerText.trim(),
                        title: a.title || ''
                    });
                });
                return links;
            }
        """)

        # 过滤并规范化链接
        filtered_links = []
        seen_hrefs = set()

        for link in links:
            href = link.get("href", "")
            if href and href not in seen_hrefs:
                # 跳过javascript:和mailto:链接
                if href.startswith(("javascript:", "mailto:", "tel:", "#")):
                    continue
                seen_hrefs.add(href)
                filtered_links.append(link)

        return filtered_links

    def extract_text_content(self, html: str) -> str:
        """从HTML提取干净的文本内容"""
        soup = BeautifulSoup(html, "lxml")

        # 移除script和style标签
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        # 获取文本
        text = soup.get_text(separator="\n", strip=True)

        # 清理多余空行
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        return "\n".join(lines)

    def find_admission_links(self, links: List[Dict[str, str]], base_url: str) -> List[Dict[str, str]]:
        """
        识别与入试相关的链接

        Args:
            links: 链接列表
            base_url: 基础URL用于判断是否同一站点

        Returns:
            入试相关链接列表
        """
        # 入试相关关键词（日语）
        admission_keywords = [
            "入試", "入学", "募集", "出願", "選考", "受験",
            "願書", "試験", "入試情報", "募集要項", "入学案内",
            "アドミッション", "admission", "エントリー", "AO",
            "推薦", "一般入試", "社会人入試", "留学生"
        ]

        # 排除关键词
        exclude_keywords = [
            "ログイン", "login", "お問い合わせ", "contact",
            "プライバシー", "privacy", "サイトマップ", "sitemap"
        ]

        base_domain = urlparse(base_url).netloc
        relevant_links = []

        for link in links:
            href = link.get("href", "")
            text = link.get("text", "").lower()
            title = link.get("title", "").lower()
            combined_text = f"{text} {title}"

            # 检查是否同一站点
            link_domain = urlparse(href).netloc
            if link_domain and link_domain != base_domain:
                continue

            # 检查是否包含排除关键词
            if any(kw.lower() in combined_text for kw in exclude_keywords):
                continue

            # 检查是否包含入试关键词
            if any(kw.lower() in combined_text or kw.lower() in href.lower()
                   for kw in admission_keywords):
                relevant_links.append(link)

        return relevant_links


# LangChain Tool wrapper
def create_crawler_tool():
    """创建LangChain兼容的爬虫工具"""

    crawler = WebCrawler()

    @tool
    async def crawl_webpage(url: str) -> str:
        """
        爬取网页内容，返回页面文本和链接信息。
        支持JavaScript渲染的页面。

        Args:
            url: 要爬取的网页URL

        Returns:
            包含页面文本内容和链接信息的字符串
        """
        async with WebCrawler() as crawler:
            result = await crawler.fetch_page(url)

            if not result["success"]:
                return f"Error fetching {url}: {result.get('error', 'Unknown error')}"

            # 格式化输出
            output_parts = [
                f"=== Page: {result['title']} ===",
                f"URL: {result['url']}",
                "",
                "=== Content ===",
                result["text"][:8000],  # 限制文本长度
                "",
                f"=== Found {len(result['links'])} links ===",
            ]

            # 添加入试相关链接
            admission_links = crawler.find_admission_links(result["links"], url)
            if admission_links:
                output_parts.append("\n=== Admission Related Links ===")
                for link in admission_links[:20]:  # 限制链接数量
                    output_parts.append(f"- {link['text']}: {link['href']}")

            # 添加PDF链接
            if result["pdf_links"]:
                output_parts.append("\n=== PDF Links ===")
                for pdf in result["pdf_links"][:10]:
                    output_parts.append(f"- {pdf['text']}: {pdf['href']}")

            return "\n".join(output_parts)

    return crawl_webpage


# 同步版本的工具函数（用于简单场景）
def crawl_sync(url: str, headless: bool = True) -> Dict[str, Any]:
    """同步版本的网页爬取"""
    async def _crawl():
        async with WebCrawler(headless=headless) as crawler:
            return await crawler.fetch_page(url)

    return asyncio.run(_crawl())


if __name__ == "__main__":
    # 测试
    async def test():
        async with WebCrawler() as crawler:
            result = await crawler.fetch_page("https://www.hal.ac.jp/tokyo/enter")
            print(f"Title: {result.get('title')}")
            print(f"Success: {result.get('success')}")
            if result["success"]:
                admission_links = crawler.find_admission_links(result["links"], result["url"])
                print(f"\nFound {len(admission_links)} admission-related links:")
                for link in admission_links[:10]:
                    print(f"  - {link['text']}: {link['href']}")

    asyncio.run(test())
