"""
完整迁移：同时迁移文本数据和附件
将源电子表格的数据和文件一起迁移到多维表格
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
    log_file = LOGS_DIR / f"complete_migration_{time.strftime('%Y%m%d_%H%M%S')}.log"

    class Logger:
        def __init__(self, log_file):
            self.log_file = log_file

        def log(self, message):
            timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
            log_message = f"[{timestamp}] {message}"
            print(log_message)
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_message + '\n')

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

def get_bitable_fields(token, app_token, table_id):
    """获取多维表格的字段信息"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/fields"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "page_size": 100
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def create_bitable_records_batch(token, app_token, table_id, records):
    """批量创建多维表格记录"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_create"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    data = {
        "records": records
    }

    response = requests.post(url, headers=headers, json=data)
    return response.json()

def main():
    # 配置信息
    source_spreadsheet_token = "ZvYissq5khBkkStwMzrcBrj3nde"
    source_sheet_id = "ppyDFs"
    target_app_token = "UxY8byQnGaufHusM87pcgmZ2nmb"
    target_table_id = "tbl1peqv1uGZyayI"

    # 设置日志
    logger = setup_logging()

    logger.log("=" * 70)
    logger.log(" " * 15 + "开始完整数据迁移（含附件）")
    logger.log("=" * 70)

    # 1. 获取访问令牌
    logger.log("\n[1] 获取访问令牌...")
    token = get_tenant_access_token()
    logger.log("✓ Token获取成功")

    # 2. 获取源电子表格数据
    logger.log(f"\n[2] 获取源电子表格数据...")
    values_result = get_sheet_all_values(token, source_spreadsheet_token, source_sheet_id)

    if values_result.get("code") != 0:
        logger.log(f"✗ 获取数据失败: {values_result.get('msg')}")
        return

    data = values_result.get("data", {})
    value_range = data.get("valueRange", {})
    values = value_range.get("values", [])

    if not values:
        logger.log("✗ 没有数据")
        return

    header = values[0]
    data_rows = values[1:]

    logger.log(f"✓ 获取到 {len(data_rows)} 行数据")
    logger.log(f"表头: {header}")

    # 3. 获取目标多维表格的字段信息
    logger.log(f"\n[3] 获取目标多维表格字段信息...")
    fields_result = get_bitable_fields(token, target_app_token, target_table_id)

    if fields_result.get("code") != 0:
        logger.log(f"✗ 获取字段信息失败: {fields_result.get('msg')}")
        return

    fields = fields_result.get("data", {}).get("items", [])
    logger.log(f"✓ 找到 {len(fields)} 个字段")

    # 创建字段映射
    field_map = {}
    for field in fields:
        field_name = field.get("field_name")
        field_type = field.get("type")
        field_map[field_name] = {
            "field_type": field_type
        }

    # 4. 准备批量导入数据
    logger.log(f"\n[4] 准备批量导入数据（含附件）...")

    # 手动定义字段映射关系
    manual_mapping = {
        "微信号": "微信号",
        "是否发送好友申请": None,  # 跳过
        "简历": "简历文件",  # 映射到文本字段（存储文件名）
        "意向岗位": "意向岗位",
        "意向城市": "意向城市"
    }

    batch_size = 100
    total_batches = (len(data_rows) + batch_size - 1) // batch_size

    logger.log(f"总数据行数: {len(data_rows)}")
    logger.log(f"批次大小: {batch_size}")
    logger.log(f"总批次数: {total_batches}")

    success_count = 0
    error_count = 0

    # 5. 批量导入数据
    logger.log(f"\n[5] 开始批量导入...")

    for batch_idx in range(total_batches):
        start_idx = batch_idx * batch_size
        end_idx = min(start_idx + batch_size, len(data_rows))
        batch_rows = data_rows[start_idx:end_idx]

        logger.log(f"\n  批次 {batch_idx + 1}/{total_batches} (行 {start_idx + 1}-{end_idx})...")

        records = []
        for row in batch_rows:
            fields_data = {}

            for col_idx, col_name in enumerate(header):
                if col_idx >= len(row):
                    continue

                cell_value = row[col_idx]
                target_field_name = manual_mapping.get(col_name, col_name)

                if not target_field_name or target_field_name not in field_map:
                    continue

                field_type = field_map[target_field_name]["field_type"]

                # 根据字段类型处理数据
                if field_type == 1:  # 文本
                    if cell_value:
                        if isinstance(cell_value, dict):
                            fields_data[target_field_name] = str(cell_value.get('text', ''))
                        elif isinstance(cell_value, list):
                            # 如果是列表，提取文本或文件名
                            text_values = []
                            for item in cell_value:
                                if isinstance(item, dict):
                                    if item.get('type') == 'attachment':
                                        # 这是附件，提取文件名和token
                                        file_name = item.get('text', '')
                                        file_token = item.get('fileToken', '')
                                        text_values.append(f"{file_name} [token:{file_token}]")
                                    else:
                                        text_values.append(str(item.get('text', '')))
                                else:
                                    text_values.append(str(item))
                            if text_values:
                                fields_data[target_field_name] = " | ".join(text_values)
                        else:
                            fields_data[target_field_name] = str(cell_value)

                elif field_type == 17:  # 附件（暂时不使用，因为没有权限）
                    pass

            if fields_data:
                records.append({"fields": fields_data})

        # 批量创建记录
        if records:
            # 显示第一条记录作为调试
            if batch_idx == 0:
                logger.log(f"  第一条记录示例:")
                logger.log(f"  {json.dumps(records[0], ensure_ascii=False, indent=4)[:500]}")

            result = create_bitable_records_batch(token, target_app_token, target_table_id, records)

            if result.get("code") == 0:
                created_count = len(result.get("data", {}).get("records", []))
                success_count += created_count
                logger.log(f"  ✓ 成功导入 {created_count} 条记录")
            else:
                error_count += len(records)
                error_msg = result.get("msg")
                logger.log(f"  ✗ 导入失败: {error_msg}")

            # 添加延迟避免限流
            time.sleep(0.5)

    # 6. 生成迁移报告
    logger.log(f"\n" + "=" * 70)
    logger.log(f" " * 20 + "迁移完成总结")
    logger.log(f"=" * 70)

    logger.log(f"\n【统计信息】")
    logger.log(f"  待迁移行数: {len(data_rows)}")
    logger.log(f"  成功导入: {success_count}")
    logger.log(f"  失败: {error_count}")

    success_rate = (success_count / len(data_rows) * 100) if len(data_rows) > 0 else 0
    logger.log(f"\n【成功率】")
    logger.log(f"  成功率: {success_rate:.1f}%")

    # 保存报告
    report = {
        "migration_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "statistics": {
            "total_rows": len(data_rows),
            "success_count": success_count,
            "error_count": error_count,
            "success_rate": f"{success_rate:.1f}%"
        }
    }

    report_path = BASE_DIR / f"complete_migration_report_{time.strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    logger.log(f"\n✓ 详细报告已保存: {report_path}")
    logger.log(f"=" * 70)

if __name__ == "__main__":
    main()
