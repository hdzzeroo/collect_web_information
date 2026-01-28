"""
完整提取脚本 - 提取学校入试信息
运行: python run_extraction.py <school_url>
示例: python run_extraction.py https://www.hal.ac.jp/tokyo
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


def check_environment():
    """检查环境配置"""
    load_dotenv()

    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY not found!")
        print("\nPlease set it in one of these ways:")
        print("1. Create .env file with: OPENAI_API_KEY=your-key-here")
        print("2. Export in terminal: export OPENAI_API_KEY=your-key-here")
        return False
    return True


async def run_extraction(school_url: str, max_iterations: int = 10):
    """运行完整的入试信息提取"""
    from agents.graph import AdmissionExtractionAgent

    print("=" * 60)
    print("Japanese Vocational School Admission Extraction")
    print("日本专门学校入试信息提取")
    print("=" * 60)
    print(f"\nTarget: {school_url}")
    print(f"Max iterations: {max_iterations}")
    print("\nStarting extraction...\n")

    # 创建Agent
    agent = AdmissionExtractionAgent(
        model_name="gpt-4o",
        max_iterations=max_iterations,
        temperature=0.1
    )

    # 运行提取
    try:
        result = await agent.run(school_url)
    except Exception as e:
        print(f"\nError during extraction: {e}")
        import traceback
        traceback.print_exc()
        return None

    if result is None:
        print("\nNo results extracted.")
        return None

    # 输出结果
    print("\n" + "=" * 60)
    print("EXTRACTION RESULTS")
    print("=" * 60)

    result_json = json.dumps(result, ensure_ascii=False, indent=2)
    print(result_json)

    # 保存到文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    from urllib.parse import urlparse
    domain = urlparse(school_url).netloc.replace(".", "_")

    output_dir = Path(__file__).parent / "output"
    output_dir.mkdir(exist_ok=True)

    output_file = output_dir / f"admission_{domain}_{timestamp}.json"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(result_json)

    print(f"\nResults saved to: {output_file}")
    return result


def main():
    # 检查命令行参数
    if len(sys.argv) < 2:
        print("Usage: python run_extraction.py <school_url> [max_iterations]")
        print("Example: python run_extraction.py https://www.hal.ac.jp/tokyo 10")
        sys.exit(1)

    school_url = sys.argv[1]
    max_iterations = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    # 检查环境
    if not check_environment():
        sys.exit(1)

    # 运行提取
    asyncio.run(run_extraction(school_url, max_iterations))


if __name__ == "__main__":
    main()
