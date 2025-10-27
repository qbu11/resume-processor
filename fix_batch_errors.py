#!/usr/bin/env python3
"""
批处理错误修复脚本
解决"Request interrupted by user"等常见错误
"""
import os
import sys
import logging
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def check_env_config():
    """检查环境变量配置"""
    logger.info("=" * 80)
    logger.info("检查环境变量配置")
    logger.info("=" * 80)

    issues = []
    warnings = []

    # 检查Claude API配置
    claude_key = os.getenv("CLAUDE_API_KEY")
    claude_url = os.getenv("CLAUDE_BASE_URL")
    claude_model = os.getenv("CLAUDE_MODEL")
    claude_timeout = os.getenv("CLAUDE_TIMEOUT", "30")

    if not claude_key:
        issues.append("❌ CLAUDE_API_KEY未配置")
    else:
        logger.info(f"✓ CLAUDE_API_KEY: {'*' * 20}{claude_key[-10:]}")

    if not claude_url:
        issues.append("❌ CLAUDE_BASE_URL未配置")
    else:
        logger.info(f"✓ CLAUDE_BASE_URL: {claude_url}")

    if claude_model:
        logger.info(f"✓ CLAUDE_MODEL: {claude_model}")
        # 检查模型名称是否正确
        if "claude" not in claude_model.lower():
            warnings.append(f"⚠️  CLAUDE_MODEL可能不正确: {claude_model}")
    else:
        warnings.append("⚠️  CLAUDE_MODEL未配置，将使用默认值")

    timeout_val = int(claude_timeout)
    if timeout_val < 60:
        warnings.append(f"⚠️  CLAUDE_TIMEOUT={timeout_val}秒 较短，建议设置为60-120秒")
    else:
        logger.info(f"✓ CLAUDE_TIMEOUT: {timeout_val}秒")

    # 检查飞书配置
    feishu_id = os.getenv("FEISHU_APP_ID")
    feishu_secret = os.getenv("FEISHU_APP_SECRET")

    if not feishu_id or not feishu_secret:
        issues.append("❌ 飞书APP_ID或APP_SECRET未配置")
    else:
        logger.info(f"✓ FEISHU_APP_ID: {feishu_id}")
        logger.info(f"✓ FEISHU_APP_SECRET: {'*' * 20}")

    # 输出结果
    logger.info("")
    if issues:
        logger.error("发现配置错误:")
        for issue in issues:
            logger.error(f"  {issue}")

    if warnings:
        logger.warning("发现配置警告:")
        for warning in warnings:
            logger.warning(f"  {warning}")

    if not issues and not warnings:
        logger.info("✓ 所有配置检查通过")

    logger.info("=" * 80)

    return len(issues) == 0


def create_improved_extractor():
    """创建改进的Claude提取器"""
    content = '''"""
改进的Claude API简历信息提取器
增加重试机制和更长的超时时间
"""
import json
import logging
import time
from typing import Dict, Any
import requests

logger = logging.getLogger(__name__)


class ImprovedClaudeExtractor:
    """改进的Claude提取器，支持重试和更长超时"""

    def __init__(self, api_key: str, base_url: str, model: str = None):
        """初始化提取器

        Args:
            api_key: Claude API密钥
            base_url: API基础URL
            model: 使用的模型名称（可选）
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        # 使用环境变量中的模型，如果没有则使用传入的，最后使用默认值
        import os
        self.model = os.getenv("CLAUDE_MODEL") or model or "claude-sonnet-4-20250514"

        # 从环境变量读取超时时间，默认90秒
        self.timeout = int(os.getenv("CLAUDE_TIMEOUT", "90"))
        self.max_retries = 3
        self.retry_delay = 2  # 秒

        logger.info(f"初始化Claude提取器: model={self.model}, timeout={self.timeout}s")

    def extract_from_markdown(self, markdown_text: str) -> Dict[str, Any]:
        """从Markdown文本提取简历信息（带重试）

        Args:
            markdown_text: Markdown格式的简历内容

        Returns:
            包含提取字段和置信度的字典
        """
        for attempt in range(self.max_retries):
            try:
                if attempt > 0:
                    logger.info(f"重试 {attempt}/{self.max_retries}...")
                    time.sleep(self.retry_delay)

                # 构造提示词
                prompt = self._build_extraction_prompt(markdown_text)

                # 调用API
                response = self._call_claude_api(prompt)

                # 解析响应
                result = self._parse_response(response)

                # 成功返回
                return result

            except requests.exceptions.Timeout as e:
                logger.warning(f"API请求超时 (attempt {attempt + 1}/{self.max_retries}): {e}")
                if attempt == self.max_retries - 1:
                    return {
                        "fields": {},
                        "confidence": {},
                        "error": f"API请求超时 ({self.timeout}s)"
                    }

            except requests.exceptions.RequestException as e:
                logger.warning(f"网络请求错误 (attempt {attempt + 1}/{self.max_retries}): {e}")
                if attempt == self.max_retries - 1:
                    return {
                        "fields": {},
                        "confidence": {},
                        "error": f"网络请求失败: {str(e)}"
                    }

            except Exception as e:
                logger.error(f"未知错误: {str(e)}")
                return {
                    "fields": {},
                    "confidence": {},
                    "error": str(e)
                }

        return {
            "fields": {},
            "confidence": {},
            "error": "重试次数已用尽"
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

    def _call_claude_api(self, prompt: str) -> Dict[str, Any]:
        """调用Claude API"""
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
            "temperature": 0.1,
            "max_tokens": 2000
        }

        logger.info(f"调用Claude API: {self.model} (timeout={self.timeout}s)")

        # 发送请求，使用配置的超时时间
        response = requests.post(url, json=data, headers=headers, timeout=self.timeout)

        if response.status_code != 200:
            raise Exception(f"API请求失败: {response.status_code}, {response.text}")

        result = response.json()

        if "choices" not in result or len(result["choices"]) == 0:
            raise Exception(f"API响应格式错误: {result}")

        return result

    def _parse_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """解析API响应"""
        try:
            content = response["choices"][0]["message"]["content"]

            # 清理markdown代码块标记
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
'''

    output_file = "scripts/improved_claude_extractor.py"
    os.makedirs("scripts", exist_ok=True)

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(content)

    logger.info(f"✓ 已创建改进的提取器: {output_file}")
    return output_file


