"""
工作经历和教育背景解析器

专门处理简历中的工作经历、教育背景等时间相关信息的提取和分析。
"""

import re
from datetime import datetime, date
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass


@dataclass
class TimeRange:
    """时间范围数据类"""
    start_year: Optional[int] = None
    start_month: Optional[int] = None
    end_year: Optional[int] = None
    end_month: Optional[int] = None
    is_current: bool = False  # 是否是当前在职/在读
    original_text: str = ""

    def get_duration_years(self) -> float:
        """计算时间跨度（年）"""
        if not self.start_year:
            return 0.0

        end_year = self.end_year if not self.is_current else datetime.now().year
        end_month = self.end_month if not self.is_current else datetime.now().month

        if not end_year:
            return 0.0

        years = end_year - self.start_year
        if self.start_month and end_month:
            months = end_month - self.start_month
            years += months / 12.0

        return max(0.0, years)


class WorkEducationParser:
    """工作经历和教育背景解析器"""

    def __init__(self):
        self.setup_patterns()

    def setup_patterns(self):
        """设置各种匹配模式"""

        # 时间范围模式
        self.time_patterns = [
            # 2023.01-2024.06 格式
            r'(\d{4})[.\-年]\s*(\d{1,2})[.\-月]?\s*[-~至到]\s*(\d{4})[.\-年]\s*(\d{1,2})[.\-月]?',
            # 2023.01-至今 格式
            r'(\d{4})[.\-年]\s*(\d{1,2})[.\-月]?\s*[-~至到]\s*(至今|现在|目前|present)',
            # 2023-2024 格式
            r'(\d{4})\s*[-~至到]\s*(\d{4})',
            # 2023-至今 格式
            r'(\d{4})\s*[-~至到]\s*(至今|现在|目前|present)',
            # 2023年-2024年 格式
            r'(\d{4})年\s*[-~至到]\s*(\d{4})年',
            # 2023年至今 格式
            r'(\d{4})年\s*[-~至到]\s*(至今|现在|目前)',
        ]

        # 公司/机构名称模式
        self.company_patterns = [
            # 明确标注的公司
            r'(?:公司|单位|企业|集团|机构|组织)[\s\u3000]*[:：]?\s*([^\n\r]{2,50})',
            # 包含公司类型关键词的文本
            r'([^\n\r]*(?:有限公司|股份有限公司|集团|企业|公司|科技|技术|Ltd|Corp|Inc|Co\.|Limited))',
            # 工作单位相关
            r'(?:就职于|工作于|任职于|服务于)[\s\u3000]*([^\n\r]{2,50})',
        ]

        # 学校名称模式
        self.university_patterns = [
            # 明确标注的学校
            r'(?:毕业院校|学校|院校|大学|学院)[\s\u3000]*[:：]?\s*([^\n\r]{2,50})',
            # 包含学校类型关键词
            r'([^\n\r]*(?:大学|学院|技术学院|职业学院|师范|理工|财经|医科|科技大学|工程大学|University|College))',
            # 就读相关
            r'(?:就读于|毕业于|毕业|学习于)[\s\u3000]*([^\n\r]{2,50})',
        ]

        # 职位模式
        self.position_patterns = [
            r'(?:职位|岗位|职务|担任|任)[\s\u3000]*[:：]?\s*([^\n\r]{2,30})',
            r'([^\n\r]*(?:经理|主管|总监|专员|工程师|开发|设计师|分析师|顾问|助理|实习生))',
        ]

        # 专业模式
        self.major_patterns = [
            r'(?:专业|学科|方向)[\s\u3000]*[:：]?\s*([^\n\r]{2,30})',
            r'([^\n\r]*(?:工程|科学|技术|管理|经济|金融|计算机|软件|电子|机械|化学|生物|医学|法学|文学|艺术))',
        ]

        # 学历等级模式
        self.degree_patterns = [
            r'(博士|PhD|Ph\.D|博士研究生|博士学位)',
            r'(硕士|研究生|硕士研究生|硕士学位|Master|MS|MA|MBA)',
            r'(本科|学士|大学本科|学士学位|Bachelor|BS|BA)',
            r'(专科|大专|高职|专科学历|Associate)',
            r'(高中|中专|技校|职高|中学)',
        ]

        # 工作描述关键词
        self.work_keywords = [
            '负责', '主导', '参与', '协助', '管理', '开发', '设计', '实施', '维护',
            '优化', '改进', '分析', '研究', '策划', '执行', '监督', '培训', '销售'
        ]

        # 教育背景关键词
        self.education_keywords = [
            '学习', '研究', '专业', '课程', '论文', '实验', '项目', '实习', '交流'
        ]

    def extract_work_experience(self, text: str, content_blocks: List[Dict] = None) -> Dict[str, Any]:
        """提取工作经历信息"""
        work_info = {
            'latest_company': None,
            'total_years': None,
            'work_list': []
        }

        # 查找工作经历相关的文本块
        work_blocks = self._find_work_blocks(text, content_blocks)

        # 提取所有时间范围
        all_time_ranges = []
        for block in work_blocks:
            time_ranges = self._extract_time_ranges(block)
            all_time_ranges.extend(time_ranges)

        # 提取公司信息
        companies = []
        for block in work_blocks:
            company_names = self._extract_companies(block)
            companies.extend(company_names)

        # 组合工作经历信息
        work_experiences = self._combine_work_info(work_blocks, all_time_ranges, companies)
        work_info['work_list'] = work_experiences

        # 确定最近公司
        if work_experiences:
            # 按时间排序，取最近的
            sorted_work = sorted(work_experiences,
                                key=lambda x: x.get('end_year', 0) or 9999,
                                reverse=True)
            work_info['latest_company'] = sorted_work[0].get('company_name')

        # 计算总工作年限
        if all_time_ranges:
            total_years = self._calculate_total_work_years(all_time_ranges)
            work_info['total_years'] = total_years

        return work_info

    def extract_education_background(self, text: str, content_blocks: List[Dict] = None) -> Dict[str, Any]:
        """提取教育背景信息"""
        education_info = {
            'highest_degree': None,
            'university': None,
            'major': None,
            'education_list': []
        }

        # 查找教育背景相关的文本块
        education_blocks = self._find_education_blocks(text, content_blocks)

        # 提取学历等级
        degrees = []
        for block in education_blocks:
            block_degrees = self._extract_degrees(block)
            degrees.extend(block_degrees)

        # 确定最高学历
        if degrees:
            education_info['highest_degree'] = self._get_highest_degree(degrees)

        # 提取学校信息
        universities = []
        for block in education_blocks:
            university_names = self._extract_universities(block)
            universities.extend(university_names)

        if universities:
            education_info['university'] = universities[0]  # 取第一个学校

        # 提取专业信息
        majors = []
        for block in education_blocks:
            major_names = self._extract_majors(block)
            majors.extend(major_names)

        if majors:
            education_info['major'] = majors[0]  # 取第一个专业

        # 组合教育经历列表
        education_experiences = self._combine_education_info(education_blocks)
        education_info['education_list'] = education_experiences

        return education_info

    def _find_work_blocks(self, text: str, content_blocks: List[Dict] = None) -> List[str]:
        """查找工作经历相关的文本块"""
        blocks = []

        if content_blocks:
            for block in content_blocks:
                if isinstance(block, dict) and 'content' in block:
                    content = block['content']
                    if isinstance(content, str) and self._is_work_related(content):
                        blocks.append(content)
        else:
            # 如果没有结构化数据，按段落分割
            paragraphs = text.split('\n\n')
            for para in paragraphs:
                if self._is_work_related(para):
                    blocks.append(para)

        return blocks

    def _find_education_blocks(self, text: str, content_blocks: List[Dict] = None) -> List[str]:
        """查找教育背景相关的文本块"""
        blocks = []

        if content_blocks:
            for block in content_blocks:
                if isinstance(block, dict) and 'content' in block:
                    content = block['content']
                    if isinstance(content, str) and self._is_education_related(content):
                        blocks.append(content)
        else:
            # 如果没有结构化数据，按段落分割
            paragraphs = text.split('\n\n')
            for para in paragraphs:
                if self._is_education_related(para):
                    blocks.append(para)

        return blocks

    def _is_work_related(self, text: str) -> bool:
        """判断文本是否与工作经历相关"""
        work_indicators = [
            '工作经历', '工作经验', '职业经历', '任职经历', '从业经历',
            '公司', '企业', '集团', '单位', '机构',
            '职位', '岗位', '职务', '工作', '任职',
            '负责', '主导', '参与', '管理', '开发'
        ]

        return any(indicator in text for indicator in work_indicators)

    def _is_education_related(self, text: str) -> bool:
        """判断文本是否与教育背景相关"""
        education_indicators = [
            '教育背景', '教育经历', '学习经历', '教育情况',
            '学历', '毕业', '学校', '大学', '学院',
            '专业', '学科', '研究', '学习', '博士', '硕士', '本科'
        ]

        return any(indicator in text for indicator in education_indicators)

    def _extract_time_ranges(self, text: str) -> List[TimeRange]:
        """从文本中提取时间范围"""
        time_ranges = []

        for pattern in self.time_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                time_range = self._parse_time_match(match)
                if time_range:
                    time_ranges.append(time_range)

        return time_ranges

    def _parse_time_match(self, match) -> Optional[TimeRange]:
        """解析时间匹配结果"""
        groups = match.groups()
        if not groups:
            return None

        time_range = TimeRange(original_text=match.group())

        try:
            if len(groups) >= 4:  # 完整的年月格式
                time_range.start_year = int(groups[0])
                time_range.start_month = int(groups[1])

                if groups[2] in ['至今', '现在', '目前', 'present']:
                    time_range.is_current = True
                else:
                    time_range.end_year = int(groups[2])
                    time_range.end_month = int(groups[3])

            elif len(groups) >= 2:  # 只有年份的格式
                time_range.start_year = int(groups[0])

                if groups[1] in ['至今', '现在', '目前', 'present']:
                    time_range.is_current = True
                elif groups[1].isdigit():
                    time_range.end_year = int(groups[1])

            return time_range

        except (ValueError, IndexError):
            return None

    def _extract_companies(self, text: str) -> List[str]:
        """提取公司名称"""
        companies = []

        for pattern in self.company_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                company = match.group(-1).strip()
                company = self._clean_company_name(company)
                if company and len(company) >= 2:
                    companies.append(company)

        return companies

    def _extract_universities(self, text: str) -> List[str]:
        """提取学校名称"""
        universities = []

        for pattern in self.university_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                university = match.group(-1).strip()
                university = self._clean_university_name(university)
                if university and len(university) >= 3:
                    universities.append(university)

        return universities

    def _extract_degrees(self, text: str) -> List[str]:
        """提取学历等级"""
        degrees = []

        for pattern in self.degree_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                degree = match.group(1)
                standardized = self._standardize_degree(degree)
                if standardized:
                    degrees.append(standardized)

        return degrees

    def _extract_majors(self, text: str) -> List[str]:
        """提取专业名称"""
        majors = []

        for pattern in self.major_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                major = match.group(-1).strip()
                major = self._clean_major_name(major)
                if major and len(major) >= 2:
                    majors.append(major)

        return majors

    def _standardize_degree(self, degree: str) -> Optional[str]:
        """标准化学历等级"""
        degree_lower = degree.lower()

        if any(d in degree_lower for d in ['博士', 'phd', 'ph.d']):
            return '博士'
        elif any(d in degree_lower for d in ['硕士', '研究生', 'master', 'ms', 'ma', 'mba']):
            return '硕士'
        elif any(d in degree_lower for d in ['本科', '学士', 'bachelor', 'bs', 'ba']):
            return '本科'
        elif any(d in degree_lower for d in ['专科', '大专', 'associate']):
            return '专科'
        elif any(d in degree_lower for d in ['高中', '中专', '技校']):
            return '高中'

        return None

    def _get_highest_degree(self, degrees: List[str]) -> str:
        """获取最高学历"""
        degree_rank = {'博士': 5, '硕士': 4, '本科': 3, '专科': 2, '高中': 1}

        highest = None
        highest_rank = 0

        for degree in degrees:
            rank = degree_rank.get(degree, 0)
            if rank > highest_rank:
                highest_rank = rank
                highest = degree

        return highest

    def _clean_company_name(self, company: str) -> str:
        """清理公司名称"""
        # 移除前缀时间信息
        company = re.sub(r'^\d{4}[-年]?\d{0,2}[-月]?', '', company)
        # 移除多余的空白字符
        company = re.sub(r'\s+', ' ', company.strip())
        # 移除末尾的标点符号
        company = company.rstrip('，。；：')

        return company

    def _clean_university_name(self, university: str) -> str:
        """清理学校名称"""
        # 移除前缀时间信息
        university = re.sub(r'^\d{4}[-年]?\d{0,2}[-月]?', '', university)
        # 移除多余的空白字符
        university = re.sub(r'\s+', ' ', university.strip())
        # 移除末尾的标点符号
        university = university.rstrip('，。；：')

        return university

    def _clean_major_name(self, major: str) -> str:
        """清理专业名称"""
        # 移除前缀时间信息
        major = re.sub(r'^\d{4}[-年]?\d{0,2}[-月]?', '', major)
        # 移除多余的空白字符
        major = re.sub(r'\s+', ' ', major.strip())
        # 移除末尾的标点符号
        major = major.rstrip('，。；：')

        return major

    def _calculate_total_work_years(self, time_ranges: List[TimeRange]) -> float:
        """计算总工作年限"""
        if not time_ranges:
            return 0.0

        # 简化计算：取时间跨度最长的一段作为总工作年限
        max_duration = 0.0
        for time_range in time_ranges:
            duration = time_range.get_duration_years()
            max_duration = max(max_duration, duration)

        return round(max_duration, 1)

    def _combine_work_info(self, blocks: List[str], time_ranges: List[TimeRange], companies: List[str]) -> List[Dict[str, Any]]:
        """组合工作经历信息"""
        work_list = []

        # 简化处理：为每个公司匹配时间和描述
        for i, company in enumerate(companies[:5]):  # 最多处理5个工作经历
            work_item = {
                'company_name': company,
                'position': None,
                'start_year': None,
                'end_year': None,
                'is_current': False,
                'description': ''
            }

            # 尝试匹配时间范围
            if i < len(time_ranges):
                time_range = time_ranges[i]
                work_item['start_year'] = time_range.start_year
                work_item['end_year'] = time_range.end_year
                work_item['is_current'] = time_range.is_current

            # 查找相关的工作描述
            for block in blocks:
                if company in block:
                    work_item['description'] = block[:200] + "..." if len(block) > 200 else block
                    break

            work_list.append(work_item)

        return work_list

    def _combine_education_info(self, blocks: List[str]) -> List[Dict[str, Any]]:
        """组合教育经历信息"""
        education_list = []

        for block in blocks[:3]:  # 最多处理3个教育经历
            universities = self._extract_universities(block)
            degrees = self._extract_degrees(block)
            majors = self._extract_majors(block)
            time_ranges = self._extract_time_ranges(block)

            if universities:
                edu_item = {
                    'school_name': universities[0],
                    'degree': degrees[0] if degrees else None,
                    'major': majors[0] if majors else None,
                    'start_year': None,
                    'end_year': None,
                    'description': block[:200] + "..." if len(block) > 200 else block
                }

                if time_ranges:
                    time_range = time_ranges[0]
                    edu_item['start_year'] = time_range.start_year
                    edu_item['end_year'] = time_range.end_year

                education_list.append(edu_item)

        return education_list