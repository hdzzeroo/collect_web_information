# Admission Agent

日本专门学校入试信息自动提取系统

一个基于 LangGraph + GPT-4o 的智能 Agent 系统，能够自动从日本专门学校（职业学校）网站抓取并提取结构化的招生信息。

## 功能特点

- **智能网页爬取** - 使用 Playwright 支持 JavaScript 渲染页面，自动发现入试相关链接
- **PDF 文档解析** - 自动下载和解析招生要项 PDF，支持表格提取
- **LLM 信息提取** - 使用 GPT-4o 理解日语内容，提取结构化数据
- **完整性检查** - 自动验证信息是否完整，决定是否继续探索更多页面
- **批量处理** - 支持多所学校的批量信息提取

## 技术栈

| 类别 | 技术 |
|------|------|
| AI 框架 | LangChain, LangGraph |
| LLM | OpenAI GPT-4o |
| 网页爬虫 | Playwright, BeautifulSoup4 |
| PDF 解析 | PyMuPDF, pdfplumber |
| 数据验证 | Pydantic |

## 安装

### 1. 克隆项目

```bash
git clone <repository-url>
cd admission_agent
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 安装 Playwright 浏览器

```bash
playwright install chromium
```

### 4. 配置环境变量

创建 `.env` 文件：

```env
OPENAI_API_KEY=your-openai-api-key
```

## 使用方法

### CLI 命令行

```bash
# 基本用法
python main.py <学校URL>

# 完整参数
python main.py https://www.hal.ac.jp/tokyo \
    -o output.json \
    -m gpt-4o \
    --max-iterations 15 \
    -q
```

**参数说明：**

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `url` | 学校网站 URL | 必填 |
| `-o, --output` | 输出文件路径 | 自动生成 |
| `-m, --model` | LLM 模型 | gpt-4o |
| `--max-iterations` | 最大访问页面数 | 15 |
| `-q, --quiet` | 静默模式 | False |

### 脚本方式

```bash
# 单个学校提取
python run_extraction.py https://www.example-school.ac.jp

# 批量提取
python batch_extract.py --limit 10
```

### Python API

```python
from agents import AdmissionExtractionAgent

# 创建 Agent
agent = AdmissionExtractionAgent(
    model_name="gpt-4o",
    max_iterations=15,
    temperature=0.1
)

# 运行提取
result = await agent.run("https://www.hal.ac.jp/tokyo")
```

### Jupyter Notebook

打开 `demo.ipynb` 进行交互式测试，可以分步运行：
1. 测试网页爬虫
2. 测试 PDF 解析
3. 运行完整提取流程

## 项目结构

```
admission_agent/
├── agents/                    # Agent 核心模块
│   ├── __init__.py
│   ├── graph.py              # LangGraph 工作流定义
│   └── prompts/
│       └── __init__.py       # LLM 提示词模板
│
├── models/                    # 数据模型
│   ├── __init__.py
│   └── schemas.py            # Pydantic Schema 定义
│
├── tools/                     # 工具模块
│   ├── __init__.py
│   ├── web_crawler.py        # 网页爬虫 (Playwright)
│   └── pdf_parser.py         # PDF 解析器
│
├── output/                    # 输出结果目录
├── main.py                    # CLI 入口
├── run_extraction.py          # 提取脚本
├── batch_extract.py           # 批量提取脚本
├── demo.ipynb                 # 演示 Notebook
├── requirements.txt           # 依赖列表
└── .env                       # 环境变量配置
```

## 工作流程

```
┌─────────────┐    ┌──────────────┐    ┌──────────────┐
│ fetch_page  │ -> │ analyze_page │ -> │ extract_info │
└─────────────┘    └──────────────┘    └──────────────┘
                                              │
                                              v
┌───────────────┐    ┌────────────────────┐    ┌──────────────┐
│ merge_results │ <- │ check_completeness │ <- │ process_pdfs │
└───────────────┘    └────────────────────┘    └──────────────┘
       │                      │
       v                      v
     [END]              [继续探索更多链接]
```

**节点说明：**

1. **fetch_page** - 获取页面内容（支持 JS 渲染）
2. **analyze_page** - 分析页面，识别入试相关链接
3. **extract_info** - 使用 LLM 提取结构化信息
4. **process_pdfs** - 下载并解析 PDF 文档
5. **check_completeness** - 检查信息是否完整
6. **merge_results** - 合并多页面/文档的信息

## 提取的数据结构

```json
{
  "school_info": {
    "name": "学校名称",
    "address": "地址",
    "phone": "电话",
    "email": "邮箱"
  },
  "admission_methods": [
    {
      "method_type": "AO入試 / 推薦入試 / 一般入試",
      "method_name": "具体名称",
      "target_students": ["对象学生"],
      "application_period": {
        "start": "出愿开始日期",
        "end": "出愿截止日期"
      },
      "exam_dates": ["考试日期"],
      "exam_content": ["面接", "書類審査", "筆記試験"],
      "required_documents": ["入学願書", "卒業証明書"],
      "fees": {
        "application_fee": 20000,
        "admission_fee": 200000,
        "tuition_annual": 1000000,
        "facility_fee": 200000
      },
      "requirements": "出愿资格",
      "benefits": "特典/减免"
    }
  ],
  "international_student": {
    "available": true,
    "japanese_requirement": "JLPT N2以上",
    "visa_support": true,
    "scholarship_info": "奖学金信息"
  },
  "metadata": {
    "source_urls": ["信息来源URL"],
    "extracted_at": "2026-01-13T20:00:00",
    "pages_visited": 5,
    "pdfs_processed": 2
  }
}
```

## 入试类型说明

| 类型 | 日语 | 说明 |
|------|------|------|
| AO 入试 | AO入試 | 综合评价，重视面试和个人陈述 |
| 推荐入试 | 推薦入試 | 需要学校或企业推荐 |
| 一般入试 | 一般入試 | 标准考试方式 |
| 社会人入试 | 社会人入試 | 面向有工作经验者 |
| 留学生入试 | 留学生入試 | 面向外国留学生 |

## 配置说明

### 环境变量

| 变量 | 说明 | 必填 |
|------|------|------|
| `OPENAI_API_KEY` | OpenAI API 密钥 | 是 |

### 可选依赖

```bash
# MongoDB 支持（存储结果）
pip install pymongo

# OCR 支持（扫描版 PDF）
pip install pytesseract pdf2image
```

## 示例

### 输入

```bash
python main.py https://www.hal.ac.jp/tokyo -o hal_tokyo.json
```

### 输出

结果保存在 `output/` 目录下，格式为 JSON。

## 注意事项

- 请遵守目标网站的 robots.txt 和使用条款
- 建议设置合理的请求间隔，避免对目标服务器造成压力
- API 调用会产生 OpenAI 费用，请注意用量

## License

MIT