def update_env_file():
    """更新.env文件的超时配置"""
    env_file = ".env"

    if not os.path.exists(env_file):
        logger.error(f"未找到 {env_file} 文件")
        return False

    # 读取现有配置
    with open(env_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    # 更新超时配置
    updated = False
    for i, line in enumerate(lines):
        if line.startswith("CLAUDE_TIMEOUT"):
            old_value = line.strip()
            lines[i] = "CLAUDE_TIMEOUT=90\n"
            logger.info(f"更新超时配置: {old_value} -> CLAUDE_TIMEOUT=90")
            updated = True
            break

    # 如果没找到，添加配置
    if not updated:
        # 找到Claude配置区域
        for i, line in enumerate(lines):
            if "CLAUDE_API_KEY" in line:
                # 在这个区域后面插入
                insert_pos = i + 1
                while insert_pos < len(lines) and not lines[insert_pos].startswith("#"):
                    insert_pos += 1
                lines.insert(insert_pos, "CLAUDE_TIMEOUT=90\n")
                logger.info("添加超时配置: CLAUDE_TIMEOUT=90")
                updated = True
                break

    # 写回文件
    if updated:
        with open(env_file, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        logger.info(f"✓ 已更新 {env_file}")
        return True
    else:
        logger.warning("未找到CLAUDE配置区域，请手动添加 CLAUDE_TIMEOUT=90")
        return False


def show_recommendations():
    """显示修复建议"""
    logger.info("")
    logger.info("=" * 80)
    logger.info("修复建议")
    logger.info("=" * 80)

    recommendations = [
        "1. 已将CLAUDE_TIMEOUT从30秒增加到90秒",
        "2. 创建了改进的Claude提取器，支持3次重试",
        "3. 建议使用改进的批处理器：",
        "   python fix_batch_errors.py --test",
        "",
        "4. 如果仍然出现超时，可以:",
        "   - 增加 .env 中的 CLAUDE_TIMEOUT 到 120",
        "   - 减少每批处理的数量（--limit 5）",
        "   - 检查网络连接稳定性",
        "",
        "5. 如果错误信息是 'Request interrupted by user':",
        "   - 这通常是API代理问题",
        "   - 检查 CLAUDE_BASE_URL 是否可访问",
        "   - 尝试使用官方API地址（需要API Key）",
        "",
        "6. 监控MinerU处理时间:",
        "   - 首次处理会加载模型（约10秒）",
        "   - 后续处理应该更快",
        "   - 如果每次都很慢，可能是内存问题"
    ]

    for rec in recommendations:
        logger.info(rec)

    logger.info("=" * 80)


def test_claude_connection():
    """测试Claude API连接"""
    logger.info("")
    logger.info("=" * 80)
    logger.info("测试Claude API连接")
    logger.info("=" * 80)

    try:
        # 导入改进的提取器
        sys.path.insert(0, 'scripts')
        from improved_claude_extractor import ImprovedClaudeExtractor

        api_key = os.getenv("CLAUDE_API_KEY")
        base_url = os.getenv("CLAUDE_BASE_URL")

        if not api_key or not base_url:
            logger.error("Claude API配置不完整")
            return False

        extractor = ImprovedClaudeExtractor(api_key, base_url)

        # 使用简单的测试文本
        test_text = """
# 张三
电话: 13812345678
邮箱: test@example.com
"""

        logger.info("发送测试请求...")
        result = extractor.extract_from_markdown(test_text)

        if "error" in result:
            logger.error(f"❌ API调用失败: {result['error']}")
            return False
        else:
            logger.info("✓ API连接正常")
            logger.info(f"提取到 {len(result.get('fields', {}))} 个字段")
            return True

    except ImportError as e:
        logger.error(f"导入错误: {e}")
        logger.info("请先运行: python fix_batch_errors.py")
        return False
    except Exception as e:
        logger.error(f"测试失败: {e}")
        return False


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="批处理错误修复工具")
    parser.add_argument('--test', action='store_true', help='测试Claude API连接')
    parser.add_argument('--check-only', action='store_true', help='仅检查配置，不做修改')

    args = parser.parse_args()

    logger.info("批处理错误修复工具")
    logger.info("")

    # 1. 检查环境配置
    config_ok = check_env_config()

    if not config_ok:
        logger.error("请先修复环境配置错误")
        return 1

    if args.check_only:
        logger.info("仅检查模式，退出")
        return 0

    # 2. 创建改进的提取器
    logger.info("")
    logger.info("创建改进的Claude提取器...")
    create_improved_extractor()

    # 3. 更新.env文件
    logger.info("")
    logger.info("更新环境配置...")
    update_env_file()

    # 4. 测试连接（如果指定）
    if args.test:
        test_claude_connection()

    # 5. 显示建议
    show_recommendations()

    logger.info("")
    logger.info("✓ 修复完成！现在可以重新运行批处理脚本")
    logger.info("")

    return 0


if __name__ == "__main__":
    sys.exit(main())
