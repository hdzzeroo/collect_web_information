"""
批量提取脚本 - 从网页直接提取入试信息
运行: python batch_extract.py --limit 10
     python batch_extract.py --llm --limit 5

只处理 is_page_info=True 的网页，不处理PDF
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv()

from tools.web_crawler import WebCrawler


async def fetch_pages(urls: List[str]) -> List[Dict[str, Any]]:
    """批量爬取页面"""
    results = []

    async with WebCrawler() as crawler:
        for i, url in enumerate(urls):
            print(f"  [{i+1}/{len(urls)}] {url[:70]}...")
            try:
                result = await crawler.fetch_page(url)
                if result['success']:
                    results.append({
                        'url': url,
                        'title': result.get('title', ''),
                        'text': result.get('text', ''),
                        'success': True
                    })
                else:
                    print(f"      Failed: {result.get('error', 'Unknown')[:50]}")
                    results.append({'url': url, 'success': False, 'error': result.get('error')})
            except Exception as e:
                print(f"      Error: {str(e)[:50]}")
                results.append({'url': url, 'success': False, 'error': str(e)})

    return results


async def extract_with_llm(pages: List[Dict], school_domain: str) -> Dict[str, Any]:
    """使用LLM从多个页面提取结构化信息"""
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage
    from agents.prompts import SYSTEM_PROMPT, EXTRACTION_PROMPT

    # 合并所有页面文本
    combined_text = ""
    for page in pages:
        if page['success']:
            combined_text += f"\n\n=== {page['title']} ===\n{page['text']}"

    if not combined_text.strip():
        return {"error": "No content to extract"}

    llm = ChatOpenAI(model="gpt-4o", temperature=0.1)

    prompt = EXTRACTION_PROMPT.format(
        source=school_domain,
        content=combined_text[:15000]  # 限制token
    )

    try:
        response = await llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt)
        ])

        # 解析JSON
        import re
        json_match = re.search(r'\{[\s\S]*\}', response.content)
        if json_match:
            return json.loads(json_match.group())
        return {"raw_response": response.content[:2000]}
    except Exception as e:
        return {"error": str(e)}


async def process_school(school_id: int, urls: List[str], domain: str, use_llm: bool = False) -> Dict:
    """处理单个学校"""
    print(f"\n[School {school_id}] {domain} ({len(urls)} pages)")

    # 爬取页面
    pages = await fetch_pages(urls)
    successful = [p for p in pages if p['success']]
    print(f"  Fetched: {len(successful)}/{len(pages)} pages")

    result = {
        'school_id': school_id,
        'domain': domain,
        'urls': urls,
        'pages_fetched': len(successful),
        'pages_total': len(pages),
        'page_contents': [{'url': p['url'], 'title': p['title'], 'text_length': len(p.get('text', ''))}
                         for p in successful],
        'extracted_at': datetime.now().isoformat()
    }

    # LLM提取
    if use_llm and successful:
        print(f"  Extracting with LLM...")
        structured = await extract_with_llm(successful, domain)
        result['structured_data'] = structured
        if 'error' not in structured:
            print(f"  ✓ Extraction successful")
        else:
            print(f"  ✗ Extraction failed: {structured.get('error', '')[:50]}")

    # 保存原始文本（供后续分析）
    result['raw_texts'] = [{'url': p['url'], 'text': p['text']} for p in successful]

    return result


async def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=5, help="处理学校数量")
    parser.add_argument("--llm", action="store_true", help="使用LLM提取结构化数据")
    parser.add_argument("--school", type=int, help="只处理指定school ID")
    args = parser.parse_args()

    # 读取CSV
    csv_path = Path(__file__).parent.parent / "vocational.csv"
    df = pd.read_csv(csv_path)

    # 只筛选 is_page_info=True 的页面
    df_pages = df[df['is_page_info'] == True]
    print(f"Total page URLs: {len(df_pages)}")
    print(f"Total schools: {df_pages['row_id'].nunique()}")

    # 按学校分组
    schools = {}
    for row_id, group in df_pages.groupby('row_id'):
        urls = group['url'].tolist()
        from urllib.parse import urlparse
        domain = urlparse(urls[0]).netloc
        schools[row_id] = {'urls': urls, 'domain': domain}

    # 确定要处理的学校
    if args.school:
        school_ids = [args.school] if args.school in schools else []
    else:
        school_ids = list(schools.keys())[:args.limit]

    if not school_ids:
        print("No schools to process")
        return

    print(f"\n{'='*60}")
    print(f"Processing {len(school_ids)} schools")
    print(f"LLM extraction: {'Yes' if args.llm else 'No'}")
    if args.llm and not os.getenv("OPENAI_API_KEY"):
        print("Warning: OPENAI_API_KEY not set, LLM extraction will fail")
    print(f"{'='*60}")

    # 批量处理
    all_results = []
    for school_id in school_ids:
        info = schools[school_id]
        result = await process_school(
            school_id,
            info['urls'],
            info['domain'],
            use_llm=args.llm
        )
        all_results.append(result)

    # 保存结果
    output_dir = Path(__file__).parent / "output"
    output_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"batch_{timestamp}.json"

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    print(f"\n{'='*60}")
    print(f"DONE! Results saved to: {output_file}")
    print(f"Schools processed: {len(all_results)}")
    total_pages = sum(r['pages_fetched'] for r in all_results)
    print(f"Total pages fetched: {total_pages}")


if __name__ == "__main__":
    asyncio.run(main())
