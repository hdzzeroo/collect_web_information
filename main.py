"""
Japanese Vocational School Admission Information Extraction Agent
日本专门学校入试信息提取Agent - 主入口

Usage:
    python main.py <school_url>
    python main.py https://www.hal.ac.jp/tokyo

Environment Variables:
    OPENAI_API_KEY: Your OpenAI API key
"""

import asyncio
import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from agents import AdmissionExtractionAgent, extract_admission_info
from models import VocationalSchoolAdmission


def setup_environment():
    """设置环境变量"""
    load_dotenv()

    if not os.getenv("OPENAI_API_KEY"):
        print("Warning: OPENAI_API_KEY not found in environment.")
        print("Please set it in .env file or as environment variable.")
        return False
    return True


async def main(
    school_url: str,
    output_file: Optional[str] = None,
    model_name: str = "gpt-4o",
    max_iterations: int = 15,
    verbose: bool = True
):
    """
    主函数 - 提取学校入试信息

    Args:
        school_url: 学校官网URL
        output_file: 输出文件路径 (可选)
        model_name: 使用的模型名称
        max_iterations: 最大迭代次数
        verbose: 是否输出详细信息
    """
    if verbose:
        print("=" * 60)
        print("Japanese Vocational School Admission Extraction Agent")
        print("日本专门学校入试信息提取Agent")
        print("=" * 60)
        print(f"\nTarget URL: {school_url}")
        print(f"Model: {model_name}")
        print(f"Max Iterations: {max_iterations}")
        print("\nStarting extraction...\n")

    # 创建Agent
    agent = AdmissionExtractionAgent(
        model_name=model_name,
        max_iterations=max_iterations
    )

    # 运行提取
    try:
        result = await agent.run(school_url)
    except Exception as e:
        print(f"\nError during extraction: {e}")
        return None

    if result is None:
        print("\nNo results extracted.")
        return None

    # 输出结果
    if verbose:
        print("\n" + "=" * 60)
        print("EXTRACTION RESULTS")
        print("=" * 60)

    result_json = json.dumps(result, ensure_ascii=False, indent=2)

    if verbose:
        print(result_json)

    # 保存到文件
    if output_file:
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(result_json)
        print(f"\nResults saved to: {output_path}")
    else:
        # 自动生成输出文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        from urllib.parse import urlparse
        domain = urlparse(school_url).netloc.replace(".", "_")
        auto_output = f"output/admission_{domain}_{timestamp}.json"

        output_path = Path(auto_output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(result_json)
        print(f"\nResults auto-saved to: {output_path}")

    return result


def cli():
    """命令行接口"""
    parser = argparse.ArgumentParser(
        description="Extract admission information from Japanese vocational school websites"
    )
    parser.add_argument(
        "url",
        help="School website URL (e.g., https://www.hal.ac.jp/tokyo)"
    )
    parser.add_argument(
        "-o", "--output",
        help="Output JSON file path"
    )
    parser.add_argument(
        "-m", "--model",
        default="gpt-4o",
        help="OpenAI model to use (default: gpt-4o)"
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=15,
        help="Maximum number of pages to visit (default: 15)"
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Suppress verbose output"
    )

    args = parser.parse_args()

    # 设置环境
    if not setup_environment():
        return

    # 运行
    asyncio.run(main(
        school_url=args.url,
        output_file=args.output,
        model_name=args.model,
        max_iterations=args.max_iterations,
        verbose=not args.quiet
    ))


if __name__ == "__main__":
    cli()
