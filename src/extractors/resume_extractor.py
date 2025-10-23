"""
简历字段提取器

基于MinerU输出的content_list.json和middle.json文件，
使用规则和模式匹配提取中文简历的关键字段信息。
"""

import json
import re
import os
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import logging

from ..models.resume_schema import (
    ResumeData,
    ProjectExperience,
    WorkExperience,
    EducationBackground,
    ProcessingResult
)

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ResumeExtractor:
    """简历字段提取器

    从MinerU处理后的JSON文件中提取简历关键信息。
    支持多种文本块类型和复杂的中文简历格式。
    """

    def __init__(self):
        """初始化提取器"""
        self.setup_patterns()

    def setup_patterns(self):
        """设置用于字段识别的正则表达式模式"""

        # 个人信息模式
        self.name_patterns = [
            r'姓[\s\u3000]*名[\s\u3000]*[:：]?\s*([^\s\n\r]{2,4})',
            r'名[\s\u3000]*字[\s\u3000]*[:：]?\s*([^\s\n\r]{2,4})',
            r'^([^\s\n\r]{2,4})$',  # 独立的2-4个字符（可能是姓名）
        ]

        self.phone_patterns = [
            r'(?:电话|手机|联系电话|手机号|TEL|Tel|Mobile)[\s\u3000]*[:：]?\s*([1][3-9]\d{9})',
            r'([1][3-9]\d{9})',  # 直接匹配手机号格式
        ]

        self.email_patterns = [
            r'(?:邮箱|电子邮箱|Email|E-mail|email)[\s\u3000]*[:：]?\s*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',
            r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',  # 直接匹配邮箱格式
        ]

        self.location_patterns = [
            r'(?:居住地|现居住地|住址|地址|所在地)[\s\u3000]*[:：]?\s*([^\n\r]{2,20})',
            r'(?:北京|上海|深圳|广州|杭州|成都|重庆|天津|南京|苏州|武汉|西安|长沙|郑州|青岛|大连|厦门|宁波|无锡|佛山|东莞|石家庄|太原|呼和浩特|沈阳|长春|哈尔滨|合肥|福州|南昌|济南|兰州|西宁|银川|乌鲁木齐|拉萨|海口|南宁|贵阳|昆明)(?:市|自治区|特别行政区)?',
        ]

        # 教育背景模式
        self.education_patterns = [
            r'(?:学历|最高学历|教育背景)[\s\u3000]*[:：]?\s*([^\n\r]{2,10})',
            r'(博士|硕士|研究生|本科|学士|专科|大专|高中|中专)',
        ]

        self.university_patterns = [
            r'(?:毕业院校|学校|大学|院校)[\s\u3000]*[:：]?\s*([^\n\r]{2,30})',
            r'([^\n\r]*(?:大学|学院|技术学院|职业学院|师范|理工|财经|医科|科技大学|工程大学))',
        ]

        # 工作经历模式
        self.company_patterns = [
            r'(?:公司|单位|企业|集团|工作单位|就职于)[\s\u3000]*[:：]?\s*([^\n\r]{2,50})',
            r'([^\n\r]*(?:有限公司|股份有限公司|科技|技术|集团|企业|公司|Ltd|Corp|Inc))',
        ]

        # 时间段模式
        self.time_range_patterns = [
            r'(\d{4})[.\-年]\s*(\d{1,2})[.\-月]?\s*[-~至到]\s*(\d{4})[.\-年]\s*(\d{1,2})[.\-月]?',
            r'(\d{4})[.\-年]\s*(\d{1,2})[.\-月]?\s*[-~至到]\s*(至今|现在|目前)',
            r'(\d{4})[.\-年]\s*[-~至到]\s*(\d{4})[.\-年]',
            r'(\d{4})[.\-年]\s*[-~至到]\s*(至今|现在|目前)',
        ]

        # 技能关键词
        self.skill_keywords = [
            # 编程语言
            'Python', 'Java', 'JavaScript', 'C++', 'C#', 'Go', 'Rust', 'PHP', 'Ruby', 'Swift',
            'Kotlin', 'TypeScript', 'Scala', 'R', 'MATLAB', 'SQL', 'HTML', 'CSS',
            # 框架和工具
            'React', 'Vue', 'Angular', 'Django', 'Flask', 'Spring', 'Node.js', 'Express',
            'Laravel', 'Rails', 'TensorFlow', 'PyTorch', 'Keras', 'Spark', 'Hadoop',
            'Docker', 'Kubernetes', 'Jenkins', 'Git', 'Maven', 'Gradle',
            # 数据库
            'MySQL', 'PostgreSQL', 'MongoDB', 'Redis', 'Oracle', 'SQL Server', 'Elasticsearch',
            # 业务技能
            '产品运营', '数据分析', '项目管理', '团队管理', '市场营销', '用户体验', 'UI设计',
            '产品设计', '商业分析', '财务分析', '人力资源', '供应链管理', '质量管理',
            # 技术技能
            '机器学习', '深度学习', '人工智能', '数据挖掘', '大数据', '云计算', '微服务',
            '分布式系统', '系统架构', '网络安全', '区块链', '物联网', '移动开发', 'Web开发',
        ]

        # 节标题模式（用于识别简历各个部分）
        self.section_patterns = {
            'personal_info': [
                r'(?:个人信息|基本信息|联系方式|个人资料)',
                r'(?:姓名|电话|邮箱|地址)',
            ],
            'education': [
                r'(?:教育背景|教育经历|学习经历|教育情况)',
                r'(?:学历|毕业院校|专业)',
            ],
            'work_experience': [
                r'(?:工作经历|工作经验|职业经历|任职经历|从业经历)',
                r'(?:工作|职位|公司|企业)',
            ],
            'project_experience': [
                r'(?:项目经历|项目经验|参与项目|主要项目)',
                r'(?:项目|负责|开发|实施)',
            ],
            'skills': [
                r'(?:专业技能|技能特长|核心技能|技术技能|掌握技能)',
                r'(?:技能|特长|熟悉|掌握)',
            ],
        }

    def extract_from_mineru_output(self, output_dir: str, source_filename: str) -> ProcessingResult:
        """从MinerU输出目录提取简历信息

        Args:
            output_dir: MinerU处理的输出目录
            source_filename: 原始简历文件名

        Returns:
            ProcessingResult: 处理结果
        """
        start_time = datetime.now()

        try:
            # 查找MinerU输出文件
            content_list_file, middle_file = self._find_mineru_files(output_dir)

            if not content_list_file or not middle_file:
                return ProcessingResult(
                    success=False,
                    error_message=f"未找到MinerU输出文件: {output_dir}",
                    processing_time=(datetime.now() - start_time).total_seconds()
                )

            # 读取JSON文件
            content_list = self._load_json_file(content_list_file)
            middle_json = self._load_json_file(middle_file)

            if not content_list or not middle_json:
                return ProcessingResult(
                    success=False,
                    error_message="无法读取MinerU输出JSON文件",
                    processing_time=(datetime.now() - start_time).total_seconds()
                )

            # 提取简历数据
            resume_data = self._extract_resume_fields(
                content_list, middle_json, source_filename, output_dir
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            return ProcessingResult(
                success=True,
                resume_data=resume_data,
                mineru_output_path=output_dir,
                processing_time=processing_time
            )

        except Exception as e:
            logger.error(f"提取简历信息时出错: {str(e)}")
            return ProcessingResult(
                success=False,
                error_message=f"提取失败: {str(e)}",
                processing_time=(datetime.now() - start_time).total_seconds()
            )

    def _find_mineru_files(self, output_dir: str) -> Tuple[Optional[str], Optional[str]]:
        """查找MinerU输出的JSON文件"""
        output_path = Path(output_dir)

        content_list_file = None
        middle_file = None

        # 递归查找文件
        for file_path in output_path.rglob("*"):
            if file_path.is_file():
                filename = file_path.name
                if filename.endswith("_content_list.json"):
                    content_list_file = str(file_path)
                elif filename.endswith("_middle.json"):
                    middle_file = str(file_path)

        return content_list_file, middle_file

    def _load_json_file(self, file_path: str) -> Optional[Dict[str, Any]]:
        """加载JSON文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"读取文件失败 {file_path}: {str(e)}")
            return None

    def _extract_resume_fields(
        self,
        content_list: List[Dict],
        middle_json: Dict,
        source_filename: str,
        output_dir: str
    ) -> ResumeData:
        """从JSON数据中提取简历字段"""

        # 合并所有文本内容
        all_text = self._extract_all_text(content_list)

        # 创建初始简历数据对象
        resume_data = ResumeData(
            来源文件名=source_filename,
            mineru_输出路径=output_dir,
            原始数据={
                'content_list_length': len(content_list),
                'middle_json_keys': list(middle_json.keys()),
                'extracted_text_length': len(all_text)
            }
        )

        # 提取各个字段
        try:
            resume_data.姓名 = self._extract_name(all_text, content_list)
            resume_data.手机号 = self._extract_phone(all_text)
            resume_data.电子邮箱 = self._extract_email(all_text)
            resume_data.现居住地 = self._extract_location(all_text)

            # 教育背景
            education_info = self._extract_education(all_text, content_list)
            resume_data.最高学历 = education_info.get('highest_degree')
            resume_data.毕业院校 = education_info.get('university')
            resume_data.教育经历 = education_info.get('education_list', [])

            # 工作经历
            work_info = self._extract_work_experience(all_text, content_list)
            resume_data.最近公司 = work_info.get('latest_company')
            resume_data.累计工作年限 = work_info.get('total_years')
            resume_data.工作经历 = work_info.get('work_list', [])

            # 技能和项目
            resume_data.主要技能 = self._extract_skills(all_text, content_list)
            resume_data.项目经历 = self._extract_projects(all_text, content_list)

            # 设置提取状态
            completion_score = resume_data.get_completion_score()
            if completion_score >= 0.7:
                resume_data.抽取状态 = "成功"
            elif completion_score >= 0.4:
                resume_data.抽取状态 = "待人工"
            else:
                resume_data.抽取状态 = "失败"

        except Exception as e:
            logger.error(f"字段提取过程中出错: {str(e)}")
            resume_data.抽取状态 = "失败"
            resume_data.原始数据['error'] = str(e)

        return resume_data

    def _extract_all_text(self, content_list: List[Dict]) -> str:
        """提取所有文本内容"""
        texts = []
        for item in content_list:
            if isinstance(item, dict) and 'content' in item:
                content = item['content']
                if isinstance(content, str):
                    texts.append(content.strip())
        return '\n'.join(texts)

    def _extract_name(self, text: str, content_list: List[Dict]) -> Optional[str]:
        """提取姓名"""
        # 首先尝试在文档开头区域查找
        lines = text.split('\n')[:10]  # 只查看前10行

        for pattern in self.name_patterns:
            for line in lines:
                match = re.search(pattern, line.strip())
                if match:
                    name = match.group(1).strip()
                    # 验证姓名的合理性
                    if self._is_valid_chinese_name(name):
                        return name

        return None

    def _is_valid_chinese_name(self, name: str) -> bool:
        """验证中文姓名的合理性"""
        if not name or len(name) < 2 or len(name) > 4:
            return False

        # 检查是否包含中文字符
        if not re.search(r'[\u4e00-\u9fff]', name):
            return False

        # 排除一些明显不是姓名的词
        invalid_keywords = [
            '简历', '个人', '信息', '联系', '电话', '邮箱', '地址', '学历', '工作', '经历',
            '技能', '项目', '专业', '公司', '职位', '时间', '年龄', '性别', '民族'
        ]

        for keyword in invalid_keywords:
            if keyword in name:
                return False

        return True

    def _extract_phone(self, text: str) -> Optional[str]:
        """提取手机号"""
        for pattern in self.phone_patterns:
            match = re.search(pattern, text)
            if match:
                phone = match.group(1) if match.groups() else match.group(0)  # 取第一个捕获组
                # 清理手机号格式
                phone_clean = re.sub(r'\D', '', phone)
                if re.match(r'^1[3-9]\d{9}$', phone_clean):
                    return phone_clean
        return None

    def _extract_email(self, text: str) -> Optional[str]:
        """提取邮箱"""
        for pattern in self.email_patterns:
            match = re.search(pattern, text)
            if match:
                email = match.group(1) if match.groups() else match.group(0)  # 取第一个捕获组
                # 简单验证邮箱格式
                if '@' in email and '.' in email.split('@')[1]:
                    return email
        return None

    def _extract_location(self, text: str) -> Optional[str]:
        """提取居住地"""
        for pattern in self.location_patterns:
            match = re.search(pattern, text)
            if match:
                location = match.group(1) if match.groups() else match.group(0)
                location = location.strip()
                # 清理地址信息，只保留城市名
                for city_pattern in self.location_patterns[1:]:  # 跳过第一个通用模式
                    city_match = re.search(city_pattern, location)
                    if city_match:
                        return city_match.group()
                # 如果没有匹配到具体城市，返回原始提取结果（截取前20个字符）
                return location[:20]
        return None

    def _extract_education(self, text: str, content_list: List[Dict]) -> Dict[str, Any]:
        """提取教育背景信息"""
        education_info = {
            'highest_degree': None,
            'university': None,
            'education_list': []
        }

        # 提取最高学历
        for pattern in self.education_patterns:
            match = re.search(pattern, text)
            if match:
                degree = match.group(1) if match.groups() else match.group(0)
                degree = degree.strip()
                # 标准化学历名称
                if any(d in degree for d in ['博士', 'PhD', 'Ph.D']):
                    education_info['highest_degree'] = '博士'
                elif any(d in degree for d in ['硕士', '研究生', 'Master', 'MS', 'MA']):
                    education_info['highest_degree'] = '硕士'
                elif any(d in degree for d in ['本科', '学士', 'Bachelor', 'BS', 'BA']):
                    education_info['highest_degree'] = '本科'
                elif any(d in degree for d in ['专科', '大专']):
                    education_info['highest_degree'] = '专科'
                break

        # 提取毕业院校
        for pattern in self.university_patterns:
            match = re.search(pattern, text)
            if match:
                university = match.group(1) if match.groups() else match.group(0)
                university = university.strip()
                # 清理院校名称
                university = re.sub(r'^\d{4}[-年]?\d{1,2}[-月]?', '', university)  # 移除前缀时间
                if len(university) >= 3:
                    education_info['university'] = university
                break

        return education_info

    def _extract_work_experience(self, text: str, content_list: List[Dict]) -> Dict[str, Any]:
        """提取工作经历信息"""
        work_info = {
            'latest_company': None,
            'total_years': None,
            'work_list': []
        }

        # 提取最近公司
        for pattern in self.company_patterns:
            match = re.search(pattern, text)
            if match:
                company = match.group(1) if match.groups() else match.group(0)
                company = company.strip()
                # 清理公司名称
                company = re.sub(r'^\d{4}[-年]?\d{1,2}[-月]?', '', company)  # 移除前缀时间
                if len(company) >= 2:
                    work_info['latest_company'] = company
                break

        # 计算工作年限（基于时间段信息）
        time_ranges = []
        for pattern in self.time_range_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                if isinstance(match, tuple) and len(match) >= 2:
                    time_ranges.append(match)

        if time_ranges:
            # 简单计算：假设第一个时间段是工作开始时间
            try:
                first_year = int(time_ranges[0][0])
                current_year = datetime.now().year
                work_info['total_years'] = current_year - first_year
            except (ValueError, IndexError):
                pass

        return work_info

    def _extract_skills(self, text: str, content_list: List[Dict]) -> List[str]:
        """提取技能列表"""
        found_skills = []

        # 查找技能关键词
        for skill in self.skill_keywords:
            # 不区分大小写的匹配
            if re.search(re.escape(skill), text, re.IGNORECASE):
                found_skills.append(skill)

        # 去重并限制数量
        unique_skills = list(dict.fromkeys(found_skills))  # 保持顺序去重
        return unique_skills[:15]  # 最多返回15个技能

    def _extract_projects(self, text: str, content_list: List[Dict]) -> List[ProjectExperience]:
        """提取项目经历"""
        projects = []

        # 寻找项目相关的文本块
        project_blocks = []
        for item in content_list:
            if isinstance(item, dict) and 'content' in item:
                content = item['content']
                if isinstance(content, str):
                    # 检查是否包含项目相关关键词
                    if any(keyword in content for keyword in ['项目', '负责', '开发', '实施', '参与']):
                        project_blocks.append(content)

        # 从项目块中提取项目信息（简化版本）
        for block in project_blocks[:5]:  # 最多处理5个项目块
            # 查找项目名称和时间
            lines = block.split('\n')
            project_name = None
            time_range = None

            for line in lines:
                # 寻找可能的项目名称
                if not project_name and any(keyword in line for keyword in ['项目', '系统', '平台', '应用']):
                    # 提取项目名称（简化处理）
                    cleaned_line = re.sub(r'^\d+[\.\)]\s*', '', line.strip())  # 移除编号
                    if len(cleaned_line) > 3 and len(cleaned_line) < 50:
                        project_name = cleaned_line[:30]  # 限制长度

                # 寻找时间段
                if not time_range:
                    for pattern in self.time_range_patterns:
                        match = re.search(pattern, line)
                        if match:
                            if len(match.groups()) >= 2:
                                time_range = match.group()
                            break

            if project_name:
                projects.append(ProjectExperience(
                    项目名=project_name,
                    起止时间=time_range or "时间未知",
                    职责描述=block[:200] + "..." if len(block) > 200 else block
                ))

        return projects