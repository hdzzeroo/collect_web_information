"""
LangGraph Agent workflow for Japanese vocational school admission extraction.
日本专门学校入试信息提取的Agent工作流
"""

import json
import asyncio
from typing import TypedDict, List, Optional, Annotated, Any
from datetime import datetime

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages

from agents.prompts import (
    SYSTEM_PROMPT,
    PAGE_ANALYSIS_PROMPT,
    EXTRACTION_PROMPT,
    COMPLETENESS_CHECK_PROMPT,
    MERGE_RESULTS_PROMPT,
    LINK_EVALUATION_PROMPT
)
from tools.web_crawler import WebCrawler
from tools.pdf_parser import PDFParser
from models.schemas import VocationalSchoolAdmission, ExtractionMetadata


class AgentState(TypedDict):
    """Agent状态定义"""
    # 输入
    school_url: str
    school_name: Optional[str]

    # 探索状态
    visited_urls: List[str]
    pending_urls: List[str]
    current_url: Optional[str]

    # 提取结果
    extracted_data: List[dict]  # 各页面提取的数据
    page_contents: List[dict]   # 页面内容缓存
    pdf_results: List[dict]     # PDF解析结果

    # 控制状态
    is_complete: bool
    missing_fields: List[str]
    iteration_count: int
    max_iterations: int

    # 最终输出
    final_result: Optional[dict]

    # 消息历史
    messages: Annotated[list, add_messages]


