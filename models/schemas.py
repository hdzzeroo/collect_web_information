"""
Pydantic models for Japanese vocational school admission data.
日本专门学校入试信息的数据模型
"""

from typing import Optional, List, Any
from datetime import date, datetime
from pydantic import BaseModel, Field


class DatePeriod(BaseModel):
    """日期区间"""
    start: Optional[str] = Field(None, description="开始日期 (YYYY-MM-DD)")
    end: Optional[str] = Field(None, description="结束日期 (YYYY-MM-DD)")


class AdmissionFees(BaseModel):
    """入学费用"""
    application_fee: Optional[int] = Field(None, description="选考料/検定料 (日元)")
    admission_fee: Optional[int] = Field(None, description="入学金 (日元)")
    tuition_annual: Optional[int] = Field(None, description="年间学费 (日元)")
    facility_fee: Optional[int] = Field(None, description="设施费 (日元)")
    other_fees: Optional[dict[str, int]] = Field(None, description="其他费用")
    total_first_year: Optional[int] = Field(None, description="初年度�的纳入金合计")


class AdmissionMethod(BaseModel):
    """入试方式详情"""
    method_type: str = Field(..., description="入试类型: AO入試, 推薦入試, 一般入試, 社会人入試等")
    method_name: Optional[str] = Field(None, description="具体名称，如 'AO入試A日程'")
    target_students: Optional[List[str]] = Field(None, description="对象学生: 高校生, 社会人, 留学生等")

    # 日程相关
    application_period: Optional[DatePeriod] = Field(None, description="出愿期间")
    exam_dates: Optional[List[str]] = Field(None, description="考试日期列表")
    result_announcement: Optional[str] = Field(None, description="合格发表日")
    enrollment_deadline: Optional[str] = Field(None, description="入学手续截止日")

    # 考试内容
    exam_content: Optional[List[str]] = Field(None, description="考试内容: 面接, 書類審査, 筆記試験等")
    required_documents: Optional[List[str]] = Field(None, description="必要书类: 入学願書, 調査書等")

    # 费用
    fees: Optional[AdmissionFees] = Field(None, description="费用信息")

    # 特殊条件
    requirements: Optional[List[str]] = Field(None, description="出愿资格/条件")
    benefits: Optional[List[str]] = Field(None, description="特典: 学费减免等")

    notes: Optional[str] = Field(None, description="备注/特记事项")
    source_url: Optional[str] = Field(None, description="信息来源URL")


class InternationalStudentInfo(BaseModel):
    """留学生入试信息"""
    available: bool = Field(False, description="是否招收留学生")
    japanese_requirement: Optional[str] = Field(None, description="日语要求: JLPT N2等")
    visa_support: Optional[bool] = Field(None, description="是否提供签证支援")
    admission_methods: Optional[List[str]] = Field(None, description="可选的入试方式")
    special_conditions: Optional[List[str]] = Field(None, description="特殊条件")
    scholarship_info: Optional[str] = Field(None, description="奖学金信息")


class Department(BaseModel):
    """学科/专业信息"""
    name: str = Field(..., description="学科名")
    name_kana: Optional[str] = Field(None, description="学科名假名")
    duration: Optional[str] = Field(None, description="修业年限: 2年制等")
    capacity: Optional[int] = Field(None, description="定员")
    qualification: Optional[List[str]] = Field(None, description="可取得资格")


class SchoolInfo(BaseModel):
    """学校基本信息"""
    name: str = Field(..., description="学校名")
    name_kana: Optional[str] = Field(None, description="学校名假名")
    url: str = Field(..., description="学校官网URL")
    address: Optional[str] = Field(None, description="所在地")
    phone: Optional[str] = Field(None, description="电话")
    email: Optional[str] = Field(None, description="邮箱")
    established: Optional[str] = Field(None, description="设立年份")
    school_type: Optional[str] = Field(None, description="学校类型: 専門学校, 専修学校等")
    departments: Optional[List[Department]] = Field(None, description="学科列表")


class ExtractionMetadata(BaseModel):
    """提取元数据"""
    source_urls: List[str] = Field(default_factory=list, description="信息来源URL列表")
    extracted_at: datetime = Field(default_factory=datetime.now, description="提取时间")
    confidence_score: Optional[float] = Field(None, description="置信度 0-1")
    missing_fields: Optional[List[str]] = Field(None, description="未找到的字段")
    extraction_notes: Optional[str] = Field(None, description="提取备注")


class VocationalSchoolAdmission(BaseModel):
    """专门学校入试信息完整数据模型"""
    school_info: SchoolInfo = Field(..., description="学校基本信息")
    admission_methods: List[AdmissionMethod] = Field(default_factory=list, description="入试方式列表")
    international_student: Optional[InternationalStudentInfo] = Field(None, description="留学生信息")
    open_campus: Optional[List[dict]] = Field(None, description="开放校园/说明会信息")
    metadata: ExtractionMetadata = Field(default_factory=ExtractionMetadata, description="提取元数据")

    def to_json(self) -> str:
        """输出为JSON字符串"""
        return self.model_dump_json(indent=2, exclude_none=True)

    def to_dict(self) -> dict:
        """输出为字典"""
        return self.model_dump(exclude_none=True)


# Schema for LLM structured output
EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "school_name": {"type": "string", "description": "学校名称"},
        "admission_methods": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "method_type": {"type": "string"},
                    "application_period_start": {"type": "string"},
                    "application_period_end": {"type": "string"},
                    "exam_dates": {"type": "array", "items": {"type": "string"}},
                    "exam_content": {"type": "array", "items": {"type": "string"}},
                    "required_documents": {"type": "array", "items": {"type": "string"}},
                    "fees": {
                        "type": "object",
                        "properties": {
                            "application_fee": {"type": "integer"},
                            "admission_fee": {"type": "integer"},
                            "tuition_annual": {"type": "integer"}
                        }
                    }
                }
            }
        },
        "international_student_available": {"type": "boolean"},
        "japanese_requirement": {"type": "string"}
    }
}
