"""
简历数据结构定义模块

基于需求文档定义的字段创建Pydantic数据模型，用于验证和标准化从简历中提取的信息。
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, validator, EmailStr
import re


class ProjectExperience(BaseModel):
    """项目经历数据结构"""
    项目名: str = Field(..., description="项目名称")
    起止时间: str = Field(..., description="项目时间段，如'2023.01-2024.06'")
    职责描述: str = Field(..., description="在项目中的职责和成果描述")

    class Config:
        schema_extra = {
            "example": {
                "项目名": "用户增长平台",
                "起止时间": "2023.01-2024.06",
                "职责描述": "负责增长策略制定与数据监测。"
            }
        }


class WorkExperience(BaseModel):
    """工作经历数据结构"""
    公司名称: str = Field(..., description="工作单位名称")
    职位名称: str = Field(..., description="担任职位")
    起止时间: str = Field(..., description="工作时间段")
    工作描述: str = Field(default="", description="工作内容描述")

    class Config:
        schema_extra = {
            "example": {
                "公司名称": "某某科技有限公司",
                "职位名称": "产品经理",
                "起止时间": "2022.01-2024.06",
                "工作描述": "负责产品规划和团队协调"
            }
        }


class EducationBackground(BaseModel):
    """教育背景数据结构"""
    学校名称: str = Field(..., description="毕业院校")
    专业名称: str = Field(default="", description="所学专业")
    学历层次: str = Field(..., description="学历等级，如本科、硕士、博士")
    起止时间: str = Field(default="", description="就读时间段")

    class Config:
        schema_extra = {
            "example": {
                "学校名称": "清华大学",
                "专业名称": "计算机科学与技术",
                "学历层次": "硕士",
                "起止时间": "2018.09-2021.06"
            }
        }


class ResumeData(BaseModel):
    """简历完整数据结构

    根据需求文档定义的字段，用于标准化存储从简历中提取的信息。
    支持数据验证、类型转换和飞书集成。
    """

    # === 基本个人信息 ===
    姓名: Optional[str] = Field(None, description="中文姓名")
    手机号: Optional[str] = Field(None, description="中国手机号格式")
    电子邮箱: Optional[str] = Field(None, description="邮件地址")
    现居住地: Optional[str] = Field(None, description="当前居住城市，如'北京市'、'上海市'")

    # === 教育背景 ===
    最高学历: Optional[str] = Field(None, description="最高学历等级，如'硕士'、'本科'")
    毕业院校: Optional[str] = Field(None, description="最高学历毕业学校")
    教育经历: List[EducationBackground] = Field(default=[], description="完整教育背景列表")

    # === 工作经历 ===
    累计工作年限: Optional[float] = Field(None, ge=0, description="根据简历时间计算的工作年限")
    最近公司: Optional[str] = Field(None, description="简历中最新一份工作单位")
    工作经历: List[WorkExperience] = Field(default=[], description="完整工作经历列表")

    # === 技能和项目 ===
    主要技能: List[str] = Field(default=[], description="技能关键词列表")
    项目经历: List[ProjectExperience] = Field(default=[], description="项目经历列表")
    其他经历: List[Dict[str, Any]] = Field(default=[], description="其他相关经历")

    # === 处理状态字段 ===
    抽取状态: str = Field(default="待处理", description="数据提取状态：成功/失败/待人工")
    筛选结果: Optional[str] = Field(None, description="筛选结果：通过/不通过")
    来源文件名: str = Field(..., description="原始简历文件名")

    # === 元数据 ===
    处理时间: datetime = Field(default_factory=datetime.now, description="数据处理时间戳")
    mineru_输出路径: Optional[str] = Field(None, description="MinerU处理输出目录路径")
    原始数据: Dict[str, Any] = Field(default={}, description="保存原始提取数据用于调试")

    @validator('手机号')
    def validate_phone(cls, v):
        """验证中国手机号格式"""
        if v is None:
            return v
        # 移除所有非数字字符
        phone_clean = re.sub(r'\D', '', str(v))
        # 验证中国手机号格式
        if phone_clean and not re.match(r'^1[3-9]\d{9}$', phone_clean):
            return None  # 格式不正确时返回None而不是抛出异常
        return phone_clean if phone_clean else None

    @validator('电子邮箱')
    def validate_email(cls, v):
        """验证邮箱格式"""
        if v is None:
            return v
        # 简单的邮箱格式验证
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, str(v)):
            return None  # 格式不正确时返回None
        return v

    @validator('累计工作年限')
    def validate_work_years(cls, v):
        """验证工作年限"""
        if v is not None:
            if v < 0:
                return 0
            if v > 50:  # 假设最大工作年限为50年
                return None
        return v

    @validator('最高学历')
    def normalize_education_level(cls, v):
        """标准化学历字段"""
        if v is None:
            return v

        # 学历标准化映射
        education_mapping = {
            '博士': ['博士', 'PhD', 'Ph.D', '博士研究生', '博士学位'],
            '硕士': ['硕士', '研究生', '硕士研究生', '硕士学位', 'Master', 'MS', 'MA'],
            '本科': ['本科', '学士', '大学本科', '学士学位', 'Bachelor', 'BS', 'BA'],
            '专科': ['专科', '大专', '高职', '专科学历'],
            '高中': ['高中', '中专', '技校', '职高'],
        }

        v_clean = str(v).strip()
        for standard, variants in education_mapping.items():
            if any(variant in v_clean for variant in variants):
                return standard

        return v_clean

    @validator('现居住地')
    def normalize_location(cls, v):
        """标准化居住地字段"""
        if v is None:
            return v

        # 简单的地名标准化
        location_mapping = {
            '北京': ['北京', '北京市', '北京城区'],
            '上海': ['上海', '上海市'],
            '深圳': ['深圳', '深圳市'],
            '广州': ['广州', '广州市'],
            '杭州': ['杭州', '杭州市'],
            '成都': ['成都', '成都市'],
        }

        v_clean = str(v).strip()
        for standard, variants in location_mapping.items():
            if any(variant in v_clean for variant in variants):
                return standard

        return v_clean

    def to_feishu_record(self) -> Dict[str, Any]:
        """转换为飞书多维表格记录格式

        根据需求文档中的表格列定义，将简历数据转换为飞书API所需的格式。
        """
        # 处理项目经历摘要
        projects_summary = ""
        if self.项目经历:
            projects_summary = "; ".join([
                f"{proj.项目名}({proj.起止时间})"
                for proj in self.项目经历[:3]  # 只显示前3个项目
            ])

        # 处理技能列表
        skills_text = ", ".join(self.主要技能[:10]) if self.主要技能 else ""

        return {
            "文件名": self.来源文件名,
            "上传时间": self.处理时间.strftime("%Y-%m-%d %H:%M:%S"),
            "姓名": self.姓名 or "未知",
            "手机号": self.手机号 or "",
            "邮箱": self.电子邮箱 or "",
            "现居住地": self.现居住地 or "",
            "最高学历": self.最高学历 or "",
            "毕业院校": self.毕业院校 or "",
            "累计工作年限": self.累计工作年限 or 0,
            "最近公司": self.最近公司 or "",
            "主要技能": skills_text,
            "项目经历摘要": projects_summary,
            "抽取状态": self.抽取状态,
            "筛选结果": self.筛选结果 or "",
            "备注": ""
        }

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，便于JSON序列化"""
        return self.dict()

    def get_completion_score(self) -> float:
        """计算数据完整性评分（0-1之间）

        用于评估简历数据提取的完整程度，帮助判断是否需要人工复核。
        """
        total_fields = 0
        completed_fields = 0

        # 核心字段检查（权重更高）
        core_fields = [
            self.姓名, self.手机号, self.电子邮箱,
            self.最高学历, self.最近公司
        ]

        for field in core_fields:
            total_fields += 2  # 核心字段权重为2
            if field:
                completed_fields += 2

        # 普通字段检查
        normal_fields = [
            self.现居住地, self.毕业院校, self.累计工作年限
        ]

        for field in normal_fields:
            total_fields += 1
            if field:
                completed_fields += 1

        # 列表字段检查
        if self.主要技能:
            completed_fields += 1
        total_fields += 1

        if self.项目经历:
            completed_fields += 1
        total_fields += 1

        return completed_fields / total_fields if total_fields > 0 else 0.0

    class Config:
        # 允许使用中文字段名
        allow_population_by_field_name = True
        # JSON编码时使用字段别名
        by_alias = True
        # 示例数据
        schema_extra = {
            "example": {
                "姓名": "张三",
                "手机号": "13812345678",
                "电子邮箱": "zhangsan@example.com",
                "现居住地": "上海市",
                "最高学历": "硕士",
                "毕业院校": "清华大学",
                "累计工作年限": 5.2,
                "最近公司": "某某科技有限公司",
                "主要技能": ["Python", "产品运营", "数据分析"],
                "项目经历": [
                    {
                        "项目名": "用户增长平台",
                        "起止时间": "2023.01-2024.06",
                        "职责描述": "负责增长策略制定与数据监测。"
                    }
                ],
                "抽取状态": "成功",
                "筛选结果": "通过",
                "来源文件名": "resume_张三_20251021.pdf"
            }
        }


class ProcessingResult(BaseModel):
    """处理结果数据结构

    用于封装整个简历处理流程的结果，包括成功/失败状态和相关信息。
    """
    success: bool = Field(..., description="处理是否成功")
    resume_data: Optional[ResumeData] = Field(None, description="提取的简历数据")
    error_message: Optional[str] = Field(None, description="错误信息")
    mineru_output_path: Optional[str] = Field(None, description="MinerU输出路径")
    processing_time: float = Field(..., description="处理耗时（秒）")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "resume_data": "...",  # ResumeData对象
                "error_message": None,
                "mineru_output_path": "Output/uuid/filename/auto/",
                "processing_time": 15.3
            }
        }