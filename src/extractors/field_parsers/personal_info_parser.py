"""
姓名和联系方式解析器

专门处理中文简历中的姓名、手机号、邮箱等个人基本信息的提取。
"""

import re
from typing import Optional, List, Dict, Any


class PersonalInfoParser:
    """个人基本信息解析器"""

    def __init__(self):
        self.setup_patterns()

    def setup_patterns(self):
        """设置匹配模式"""
        # 中文姓名模式 - 优先级从高到低
        self.name_patterns = [
            # 1. 明确标注的姓名
            r'(?:姓名|姓\s*名)[\s\u3000]*[:：]\s*([^\s\n\r\u3000]{2,4})',
            r'(?:Name|name|NAME)[\s\u3000]*[:：]\s*([^\s\n\r\u3000]{2,4})',

            # 2. 在简历开头的姓名（通常在第一行或第二行）
            r'^([^\s\n\r\u3000]{2,4})(?:\s|$)',  # 行首的2-4个字符

            # 3. 在联系信息附近的姓名
            r'([^\s\n\r\u3000]{2,4})(?=.*(?:电话|手机|邮箱|Tel|Email))',
        ]

        # 手机号模式
        self.phone_patterns = [
            # 明确标注的手机号
            r'(?:手机|电话|联系电话|手机号|移动电话|Tel|Mobile|Phone)[\s\u3000]*[:：]?\s*([1][3-9]\d{9})',
            # 带分隔符的手机号
            r'([1][3-9]\d{1}[-\s]\d{4}[-\s]\d{4})',
            # 纯数字手机号
            r'(?<!\d)([1][3-9]\d{9})(?!\d)',
        ]

        # 邮箱模式
        self.email_patterns = [
            # 明确标注的邮箱
            r'(?:邮箱|电子邮箱|Email|E-mail|email|电邮)[\s\u3000]*[:：]?\s*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',
            # 纯邮箱格式
            r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',
        ]

        # 常见中文姓氏（用于验证）
        self.common_surnames = [
            '李', '王', '张', '刘', '陈', '杨', '赵', '黄', '周', '吴',
            '徐', '孙', '胡', '朱', '高', '林', '何', '郭', '马', '罗',
            '梁', '宋', '郑', '谢', '韩', '唐', '冯', '于', '董', '萧',
            '程', '曹', '袁', '邓', '许', '傅', '沈', '曾', '彭', '吕',
            '苏', '卢', '蒋', '蔡', '贾', '丁', '魏', '薛', '叶', '阎',
            '余', '潘', '杜', '戴', '夏', '钟', '汪', '田', '任', '姜',
            '范', '方', '石', '姚', '谭', '廖', '邹', '熊', '金', '陆',
        ]

    def extract_name(self, text: str, content_blocks: List[Dict] = None) -> Optional[str]:
        """提取姓名"""
        if not text:
            return None

        # 按优先级尝试不同的提取方法
        candidates = []

        # 方法1：使用正则表达式模式匹配
        for pattern in self.name_patterns:
            matches = re.finditer(pattern, text, re.MULTILINE)
            for match in matches:
                # Get the first capture group, or the whole match if no groups
                name_candidate = match.group(1) if match.groups() else match.group(0)
                name_candidate = name_candidate.strip()
                if self._is_valid_name(name_candidate):
                    candidates.append((name_candidate, self._calculate_name_confidence(name_candidate, text)))

        # 方法2：分析文档结构，查找位于顶部的可能姓名
        if content_blocks:
            top_candidates = self._extract_from_document_structure(content_blocks)
            for candidate in top_candidates:
                if self._is_valid_name(candidate):
                    candidates.append((candidate, self._calculate_name_confidence(candidate, text)))

        # 选择置信度最高的候选者
        if candidates:
            candidates.sort(key=lambda x: x[1], reverse=True)
            return candidates[0][0]

        return None

    def extract_phone(self, text: str) -> Optional[str]:
        """提取手机号"""
        if not text:
            return None

        for pattern in self.phone_patterns:
            match = re.search(pattern, text)
            if match:
                # Get the first capture group, or the whole match if no groups
                phone = match.group(1) if match.groups() else match.group(0)
                # 清理手机号格式
                phone_clean = re.sub(r'[^\d]', '', phone)
                if self._is_valid_phone(phone_clean):
                    return phone_clean

        return None

    def extract_email(self, text: str) -> Optional[str]:
        """提取邮箱"""
        if not text:
            return None

        for pattern in self.email_patterns:
            match = re.search(pattern, text)
            if match:
                # Get the first capture group, or the whole match if no groups
                email = match.group(1) if match.groups() else match.group(0)
                if self._is_valid_email(email):
                    return email.lower()  # 统一转为小写

        return None

    def _extract_from_document_structure(self, content_blocks: List[Dict]) -> List[str]:
        """从文档结构中提取可能的姓名"""
        candidates = []

        # 查看前几个内容块
        for i, block in enumerate(content_blocks[:5]):
            if not isinstance(block, dict) or 'content' not in block:
                continue

            content = block['content']
            if not isinstance(content, str):
                continue

            # 在早期出现的短文本块中查找姓名
            content = content.strip()
            if len(content) >= 2 and len(content) <= 6:
                # 去除明显的非姓名内容
                if not any(keyword in content for keyword in ['简历', '个人', '信息', '联系', '电话', '邮箱']):
                    # 检查是否像姓名
                    if re.match(r'^[\u4e00-\u9fff]{2,4}$', content):
                        candidates.append(content)

        return candidates

    def _is_valid_name(self, name: str) -> bool:
        """验证姓名的有效性"""
        if not name or len(name) < 2 or len(name) > 4:
            return False

        # 必须包含中文字符
        if not re.match(r'^[\u4e00-\u9fff]+$', name):
            return False

        # 检查是否包含常见姓氏
        has_common_surname = name[0] in self.common_surnames

        # 排除明显不是姓名的词汇
        invalid_patterns = [
            r'简历|个人|信息|联系|电话|邮箱|地址|学历|工作|经历|技能|项目|专业|公司|职位',
            r'时间|年龄|性别|民族|政治|党员|未婚|已婚|身高|体重|血型|户籍|现居|毕业|学校',
            r'姓名|手机|固话|QQ|微信|生日|出生|证件|身份|驾照|英语|等级|计算机|职称',
        ]

        for pattern in invalid_patterns:
            if re.search(pattern, name):
                return False

        # 如果包含常见姓氏，更可能是真名
        if has_common_surname:
            return True

        # 对于不包含常见姓氏的，进行更严格的检查
        # 检查字符的合理性（避免生僻字组合）
        return len(name) >= 2

    def _calculate_name_confidence(self, name: str, full_text: str) -> float:
        """计算姓名的置信度"""
        confidence = 0.0

        # 基础分数
        confidence += 0.2

        # 姓氏检查
        if name[0] in self.common_surnames:
            confidence += 0.3

        # 长度检查（2-3个字符最常见）
        if len(name) in [2, 3]:
            confidence += 0.2
        elif len(name) == 4:
            confidence += 0.1

        # 上下文检查：是否出现在简历开头
        text_lines = full_text.split('\n')[:3]
        early_text = '\n'.join(text_lines)
        if name in early_text:
            confidence += 0.2

        # 是否与联系方式一起出现
        contact_keywords = ['电话', '手机', '邮箱', '地址', 'Tel', 'Email']
        name_context = self._get_text_around(full_text, name, 50)
        if any(keyword in name_context for keyword in contact_keywords):
            confidence += 0.1

        return min(confidence, 1.0)

    def _get_text_around(self, text: str, target: str, window: int) -> str:
        """获取目标文本周围的上下文"""
        index = text.find(target)
        if index == -1:
            return ""

        start = max(0, index - window)
        end = min(len(text), index + len(target) + window)
        return text[start:end]

    def _is_valid_phone(self, phone: str) -> bool:
        """验证手机号有效性"""
        if not phone or len(phone) != 11:
            return False

        # 检查中国手机号格式
        if not re.match(r'^1[3-9]\d{9}$', phone):
            return False

        # 排除一些明显无效的号码
        invalid_patterns = [
            r'^1{11}$',  # 全是1
            r'^(\d)\1{10}$',  # 全是同一数字
            r'^12345678901$',  # 连续数字
        ]

        for pattern in invalid_patterns:
            if re.match(pattern, phone):
                return False

        return True

    def _is_valid_email(self, email: str) -> bool:
        """验证邮箱有效性"""
        if not email or '@' not in email:
            return False

        # 基本格式检查
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return False

        # 检查域名是否合理
        domain = email.split('@')[1]
        if '.' not in domain:
            return False

        # 排除一些明显无效的邮箱
        invalid_domains = ['example.com', 'test.com', 'temp.com']
        if domain.lower() in invalid_domains:
            return False

        return True