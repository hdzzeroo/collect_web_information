"""
完整流程测试脚本 - 测试所有组件
运行: python test_full_flow.py

这个脚本会依次测试:
1. Web Crawler - 网页爬取
2. PDF Parser - PDF解析
3. LLM Extraction - LLM信息提取 (需要API Key)
4. Full Agent - 完整Agent工作流 (需要API Key)
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from datetime import datetime

# 添加当前目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv()


# ============================================================
# 测试1: Web Crawler
# ============================================================
async def test_web_crawler():
    """测试网页爬取"""
    print("\n" + "=" * 60)
    print("TEST 1: Web Crawler 网页爬取")
    print("=" * 60)

    from tools.web_crawler import WebCrawler

    test_urls = [
        "https://www.hal.ac.jp/tokyo/enter",
        "https://www.hal.ac.jp/tokyo/enter/daytime/ao",
    ]

    results = []

    async with WebCrawler() as crawler:
        for url in test_urls:
            print(f"\n[Testing] {url}")
            result = await crawler.fetch_page(url)

            if result['success']:
                print(f"  ✓ Success")
                print(f"  Title: {result.get('title', 'N/A')[:50]}")
                print(f"  Text: {len(result.get('text', ''))} chars")
                print(f"  Links: {len(result.get('links', []))}")

                # 查找入试相关链接
                admission_links = crawler.find_admission_links(result.get('links', []), url)
                print(f"  Admission links: {len(admission_links)}")

                results.append({
                    "url": url,
                    "success": True,
                    "title": result.get('title'),
                    "text_preview": result.get('text', '')[:500],
                    "links_count": len(result.get('links', [])),
                    "admission_links": admission_links[:5]
                })
            else:
                print(f"  ✗ Failed: {result.get('error')}")
                results.append({"url": url, "success": False, "error": result.get('error')})

    return results


# ============================================================
# 测试2: PDF Parser
# ============================================================
def test_pdf_parser():
    """测试PDF解析"""
    print("\n" + "=" * 60)
    print("TEST 2: PDF Parser PDF解析")
    print("=" * 60)

    from tools.pdf_parser import PDFParser

    parser = PDFParser()

    # 测试一个公开的PDF (如果有的话)
    # 这里用一个示例URL，实际使用时替换为真实的募集要項PDF
    test_pdf_url = "https://www.hal.ac.jp/osaka/pdf/nyugakuyoko.pdf"

    print(f"\n[Testing] {test_pdf_url}")
    result = parser.parse_pdf(test_pdf_url)

    if result['success']:
        print(f"  ✓ Success")
        print(f"  Text length: {len(result.get('text', ''))} chars")
        print(f"  Tables found: {result.get('table_count', 0)}")
        print(f"\n  Text preview (first 300 chars):")
        print(f"  {result.get('text', '')[:300]}...")
        return {"success": True, "text_length": len(result.get('text', ''))}
    else:
        print(f"  ✗ Failed: {result.get('error')}")
        print("  (This is OK if the PDF URL doesn't exist)")
        return {"success": False, "error": result.get('error')}


# ============================================================
# 测试3: LLM Extraction (需要API Key)
# ============================================================
async def test_llm_extraction():
    """测试LLM信息提取"""
    print("\n" + "=" * 60)
    print("TEST 3: LLM Extraction 信息提取")
    print("=" * 60)

    if not os.getenv("OPENAI_API_KEY"):
        print("  ⚠ Skipped: OPENAI_API_KEY not set")
        return {"skipped": True, "reason": "No API key"}

    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage
    from agents.prompts import SYSTEM_PROMPT, EXTRACTION_PROMPT

    # 先爬取一个页面
    from tools.web_crawler import WebCrawler

    print("\n[Step 1] Fetching page...")
    async with WebCrawler() as crawler:
        page_result = await crawler.fetch_page("https://www.hal.ac.jp/tokyo/enter/daytime/ao")

    if not page_result['success']:
        print(f"  ✗ Failed to fetch page: {page_result.get('error')}")
        return {"success": False, "error": "Page fetch failed"}

    print(f"  ✓ Page fetched: {len(page_result.get('text', ''))} chars")

    # 用LLM提取信息
    print("\n[Step 2] Extracting with LLM...")
    llm = ChatOpenAI(model="gpt-4o", temperature=0.1)

    prompt = EXTRACTION_PROMPT.format(
        source=page_result['url'],
        content=page_result['text'][:6000]
    )

    try:
        response = await llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt)
        ])

        print(f"  ✓ LLM response received")
        print(f"\n  Response preview:")
        print(f"  {response.content[:500]}...")

        # 尝试解析JSON
        import re
        json_match = re.search(r'\{[\s\S]*\}', response.content)
        if json_match:
            try:
                extracted = json.loads(json_match.group())
                print(f"\n  ✓ JSON parsed successfully")
                print(f"  Keys found: {list(extracted.keys())}")
                return {"success": True, "extracted": extracted}
            except json.JSONDecodeError:
                print(f"  ⚠ Could not parse JSON from response")
                return {"success": True, "raw_response": response.content[:1000]}

    except Exception as e:
        print(f"  ✗ LLM error: {e}")
        return {"success": False, "error": str(e)}


# ============================================================
# 测试4: Full Agent (需要API Key)
# ============================================================
async def test_full_agent():
    """测试完整Agent工作流"""
    print("\n" + "=" * 60)
    print("TEST 4: Full Agent 完整工作流")
    print("=" * 60)

    if not os.getenv("OPENAI_API_KEY"):
        print("  ⚠ Skipped: OPENAI_API_KEY not set")
        return {"skipped": True, "reason": "No API key"}

    from agents.graph import AdmissionExtractionAgent

    print("\n[Creating Agent...]")
    agent = AdmissionExtractionAgent(
        model_name="gpt-4o",
        max_iterations=5,  # 限制迭代次数以加快测试
        temperature=0.1
    )
    print("  ✓ Agent created")

    print("\n[Running extraction...]")
    print("  Target: https://www.hal.ac.jp/tokyo/enter")
    print("  Max iterations: 5")
    print("  (This may take 1-3 minutes...)\n")

    try:
        result = await agent.run("https://www.hal.ac.jp/tokyo/enter")

        if result:
            print("  ✓ Extraction complete!")
            print(f"\n  Result keys: {list(result.keys())}")

            # 保存结果
            output_dir = Path(__file__).parent / "output"
            output_dir.mkdir(exist_ok=True)
            output_file = output_dir / f"test_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            print(f"\n  Results saved to: {output_file}")
            return {"success": True, "result": result}
        else:
            print("  ⚠ No results extracted")
            return {"success": False, "error": "No results"}

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


# ============================================================
# 主函数
# ============================================================
async def main():
    print("=" * 60)
    print("ADMISSION AGENT - FULL TEST SUITE")
    print("入试信息提取Agent - 完整测试")
    print("=" * 60)

    results = {}

    # 测试1: Web Crawler
    results['web_crawler'] = await test_web_crawler()

    # 测试2: PDF Parser
    results['pdf_parser'] = test_pdf_parser()

    # 测试3: LLM Extraction
    results['llm_extraction'] = await test_llm_extraction()

    # 测试4: Full Agent (可选，耗时较长)
    print("\n" + "-" * 60)
    run_full_test = input("Run full agent test? (y/n, takes 1-3 min): ").strip().lower()
    if run_full_test == 'y':
        results['full_agent'] = await test_full_agent()
    else:
        print("  Skipped full agent test")
        results['full_agent'] = {"skipped": True, "reason": "User skipped"}

    # 总结
    print("\n" + "=" * 60)
    print("TEST SUMMARY 测试总结")
    print("=" * 60)

    for test_name, result in results.items():
        if isinstance(result, list):
            success_count = sum(1 for r in result if r.get('success'))
            print(f"  {test_name}: {success_count}/{len(result)} passed")
        elif isinstance(result, dict):
            if result.get('skipped'):
                print(f"  {test_name}: ⚠ Skipped ({result.get('reason')})")
            elif result.get('success'):
                print(f"  {test_name}: ✓ Passed")
            else:
                print(f"  {test_name}: ✗ Failed")

    print("\n" + "=" * 60)
    print("Test complete!")


if __name__ == "__main__":
    asyncio.run(main())
