"""
Claude API简历信息提取器

使用Claude API从Markdown格式的简历中提取结构化信息
"""
import json
import logging
from typing import Dict, Any
import requests

logger = logging.getLogger(__name__)


class ClaudeExtractor:
    """使用Claude API提取简历信息"""

    def __init__(self, api_key: str, base_url: str, model: str = "claude-4-5-sonnet-20250912"):
        """初始化Claude提取器

        Args:
            api_key: Claude API密钥
            base_url: API基础URL
            model: 使用的模型名称
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.model = model

    def extract_from_markdown(self, markdown_text: str, timeout: int = 30) -> Dict[str, Any]:
        """从Markdown文本提取简历信息

        Args:
            markdown_text: Markdown格式的简历内容
            timeout: 请求超时时间（秒）

        Returns:
            包含提取字段和置信度的字典
            {
                "fields": {字段名: 值},
                "confidence": {字段名: 置信度分数(0-1)}
            }
        """
        try:
            # 构造提示词
            prompt = self._build_extraction_prompt(markdown_text)

            # 调用Claude API
            response = self._call_claude_api(prompt, timeout)

            # 解析响应
            result = self._parse_response(response)

            return result

        except Exception as e:
            logger.error(f"Claude API调用异常: {str(e)}")
            return {
                "fields": {},
                "confidence": {},
                "error": str(e)
            }

    def _build_extraction_prompt(self, markdown_text: str) -> str:
        """构建提取提示词"""
        prompt = f"""请从以下简历内容中提取结构化信息。

简历内容：
```markdown
{markdown_text[:8000]}
```

请提取以下字段，并为每个字段评估置信度（0-1）：

1. 姓名：候选人的中文姓名
2. 手机号：11位中国手机号
3. 电子邮箱：邮箱地址
4. 现居住地：当前居住城市（如"北京市"）
5. 最高学历：学历等级（本科/硕士/博士/专科）
6. 毕业院校：最高学历的学校名称
7. 累计工作年限：数字，保留1位小数（如3.5）
8. 最近公司：最新工作单位名称
9. 主要技能：技能列表，用逗号分隔
10. 项目经历：最多3个项目，格式"项目名(时间)"，用分号分隔

请以JSON格式返回，包含两个部分：
1. fields: 提取的字段值
2. confidence: 每个字段的置信度分数(0-1)

**重要规则**：
- 如果字段不存在或无法确定，fields中该字段值为null，confidence为0
- 置信度评估：明确找到=1.0，推断得到=0.5-0.8，不确定=0.0-0.4
- 手机号必须是11位数字，否则置信度为0
- 邮箱必须包含@和域名，否则置信度为0
- 工作年限需要根据时间段计算
- 只返回JSON，不要有其他说明文字

输出格式示例：
{{
  "fields": {{
    "姓名": "张三",
    "手机号": "13812345678",
    "电子邮箱": "zhangsan@example.com",
    "现居住地": "上海市",
    "最高学历": "硕士",
    "毕业院校": "复旦大学",
    "累计工作年限": "3.5",
    "最近公司": "某科技公司",
    "主要技能": "Python, 数据分析, 产品设计",
    "项目经历": "电商平台(2022-2024); 用户增长系统(2021-2022)"
  }},
  "confidence": {{
    "姓名": 0.95,
    "手机号": 1.0,
    "电子邮箱": 1.0,
    "现居住地": 0.8,
    "最高学历": 0.9,
    "毕业院校": 0.9,
    "累计工作年限": 0.7,
    "最近公司": 0.95,
    "主要技能": 0.85,
    "项目经历": 0.75
  }}
}}"""

        return prompt

    def _call_claude_api(self, prompt: str, timeout: int) -> Dict[str, Any]:
        """调用Claude API"""
        # 构造请求
        url = f"{self.base_url}/v1/chat/completions"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        data = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.1,  # 低温度，更确定性的输出
            "max_tokens": 2000
        }

        logger.info(f"调用Claude API: {self.model}")

        # 发送请求
        response = requests.post(url, json=data, headers=headers, timeout=timeout)

        if response.status_code != 200:
            raise Exception(f"API请求失败: {response.status_code}, {response.text}")

        result = response.json()

        # 检查响应格式
        if "choices" not in result or len(result["choices"]) == 0:
            raise Exception(f"API响应格式错误: {result}")

        return result

    def _parse_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """解析API响应"""
        try:
            # 提取内容
            content = response["choices"][0]["message"]["content"]

            # 清理可能的markdown代码块标记
            content = content.strip()
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()

            # 解析JSON
            extracted_data = json.loads(content)

            # 验证格式
            if "fields" not in extracted_data or "confidence" not in extracted_data:
                raise Exception("响应缺少必需字段")

            logger.info(f"成功提取 {len(extracted_data['fields'])} 个字段")

            return extracted_data

        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {e}")
            logger.error(f"原始内容: {content[:500]}")
            return {
                "fields": {},
                "confidence": {},
                "error": f"JSON解析失败: {str(e)}"
            }
        except Exception as e:
            logger.error(f"响应解析异常: {e}")
            return {
                "fields": {},
                "confidence": {},
                "error": str(e)
            }


def test_extractor():
    """测试提取器"""
    import os
    from dotenv import load_dotenv

    load_dotenv()

    # 从环境变量获取配置
    api_key = os.getenv("CLAUDE_API_KEY")
    base_url = os.getenv("CLAUDE_BASE_URL")
    model = os.getenv("CLAUDE_MODEL", "claude-4-5-sonnet-20250912")

    if not api_key:
        print("错误: 未配置CLAUDE_API_KEY")
        return

    # 创建提取器
    extractor = ClaudeExtractor(api_key, base_url, model)

    # 测试样本
    sample_markdown = """
# 张三的简历

## 基本信息
- 姓名：张三
- 电话：13812345678
- 邮箱：zhangsan@example.com
- 现居：上海市浦东新区

## 教育背景
- 2018-2021 复旦大学 计算机科学与技术 硕士
- 2014-2018 同济大学 软件工程 本科

## 工作经历
### 阿里巴巴 | 高级产品经理 | 2021.07 - 2024.10
负责电商推荐系统产品设计

### 字节跳动 | 产品经理 | 2019.07 - 2021.06
负责内容推荐产品

## 技能
Python, 数据分析, 产品设计, SQL, Axure

## 项目经历
### 智能推荐引擎优化 (2023.01-2024.10)
优化推荐算法，CTR提升30%
    """

    print("测试Claude提取器...")
    print("=" * 80)

    result = extractor.extract_from_markdown(sample_markdown)

    print("\n提取结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\n高置信度字段（≥0.7）:")
    if "fields" in result and "confidence" in result:
        for field, value in result["fields"].items():
            conf = result["confidence"].get(field, 0)
            if conf >= 0.7:
                print(f"  {field}: {value} (置信度: {conf})")


if __name__ == "__main__":
    test_extractor()
