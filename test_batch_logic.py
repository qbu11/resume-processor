"""直接测试批处理的提取逻辑"""
import os
import sys
import json
import logging
from datetime import datetime
from dotenv import load_dotenv

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

# 设置日志 - 使用UTF-8编码
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('debug_extraction.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

from claude_extractor import ClaudeExtractor

load_dotenv()

# 初始化提取器
api_key = os.getenv("CLAUDE_API_KEY")
base_url = os.getenv("CLAUDE_BASE_URL")
model = os.getenv("CLAUDE_MODEL", "claude-4-5-sonnet-20250912")

logger.info("=" * 80)
logger.info("开始测试第541行提取逻辑")
logger.info("=" * 80)

# 创建提取器
extractor = ClaudeExtractor(api_key, base_url, model)
logger.info("Claude提取器初始化成功")

# 查找Markdown文件
output_dir = r"Output\feishu_batch\row541_简历__1_"
import glob
pattern = os.path.join(output_dir, "**", "*.md")
md_files = glob.glob(pattern, recursive=True)
md_files = [f for f in md_files if not f.endswith('_middle.md')]

if md_files:
    markdown_file = md_files[0]
    logger.info(f"找到Markdown文件: {markdown_file}")

    # 读取内容
    with open(markdown_file, 'r', encoding='utf-8') as f:
        markdown_text = f.read()

    logger.info(f"Markdown内容长度: {len(markdown_text)} 字符")

    # 执行提取
    logger.info("开始Claude提取...")
    extracted_data = extractor.extract_from_markdown(markdown_text, timeout=60)

    logger.info(f"提取结果: error={extracted_data.get('error', 'None')}")

    if "error" not in extracted_data:
        fields = extracted_data.get("fields", {})
        confidence = extracted_data.get("confidence", {})

        logger.info(f"提取到 {len(fields)} 个字段")

        # 模拟批处理逻辑
        result = {
            "姓名": "",
            "手机号": "",
            "电子邮箱": "",
            "现居住地": "",
            "最高学历": "",
            "毕业院校": "",
            "累计工作年限": "",
            "最近公司": "",
            "主要技能": "",
            "项目经历": "",
            "处理状态": "失败",
            "处理时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "错误信息": ""
        }

        confidence_threshold = 0.7
        has_low_confidence = False

        for field_name in ["姓名", "手机号", "电子邮箱", "现居住地",
                           "最高学历", "毕业院校", "累计工作年限",
                           "最近公司", "主要技能", "项目经历"]:
            value = fields.get(field_name)
            conf = confidence.get(field_name, 0)

            logger.debug(f"字段 {field_name}: value={value}, conf={conf}")

            if conf >= confidence_threshold and value:
                result[field_name] = str(value) if value else ""
                logger.info(f"[OK] {field_name}: {value} (置信度: {conf:.2f})")
            elif conf > 0 and conf < confidence_threshold:
                has_low_confidence = True
                logger.info(f"[LOW] {field_name} 置信度不足: {conf:.2f}")
            else:
                logger.info(f"[MISS] {field_name}: 未提取")

        # 计算提取成功的字段数
        extracted_fields = ["姓名", "手机号", "电子邮箱", "现居住地",
                           "最高学历", "毕业院校", "累计工作年限",
                           "最近公司", "主要技能", "项目经历"]
        extracted_count = sum(1 for f in extracted_fields if result[f])

        logger.info("=" * 80)
        logger.info(f"提取完成: {extracted_count}/10 个字段")
        logger.info(f"有低置信度字段: {has_low_confidence}")

        # 判断处理状态
        if extracted_count >= 6:
            result["处理状态"] = "成功"
        elif has_low_confidence or extracted_count >= 3:
            result["处理状态"] = "待人工"
            result["错误信息"] = "部分字段置信度不足"
        else:
            result["处理状态"] = "待人工"
            result["错误信息"] = "提取字段过少"

        logger.info(f"最终处理状态: {result['处理状态']}")
        logger.info(f"错误信息: {result['错误信息']}")
        logger.info("=" * 80)

        # 输出结果供查看
        logger.info("\n最终结果:")
        for k, v in result.items():
            logger.info(f"  {k}: {v}")

    else:
        logger.error(f"Claude提取失败: {extracted_data['error']}")

else:
    logger.error("未找到Markdown文件")
