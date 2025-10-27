"""
使用原始file_token直接创建附件字段的测试脚本
测试在多维表格中直接使用电子表格中的file_token
"""
import os
import sys
import requests
import json
import time
from pathlib import Path
from dotenv import load_dotenv

# 设置输出编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

load_dotenv()

# 飞书配置
APP_ID = os.getenv('FEISHU_APP_ID', 'cli_a870d0b51439100d')
APP_SECRET = os.getenv('FEISHU_APP_SECRET')
BASE_URL = "https://open.feishu.cn/open-apis"

# 搬家目录
BASE_DIR = Path(r"E:\Resume\resume-processor\搬家")
LOGS_DIR = BASE_DIR / "logs"

def setup_logging():
    """设置日志"""
    log_file = LOGS_DIR / f"direct_attachment_test_{time.strftime('%Y%m%d_%H%M%S')}.log"

    class Logger:
        def __init__(self, log_file):
            self.log_file = log_file

        def log(self, message):
            timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
            log_message = f"[{timestamp}] {message}"
            print(log_message)
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_message + '\\n')

    return Logger(log_file)

def get_tenant_access_token():
    """获取tenant_access_token"""
    url = f"{BASE_URL}/auth/v3/tenant_access_token/internal"
    headers = {"Content-Type": "application/json; charset=utf-8"}
    data = {
        "app_id": APP_ID,
        "app_secret": APP_SECRET
    }

    response = requests.post(url, headers=headers, json=data)
    result = response.json()

    if result.get("code") == 0:
        return result.get("tenant_access_token")
    else:
        raise Exception(f"获取token失败: {result}")

def get_sheet_all_values(token, spreadsheet_token, sheet_id):
    """获取工作表的所有值"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values/{sheet_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    return response.json()

def create_bitable_record_test(token, app_token, table_id, fields, logger):
    """创建单条测试记录"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    data = {
        "fields": fields
    }

    logger.log(f"  请求数据: {json.dumps(data, ensure_ascii=False)}")

    response = requests.post(url, headers=headers, json=data)
    result = response.json()

    logger.log(f"  响应状态: {response.status_code}")
    logger.log(f"  响应内容: {json.dumps(result, ensure_ascii=False, indent=2)}")

    if result.get("code") == 0:
        return True, result.get("data", {}).get("record")
    else:
        return False, result.get('msg')

def main():
    # 配置信息
    source_spreadsheet_token = "ZvYissq5khBkkStwMzrcBrj3nde"
    source_sheet_id = "ppyDFs"
    target_app_token = "UxY8byQnGaufHusM87pcgmZ2nmb"
    target_table_id = "tbl1peqv1uGZyayI"

    # 设置日志
    logger = setup_logging()

    logger.log("=" * 70)
    logger.log(" " * 15 + "测试直接使用原始file_token")
    logger.log("=" * 70)

    # 1. 获取访问令牌
    logger.log("\\n[1] 获取访问令牌...")
    token = get_tenant_access_token()
    logger.log("✓ Token获取成功")

    # 2. 获取源电子表格数据
    logger.log(f"\\n[2] 获取源电子表格第一行数据...")
    values_result = get_sheet_all_values(token, source_spreadsheet_token, source_sheet_id)

    if values_result.get("code") != 0:
        logger.log(f"✗ 获取数据失败: {values_result.get('msg')}")
        return

    data = values_result.get("data", {})
    value_range = data.get("valueRange", {})
    values = value_range.get("values", [])

    if not values or len(values) < 2:
        logger.log("✗ 数据不足")
        return

    header = values[0]
    first_row = values[1]  # 只测试第一行

    logger.log(f"✓ 表头: {header}")

    # 找到列索引
    resume_col_index = -1
    wechat_col_index = -1
    for i, col_name in enumerate(header):
        if '简历' in str(col_name):
            resume_col_index = i
        if '微信号' in str(col_name):
            wechat_col_index = i

    logger.log(f"简历列索引: {resume_col_index}, 微信号列索引: {wechat_col_index}")

    # 3. 提取第一行的附件信息
    logger.log(f"\\n[3] 提取第一行的附件信息...")

    # 提取微信号
    wechat_id = None
    if wechat_col_index >= 0 and len(first_row) > wechat_col_index:
        wechat_value = first_row[wechat_col_index]
        if isinstance(wechat_value, dict):
            wechat_id = str(wechat_value.get('text', ''))
        elif isinstance(wechat_value, list):
            wechat_id = str(wechat_value[0]) if wechat_value else None
        else:
            wechat_id = str(wechat_value) if wechat_value else None

    logger.log(f"  微信号: {wechat_id}")

    # 提取附件
    files = []
    if resume_col_index >= 0 and len(first_row) > resume_col_index:
        cell_value = first_row[resume_col_index]
        logger.log(f"  简历列内容类型: {type(cell_value)}")
        logger.log(f"  简历列内容: {json.dumps(cell_value, ensure_ascii=False)[:500]}")

        if isinstance(cell_value, list):
            for item in cell_value:
                if isinstance(item, dict) and item.get('type') == 'attachment':
                    file_token = item.get("fileToken")
                    file_name = item.get("text", "")
                    if file_token:
                        files.append({
                            "file_token": file_token,
                            "name": file_name
                        })

    logger.log(f"✓ 找到 {len(files)} 个附件")
    for f in files:
        logger.log(f"    - {f['name']}: {f['file_token']}")

    if len(files) == 0:
        logger.log("! 没有找到附件，退出")
        return

    # 4. 测试不同的附件格式
    logger.log(f"\\n[4] 测试不同的附件格式...")

    test_cases = [
        {
            "name": "测试1: 使用标准格式（file_token + name）",
            "fields": {
                "微信号": f"{wechat_id}_test1",
                "如微信号内容为图片，放在这里": files
            }
        },
        {
            "name": "测试2: 只使用file_token",
            "fields": {
                "微信号": f"{wechat_id}_test2",
                "如微信号内容为图片，放在这里": [{"file_token": f["file_token"]} for f in files]
            }
        },
        {
            "name": "测试3: 使用完整的attachment对象",
            "fields": {
                "微信号": f"{wechat_id}_test3",
                "如微信号内容为图片，放在这里": [
                    {
                        "file_token": f["file_token"],
                        "name": f["name"],
                        "type": "file"
                    } for f in files
                ]
            }
        },
        {
            "name": "测试4: 使用type=attachment",
            "fields": {
                "微信号": f"{wechat_id}_test4",
                "如微信号内容为图片，放在这里": [
                    {
                        "file_token": f["file_token"],
                        "name": f["name"],
                        "type": "attachment"
                    } for f in files
                ]
            }
        }
    ]

    for i, test_case in enumerate(test_cases, 1):
        logger.log(f"\\n{test_case['name']}:")
        success, result = create_bitable_record_test(
            token,
            target_app_token,
            target_table_id,
            test_case['fields'],
            logger
        )

        if success:
            logger.log(f"  ✓ 成功！记录ID: {result.get('record_id')}")
        else:
            logger.log(f"  ✗ 失败: {result}")

        time.sleep(1)

    logger.log(f"\\n" + "=" * 70)
    logger.log("测试完成！请检查目标多维表格，看哪些测试记录创建成功并能正常查看附件")
    logger.log(f"=" * 70)

if __name__ == "__main__":
    main()