class AdmissionExtractionAgent:
    """入试信息提取Agent"""

    def __init__(
        self,
        model_name: str = "gpt-4o",
        max_iterations: int = 15,
        temperature: float = 0.1
    ):
        self.llm = ChatOpenAI(model=model_name, temperature=temperature)
        self.crawler = WebCrawler()
        self.pdf_parser = PDFParser()
        self.max_iterations = max_iterations

        # 构建工作流图
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """构建LangGraph工作流"""
        workflow = StateGraph(AgentState)

        # 添加节点
        workflow.add_node("fetch_page", self.fetch_page_node)
        workflow.add_node("analyze_page", self.analyze_page_node)
        workflow.add_node("extract_info", self.extract_info_node)
        workflow.add_node("process_pdfs", self.process_pdfs_node)
        workflow.add_node("check_completeness", self.check_completeness_node)
        workflow.add_node("merge_results", self.merge_results_node)

        # 设置入口点
        workflow.set_entry_point("fetch_page")

        # 添加边
        workflow.add_edge("fetch_page", "analyze_page")
        workflow.add_edge("analyze_page", "extract_info")
        workflow.add_edge("extract_info", "process_pdfs")
        workflow.add_edge("process_pdfs", "check_completeness")

        # 条件边：决定是继续探索还是合并结果
        workflow.add_conditional_edges(
            "check_completeness",
            self._should_continue,
            {
                "continue": "fetch_page",
                "merge": "merge_results"
            }
        )

        workflow.add_edge("merge_results", END)

        return workflow.compile()

    def _should_continue(self, state: AgentState) -> str:
        """决定是否继续探索"""
        # 检查是否达到最大迭代次数
        if state["iteration_count"] >= state["max_iterations"]:
            return "merge"

        # 检查是否已完成
        if state["is_complete"]:
            return "merge"

        # 检查是否还有待访问的URL
        if not state["pending_urls"]:
            return "merge"

        return "continue"

    async def fetch_page_node(self, state: AgentState) -> AgentState:
        """获取页面内容"""
        # 获取下一个要访问的URL
        if state["current_url"] is None:
            current_url = state["school_url"]
        elif state["pending_urls"]:
            current_url = state["pending_urls"].pop(0)
        else:
            return state

        # 跳过已访问的URL
        if current_url in state["visited_urls"]:
            return state

        print(f"[Fetching] {current_url}")

        # 爬取页面
        async with WebCrawler() as crawler:
            result = await crawler.fetch_page(current_url)

        if result["success"]:
            state["page_contents"].append({
                "url": current_url,
                "title": result.get("title", ""),
                "text": result.get("text", ""),
                "links": result.get("links", []),
                "pdf_links": result.get("pdf_links", [])
            })
            state["visited_urls"].append(current_url)

        state["current_url"] = current_url
        state["iteration_count"] += 1

        return state

    async def analyze_page_node(self, state: AgentState) -> AgentState:
        """分析页面内容，决定下一步行动"""
        if not state["page_contents"]:
            return state

        current_page = state["page_contents"][-1]

        # 准备提示词
        prompt = PAGE_ANALYSIS_PROMPT.format(
            url=current_page["url"],
            title=current_page["title"],
            content=current_page["text"][:6000]  # 限制长度
        )

        # 调用LLM分析
        response = await self.llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt)
        ])

        try:
            # 解析响应
            analysis = self._parse_json_response(response.content)

            # 添加建议的链接到待访问队列
            if analysis.get("suggested_links_to_explore"):
                for link in analysis["suggested_links_to_explore"]:
                    if link not in state["visited_urls"] and link not in state["pending_urls"]:
                        state["pending_urls"].append(link)

            # 记录PDF链接
            if analysis.get("pdf_links_found"):
                current_page["pdf_links_to_process"] = analysis["pdf_links_found"]

        except Exception as e:
            print(f"Error analyzing page: {e}")

        return state

    async def extract_info_node(self, state: AgentState) -> AgentState:
        """从页面提取入试信息"""
        if not state["page_contents"]:
            return state

        current_page = state["page_contents"][-1]

        # 准备提示词
        prompt = EXTRACTION_PROMPT.format(
            source=current_page["url"],
            content=current_page["text"][:8000]
        )

        # 调用LLM提取
        response = await self.llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt)
        ])

        try:
            extracted = self._parse_json_response(response.content)
            extracted["source_url"] = current_page["url"]
            state["extracted_data"].append(extracted)
        except Exception as e:
            print(f"Error extracting info: {e}")

        return state

    async def process_pdfs_node(self, state: AgentState) -> AgentState:
        """处理PDF文档"""
        if not state["page_contents"]:
            return state

        current_page = state["page_contents"][-1]
        pdf_links = current_page.get("pdf_links", []) + current_page.get("pdf_links_to_process", [])

        for pdf_info in pdf_links[:3]:  # 限制PDF数量
            pdf_url = pdf_info if isinstance(pdf_info, str) else pdf_info.get("href", "")

            if not pdf_url or pdf_url in [p.get("url") for p in state["pdf_results"]]:
                continue

            print(f"[Processing PDF] {pdf_url}")

            try:
                result = self.pdf_parser.parse_pdf(pdf_url)
                if result["success"]:
                    # 用LLM提取PDF中的信息
                    prompt = EXTRACTION_PROMPT.format(
                        source=pdf_url,
                        content=result["text"][:10000]
                    )

                    response = await self.llm.ainvoke([
                        SystemMessage(content=SYSTEM_PROMPT),
                        HumanMessage(content=prompt)
                    ])

                    pdf_extracted = self._parse_json_response(response.content)
                    pdf_extracted["source_url"] = pdf_url
                    pdf_extracted["source_type"] = "pdf"

                    state["pdf_results"].append({
                        "url": pdf_url,
                        "extracted": pdf_extracted
                    })
                    state["extracted_data"].append(pdf_extracted)

            except Exception as e:
                print(f"Error processing PDF {pdf_url}: {e}")

        return state

    async def check_completeness_node(self, state: AgentState) -> AgentState:
        """检查信息完整性"""
        if not state["extracted_data"]:
            return state

        # 准备提示词
        prompt = COMPLETENESS_CHECK_PROMPT.format(
            extracted_data=json.dumps(state["extracted_data"], ensure_ascii=False, indent=2)[:5000],
            visited_urls="\n".join(state["visited_urls"])
        )

        # 调用LLM检查
        response = await self.llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt)
        ])

        try:
            check_result = self._parse_json_response(response.content)
            state["is_complete"] = check_result.get("is_complete", False)
            state["missing_fields"] = check_result.get("missing_critical_info", [])

            # 如果LLM建议继续探索，添加建议的搜索
            if check_result.get("should_continue_exploring") and check_result.get("suggested_searches"):
                # 可以基于建议生成新的URL（如果有站内搜索功能）
                pass

        except Exception as e:
            print(f"Error checking completeness: {e}")

        return state

    async def merge_results_node(self, state: AgentState) -> AgentState:
        """合并所有提取结果"""
        if not state["extracted_data"]:
            state["final_result"] = None
            return state

        # 准备提示词
        prompt = MERGE_RESULTS_PROMPT.format(
            all_extractions=json.dumps(state["extracted_data"], ensure_ascii=False, indent=2)
        )

        # 调用LLM合并
        response = await self.llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt)
        ])

        try:
            merged = self._parse_json_response(response.content)

            # 添加元数据
            merged["metadata"] = {
                "source_urls": state["visited_urls"],
                "extracted_at": datetime.now().isoformat(),
                "pages_visited": len(state["visited_urls"]),
                "pdfs_processed": len(state["pdf_results"]),
                "iterations": state["iteration_count"]
            }

            state["final_result"] = merged

        except Exception as e:
            print(f"Error merging results: {e}")
            # 如果合并失败，返回原始数据
            state["final_result"] = {
                "raw_extractions": state["extracted_data"],
                "metadata": {
                    "source_urls": state["visited_urls"],
                    "merge_error": str(e)
                }
            }

        return state

    def _parse_json_response(self, content: str) -> dict:
        """解析LLM返回的JSON"""
        # 尝试直接解析
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        # 尝试提取JSON块
        import re
        json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', content)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # 尝试找到JSON对象
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # 返回空字典作为后备
        return {}

    async def run(self, school_url: str, school_name: Optional[str] = None) -> dict:
        """运行Agent提取入试信息"""
        # 初始化状态
        initial_state: AgentState = {
            "school_url": school_url,
            "school_name": school_name,
            "visited_urls": [],
            "pending_urls": [],
            "current_url": None,
            "extracted_data": [],
            "page_contents": [],
            "pdf_results": [],
            "is_complete": False,
            "missing_fields": [],
            "iteration_count": 0,
            "max_iterations": self.max_iterations,
            "final_result": None,
            "messages": []
        }

        # 运行工作流
        final_state = await self.graph.ainvoke(initial_state)

        return final_state["final_result"]


# 便捷函数
async def extract_admission_info(school_url: str, model_name: str = "gpt-4o") -> dict:
    """提取学校入试信息的便捷函数"""
    agent = AdmissionExtractionAgent(model_name=model_name)
    return await agent.run(school_url)


if __name__ == "__main__":
    # 测试
    async def test():
        result = await extract_admission_info("https://www.hal.ac.jp/tokyo/enter")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    asyncio.run(test())
