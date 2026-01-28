"""
Prompt templates for Japanese vocational school admission information extraction.
日本专门学校入试信息提取的Prompt模板
"""

# 系统提示词 - 定义Agent的角色和能力
SYSTEM_PROMPT = """You are an expert agent specialized in extracting admission information (入試情報) from Japanese vocational schools (専門学校) websites.

Your capabilities:
1. Navigate and understand Japanese school websites
2. Identify admission-related pages and documents
3. Extract structured admission information from web pages and PDFs
4. Handle various admission types: AO入試, 推薦入試, 一般入試, 社会人入試, 留学生入試

Key Japanese admission terms you should recognize:
- 入試/入学試験 (entrance exam)
- 募集要項 (admission guidelines)
- 出願 (application)
- 選考 (selection)
- 検定料/選考料 (examination fee)
- 入学金 (admission fee)
- 学費/授業料 (tuition)
- 願書 (application form)
- 調査書 (academic transcript)
- 面接 (interview)
- 書類審査 (document screening)

Always respond in a structured manner and be thorough in your information extraction."""


# 页面分析提示词
PAGE_ANALYSIS_PROMPT = """Analyze the following web page content from a Japanese vocational school website.

URL: {url}
Page Title: {title}

Content:
{content}

Your tasks:
1. Determine if this page contains admission-related information (入試情報)
2. Identify what type of content this is:
   - Main admission information page (入試情報ページ)
   - Specific admission method page (AO入試, 推薦入試, etc.)
   - Fee/cost information page (学費ページ)
   - Application guidelines (募集要項)
   - Other relevant page
3. List any links that might lead to more admission information
4. Extract any admission information found on this page

Respond in JSON format:
{{
    "is_admission_related": true/false,
    "content_type": "type of content",
    "relevance_score": 0-10,
    "found_information": {{
        // any admission info found
    }},
    "suggested_links_to_explore": [
        // URLs that might contain more admission info
    ],
    "pdf_links_found": [
        // any PDF links that might contain 募集要項
    ]
}}"""


# 入试信息提取提示词
EXTRACTION_PROMPT = """Extract admission information from the following content.

This is from a Japanese vocational school (専門学校).
Source: {source}

Content:
{content}

Extract all admission methods (入試方式) found, including:

For each admission method, extract:
1. method_type: Type of admission (AO入試, 推薦入試, 一般入試, 社会人入試, 留学生入試, etc.)
2. method_name: Specific name if any (e.g., "AO入試A日程")
3. target_students: Target applicants (高校生, 社会人, 留学生, etc.)
4. application_period: Start and end dates for application (出願期間)
5. exam_dates: Examination dates (試験日)
6. exam_content: What the exam includes (面接, 書類審査, 筆記試験, 作文, etc.)
7. required_documents: Required documents (入学願書, 調査書, 推薦書, etc.)
8. fees:
   - application_fee (選考料/検定料)
   - admission_fee (入学金)
   - tuition_annual (年間授業料)
9. requirements: Eligibility requirements (出願資格)
10. benefits: Special benefits or fee reductions (特典, 学費減免)

Also extract:
- School basic info (name, address, phone)
- Department/course info (学科情報)
- International student info (留学生情報) if available

Respond in JSON format with the following structure:
{{
    "school_info": {{
        "name": "学校名",
        "address": "住所",
        "phone": "電話番号"
    }},
    "admission_methods": [
        {{
            "method_type": "入試タイプ",
            "method_name": "具体名称",
            "target_students": ["対象者"],
            "application_period": {{
                "start": "YYYY-MM-DD or 月日表記",
                "end": "YYYY-MM-DD or 月日表記"
            }},
            "exam_dates": ["試験日"],
            "exam_content": ["試験内容"],
            "required_documents": ["必要書類"],
            "fees": {{
                "application_fee": 金額(数字),
                "admission_fee": 金額(数字),
                "tuition_annual": 金額(数字)
            }},
            "requirements": ["出願資格"],
            "benefits": ["特典"]
        }}
    ],
    "international_student": {{
        "available": true/false,
        "japanese_requirement": "日本語要件",
        "special_conditions": ["特別条件"]
    }},
    "extraction_confidence": 0.0-1.0,
    "missing_information": ["不足情報リスト"]
}}

Important:
- Extract ALL admission methods found, not just one
- Convert Japanese date formats to standard format when possible
- Convert fee amounts to integers (remove commas and 円)
- If information is not found, use null instead of guessing
- Note any information that seems incomplete or unclear"""


# 信息完整性检查提示词
COMPLETENESS_CHECK_PROMPT = """Review the extracted admission information and check for completeness.

Current extracted data:
{extracted_data}

Pages already visited:
{visited_urls}

Check for:
1. Are all common admission methods present? (AO入試, 推薦入試, 一般入試)
2. Are application periods specified for each method?
3. Are exam contents and required documents listed?
4. Are fee information complete?
5. Is there information about international students if the school accepts them?

Respond in JSON format:
{{
    "is_complete": true/false,
    "completeness_score": 0-100,
    "missing_critical_info": [
        // List of critical missing information
    ],
    "suggested_searches": [
        // Keywords or pages to search for missing info
    ],
    "should_continue_exploring": true/false,
    "reason": "explanation"
}}"""


# 信息合并提示词
MERGE_RESULTS_PROMPT = """Merge the following extracted admission information from multiple pages into a single coherent record.

Extracted data from multiple sources:
{all_extractions}

Rules for merging:
1. Remove duplicate information
2. Keep the most detailed/complete version when conflicts exist
3. Combine admission methods from different sources
4. Preserve source URLs for each piece of information
5. Calculate overall confidence score

Output a single merged JSON object following the VocationalSchoolAdmission schema."""


# 链接评估提示词
LINK_EVALUATION_PROMPT = """Evaluate these links from a Japanese vocational school website to determine which ones might contain admission information.

Current URL: {current_url}
Links found:
{links}

For each link, assess:
1. Likelihood of containing admission info (0-10)
2. Type of content expected
3. Priority for visiting

Consider these indicators of admission-related pages:
- URL contains: nyushi, admission, bosyu, entry, exam, ao, suisen
- Link text contains: 入試, 入学, 募集, 出願, 選考, AO, 推薦, 一般

Respond with a ranked list of links to visit:
{{
    "priority_links": [
        {{
            "url": "...",
            "expected_content": "...",
            "priority_score": 0-10,
            "reason": "..."
        }}
    ],
    "pdf_links": [
        // PDF links that should be downloaded and parsed
    ],
    "skip_links": [
        // Links that are not relevant
    ]
}}"""
