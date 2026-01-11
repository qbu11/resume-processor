"""
修复批处理失败的简历提取

用于重新提取已经成功运行MinerU但Claude提取失败的行
"""
import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import glob

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

from claude_extractor import ClaudeExtractor

# 加载环境变量
load_dotenv()

# 设置日志 - 使用UTF-8编码
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('fix_failed_extractions.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 飞书配置
APP_ID = 'cli_a870d0b51439100d'
APP_SECRET = os.getenv("FEISHU_APP_SECRET")
SPREADSHEET_TOKEN = "ZvYissq5khBkkStwMzrcBrj3nde"  # 表格token
SHEET_ID = "ppyDFs"  # 工作表ID
BASE_URL = "https://open.feishu.cn/open-apis"

def get_access_token():
    """获取飞书访问token"""
    import requests

    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    data = {
        "app_id": APP_ID,
        "app_secret": APP_SECRET
    }

    response = requests.post(url, json=data)
    if response.status_code == 200:
        result = response.json()
        if result.get("code") == 0:
            return result["tenant_access_token"]

    raise Exception(f"获取token失败: {response.text}")

def read_spreadsheet_range(token, range_str):
    """读取飞书表格范围"""
    import requests
    import urllib.parse

    range_encoded = urllib.parse.quote(range_str)
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{SPREADSHEET_TOKEN}/values/{range_encoded}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        result = response.json()
        if result.get("code") == 0:
            return result["data"]["valueRange"]["values"]

    raise Exception(f"读取失败: {response.text}")

def update_spreadsheet_range(token, range_str, values):
    """更新飞书表格"""
    import requests

    url = f"{BASE_URL}/sheets/v2/spreadsheets/{SPREADSHEET_TOKEN}/values"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    data = {
        "valueRange": {
            "range": range_str,
            "values": [values]
        }
    }

    response = requests.put(url, headers=headers, json=data)
    if response.status_code == 200:
        result = response.json()
        if result.get("code") == 0:
            return True

    raise Exception(f"更新失败: {response.text}")

def find_markdown_file(output_dir):
    """查找MinerU生成的Markdown文件"""
    pattern = os.path.join(output_dir, "**", "*.md")
    md_files = glob.glob(pattern, recursive=True)
    md_files = [f for f in md_files if not f.endswith('_middle.md')]
    return md_files[0] if md_files else None

def extract_from_output_dir(extractor, output_dir):
    """从输出目录提取简历信息"""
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

    try:
        # 查找Markdown文件
        markdown_file = find_markdown_file(output_dir)

        if not markdown_file or not os.path.exists(markdown_file):
            result["错误信息"] = "未找到Markdown文件"
            logger.warning(f"未找到Markdown文件: {output_dir}")
            return result

        # 读取Markdown内容
        with open(markdown_file, 'r', encoding='utf-8') as f:
            markdown_text = f.read()

        logger.info(f"读取Markdown文件: {markdown_file} ({len(markdown_text)} 字符)")

        # 使用Claude提取信息
        extracted_data = extractor.extract_from_markdown(markdown_text, timeout=60)

        if "error" in extracted_data:
            result["错误信息"] = extracted_data["error"]
            result["处理状态"] = "待人工"
            logger.warning(f"Claude提取失败: {extracted_data['error']}")
            return result

        # 提取字段和置信度
        fields = extracted_data.get("fields", {})
        confidence = extracted_data.get("confidence", {})

        # 只写入高置信度字段
        confidence_threshold = 0.7
        for field_name in ["姓名", "手机号", "电子邮箱", "现居住地",
                           "最高学历", "毕业院校", "累计工作年限",
                           "最近公司", "主要技能", "项目经历"]:
            value = fields.get(field_name)
            conf = confidence.get(field_name, 0)

            if conf >= confidence_threshold and value:
                result[field_name] = str(value) if value else ""

        # 设置处理状态
        extracted_fields = ["姓名", "手机号", "电子邮箱", "现居住地",
                           "最高学历", "毕业院校", "累计工作年限",
                           "最近公司", "主要技能", "项目经历"]
        extracted_count = sum(1 for f in extracted_fields if result[f])

        if extracted_count >= 6:
            result["处理状态"] = "成功"
        elif extracted_count >= 3:
            result["处理状态"] = "待人工"
            result["错误信息"] = "部分字段置信度不足"
        else:
            result["处理状态"] = "待人工"
            result["错误信息"] = "提取字段过少"

        logger.info(f"提取完成: {extracted_count}/10 个字段, 状态: {result['处理状态']}")

    except Exception as e:
        logger.error(f"提取异常: {str(e)}", exc_info=True)
        result["处理状态"] = "失败"
        result["错误信息"] = f"提取异常: {str(e)}"

    return result

def fix_row(row_num):
    """修复单行"""
    logger.info("=" * 80)
    logger.info(f"开始修复第 {row_num} 行")
    logger.info("=" * 80)

    # 初始化Claude提取器
    api_key = os.getenv("CLAUDE_API_KEY")
    base_url = os.getenv("CLAUDE_BASE_URL")
    model = os.getenv("CLAUDE_MODEL", "claude-4-5-sonnet-20250912")

    extractor = ClaudeExtractor(api_key, base_url, model)
    logger.info("Claude提取器初始化成功")

    # 构造输出目录路径
    output_base = "Output/feishu_batch"

    # 查找对应的输出目录
    pattern = os.path.join(output_base, f"row{row_num}_*")
    matching_dirs = glob.glob(pattern)

    if not matching_dirs:
        logger.error(f"未找到第 {row_num} 行的输出目录")
        return False

    output_dir = matching_dirs[0]
    logger.info(f"找到输出目录: {output_dir}")

    # 提取简历信息
    result = extract_from_output_dir(extractor, output_dir)

    # 显示提取结果
    logger.info("\n提取结果:")
    logger.info(f"  姓名: {result['姓名']}")
    logger.info(f"  手机号: {result['手机号']}")
    logger.info(f"  邮箱: {result['电子邮箱']}")
    logger.info(f"  学历: {result['最高学历']}")
    logger.info(f"  院校: {result['毕业院校']}")
    logger.info(f"  技能: {result['主要技能'][:50]}..." if len(result['主要技能']) > 50 else f"  技能: {result['主要技能']}")
    logger.info(f"  状态: {result['处理状态']}")

    # 获取访问token
    try:
        token = get_access_token()
        logger.info("成功获取飞书访问token")

        # 构造更新数据（F列到R列，共13列）
        update_values = [
            result["姓名"],
            result["手机号"],
            result["电子邮箱"],
            result["现居住地"],
            result["最高学历"],
            result["毕业院校"],
            result["累计工作年限"],
            result["最近公司"],
            result["主要技能"],
            result["项目经历"],
            result["处理状态"],
            result["处理时间"],
            result["错误信息"]
        ]

        # 更新飞书表格（使用SHEET_ID作为工作表ID）
        range_str = f"{SHEET_ID}!F{row_num}:R{row_num}"
        update_spreadsheet_range(token, range_str, update_values)

        logger.info(f"✓ 成功更新第 {row_num} 行")
        return True

    except Exception as e:
        logger.error(f"更新飞书表格失败: {str(e)}")
        return False

def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='修复批处理失败的简历提取')
    parser.add_argument('--rows', type=str, required=True,
                       help='要修复的行号，可以是单个行号或范围，例如: 541 或 540-545')

    args = parser.parse_args()

    # 解析行号
    if '-' in args.rows:
        start, end = map(int, args.rows.split('-'))
        rows = list(range(start, end + 1))
    else:
        rows = [int(args.rows)]

    logger.info("=" * 80)
    logger.info(f"修复失败的简历提取 - 行号: {rows}")
    logger.info(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)

    success_count = 0
    fail_count = 0

    for row_num in rows:
        try:
            if fix_row(row_num):
                success_count += 1
            else:
                fail_count += 1
        except Exception as e:
            logger.error(f"修复第 {row_num} 行时发生异常: {str(e)}", exc_info=True)
            fail_count += 1

    logger.info("=" * 80)
    logger.info("修复完成！")
    logger.info(f"成功: {success_count}")
    logger.info(f"失败: {fail_count}")
    logger.info("=" * 80)

if __name__ == "__main__":
    main()
