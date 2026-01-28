"""
PDF Parser Tool - PDF文档解析工具
支持文本提取和表格数据提取
"""

import io
import re
import tempfile
from typing import Optional, List, Dict, Any
from pathlib import Path

import httpx
import fitz  # PyMuPDF
import pdfplumber
from langchain_core.tools import tool


class PDFParser:
    """PDF文档解析器"""

    def __init__(self):
        self.http_client = httpx.Client(
            timeout=60.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "ja-JP,ja;q=0.9"
            }
        )

    def download_pdf(self, url: str) -> Optional[bytes]:
        """下载PDF文件"""
        try:
            response = self.http_client.get(url)
            response.raise_for_status()

            # 检查是否为PDF
            content_type = response.headers.get("content-type", "")
            if "pdf" not in content_type.lower() and not url.lower().endswith(".pdf"):
                # 尝试检查内容头部
                if not response.content[:4] == b"%PDF":
                    return None

            return response.content
        except Exception as e:
            print(f"Error downloading PDF: {e}")
            return None

    def extract_text_pymupdf(self, pdf_content: bytes) -> str:
        """使用PyMuPDF提取文本（速度快）"""
        try:
            doc = fitz.open(stream=pdf_content, filetype="pdf")
            text_parts = []

            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                if text.strip():
                    text_parts.append(f"--- Page {page_num + 1} ---\n{text}")

            doc.close()
            return "\n\n".join(text_parts)
        except Exception as e:
            return f"Error extracting text with PyMuPDF: {e}"

    def extract_tables_pdfplumber(self, pdf_content: bytes) -> List[Dict[str, Any]]:
        """使用pdfplumber提取表格数据"""
        tables = []

        try:
            with pdfplumber.open(io.BytesIO(pdf_content)) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    page_tables = page.extract_tables()

                    for table_idx, table in enumerate(page_tables):
                        if table and len(table) > 1:  # 至少有表头和一行数据
                            tables.append({
                                "page": page_num + 1,
                                "table_index": table_idx,
                                "data": table,
                                "rows": len(table),
                                "cols": len(table[0]) if table else 0
                            })
        except Exception as e:
            print(f"Error extracting tables: {e}")

        return tables

    def format_table_as_text(self, table_data: List[List[str]]) -> str:
        """将表格数据格式化为文本"""
        if not table_data:
            return ""

        # 清理单元格数据
        cleaned = []
        for row in table_data:
            cleaned_row = []
            for cell in row:
                if cell is None:
                    cleaned_row.append("")
                else:
                    # 清理换行和多余空格
                    cell_text = str(cell).replace("\n", " ").strip()
                    cleaned_row.append(cell_text)
            cleaned.append(cleaned_row)

        # 计算每列最大宽度
        col_widths = []
        for col_idx in range(len(cleaned[0])):
            max_width = 0
            for row in cleaned:
                if col_idx < len(row):
                    max_width = max(max_width, len(row[col_idx]))
            col_widths.append(min(max_width, 30))  # 限制最大宽度

        # 格式化输出
        lines = []
        for row_idx, row in enumerate(cleaned):
            cells = []
            for col_idx, cell in enumerate(row):
                width = col_widths[col_idx] if col_idx < len(col_widths) else 20
                cells.append(cell[:width].ljust(width))
            lines.append(" | ".join(cells))

            # 在表头后添加分隔线
            if row_idx == 0:
                separator = "-+-".join("-" * w for w in col_widths)
                lines.append(separator)

        return "\n".join(lines)

    def parse_pdf(self, url_or_path: str) -> Dict[str, Any]:
        """
        解析PDF文件

        Args:
            url_or_path: PDF的URL或本地路径

        Returns:
            包含文本内容和表格数据的字典
        """
        # 判断是URL还是本地路径
        if url_or_path.startswith(("http://", "https://")):
            pdf_content = self.download_pdf(url_or_path)
            if pdf_content is None:
                return {
                    "success": False,
                    "error": "Failed to download PDF",
                    "url": url_or_path
                }
        else:
            try:
                with open(url_or_path, "rb") as f:
                    pdf_content = f.read()
            except Exception as e:
                return {
                    "success": False,
                    "error": f"Failed to read PDF: {e}",
                    "path": url_or_path
                }

        # 提取文本
        text_content = self.extract_text_pymupdf(pdf_content)

        # 提取表格
        tables = self.extract_tables_pdfplumber(pdf_content)

        # 格式化表格
        formatted_tables = []
        for table in tables:
            formatted = self.format_table_as_text(table["data"])
            formatted_tables.append({
                "page": table["page"],
                "formatted": formatted,
                "raw": table["data"]
            })

        return {
            "success": True,
            "source": url_or_path,
            "text": text_content,
            "tables": formatted_tables,
            "table_count": len(tables)
        }

    def extract_admission_info_from_pdf(self, pdf_content: bytes) -> Dict[str, Any]:
        """
        从PDF中提取入试相关信息的结构化数据

        Returns:
            提取的结构化信息
        """
        text = self.extract_text_pymupdf(pdf_content)
        tables = self.extract_tables_pdfplumber(pdf_content)

        # 尝试识别入试类型
        admission_types = []
        type_patterns = [
            r"AO入試", r"推薦入試", r"一般入試", r"社会人入試",
            r"留学生入試", r"自己推薦", r"指定校推薦", r"公募推薦"
        ]
        for pattern in type_patterns:
            if re.search(pattern, text):
                admission_types.append(pattern)

        # 尝试提取日期
        dates = re.findall(r"(\d{4}年\d{1,2}月\d{1,2}日|\d{1,2}月\d{1,2}日)", text)

        # 尝试提取金额
        fees = re.findall(r"(\d{1,3}(?:,\d{3})*)\s*円", text)

        return {
            "detected_admission_types": admission_types,
            "detected_dates": dates[:20],  # 限制数量
            "detected_fees": [int(f.replace(",", "")) for f in fees[:10]],
            "text_preview": text[:2000],
            "table_count": len(tables)
        }


# LangChain Tool wrapper
def create_pdf_parser_tool():
    """创建LangChain兼容的PDF解析工具"""

    parser = PDFParser()

    @tool
    def parse_pdf_document(url: str) -> str:
        """
        解析PDF文档，提取文本内容和表格数据。
        适用于日本学校的募集要項PDF等文档。

        Args:
            url: PDF文件的URL地址

        Returns:
            包含PDF文本内容和表格信息的字符串
        """
        result = parser.parse_pdf(url)

        if not result["success"]:
            return f"Error parsing PDF: {result.get('error', 'Unknown error')}"

        output_parts = [
            f"=== PDF Content from: {result['source']} ===",
            "",
            "=== Text Content ===",
            result["text"][:10000],  # 限制文本长度
        ]

        if result["tables"]:
            output_parts.append(f"\n=== Found {result['table_count']} tables ===")
            for i, table in enumerate(result["tables"][:5]):  # 限制表格数量
                output_parts.append(f"\n--- Table {i+1} (Page {table['page']}) ---")
                output_parts.append(table["formatted"])

        return "\n".join(output_parts)

    return parse_pdf_document


if __name__ == "__main__":
    # 测试
    parser = PDFParser()

    # 测试URL（示例）
    test_url = "https://www.hal.ac.jp/tokyo/pdf/bosyu.pdf"
    result = parser.parse_pdf(test_url)

    if result["success"]:
        print(f"Text length: {len(result['text'])}")
        print(f"Tables found: {result['table_count']}")
        print("\nText preview:")
        print(result["text"][:1000])
    else:
        print(f"Error: {result['error']}")
