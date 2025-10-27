"""
直接迁移文件token（不下载）
将源电子表格中的文件token直接复制到目标多维表格的附件字段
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
    log_file = LOGS_DIR / f"direct_migration_{time.strftime('%Y%m%d_%H%M%S')}.log"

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

def get_bitable_records(token, app_token, table_id, page_size=500, page_token=None):
    """获取多维表格的记录"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "page_size": page_size,
        "field_names": '["微信号"]'  # 指定要获取的字段
    }
    if page_token:
        params["page_token"] = page_token

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def update_bitable_record(token, app_token, table_id, record_id, fields, logger):
    """更新多维表格记录"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/{record_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    data = {
        "fields": fields
    }

    response = requests.put(url, headers=headers, json=data)
    result = response.json()

    if result.get("code") == 0:
        return True, "成功"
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
    logger.log(" " * 15 + "开始直接迁移文件token")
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

    # 找到列索引
    resume_col_index = -1
    wechat_col_index = -1
    for i, col_name in enumerate(header):
        if '简历' in str(col_name):
            resume_col_index = i
        if '微信号' in str(col_name):
            wechat_col_index = i

    logger.log(f"简历列索引: {resume_col_index}")
    logger.log(f"微信号列索引: {wechat_col_index}")

    # 3. 提取所有附件信息，按微信号分组
    logger.log(f"\n[3] 提取并整理附件信息...")
    wechat_files = {}

    for row_idx, row in enumerate(data_rows):
        wechat_id = None
        if wechat_col_index >= 0 and len(row) > wechat_col_index:
            wechat_value = row[wechat_col_index]
            # 处理可能的字典或列表类型
            if isinstance(wechat_value, dict):
                wechat_id = str(wechat_value.get('text', ''))
            elif isinstance(wechat_value, list):
                wechat_id = str(wechat_value[0]) if wechat_value else None
            else:
                wechat_id = str(wechat_value) if wechat_value else None

        if not wechat_id or wechat_id == '' or wechat_id == 'None':
            continue

        if len(row) > resume_col_index:
            cell_value = row[resume_col_index]

            if isinstance(cell_value, list):
                files = []
                for item in cell_value:
                    if isinstance(item, dict) and item.get('type') == 'attachment':
                        file_token = item.get("fileToken")
                        file_name = item.get("text", "")

                        if file_token:
                            files.append({
                                "file_token": file_token,
                                "name": file_name
                            })

                if files:
                    wechat_files[wechat_id] = files

    total_wechat = len(wechat_files)
    total_files = sum(len(files) for files in wechat_files.values())

    logger.log(f"✓ 找到 {total_wechat} 个微信号，共 {total_files} 个附件")

    # 4. 获取目标表格现有记录
    logger.log(f"\n[4] 获取目标表格记录...")

    all_records = []
    page_token = None

    while True:
        result = get_bitable_records(token, target_app_token, target_table_id, page_token=page_token)

        # 调试输出
        logger.log(f"API响应: code={result.get('code')}, msg={result.get('msg')}")
        if result.get("code") == 0:
            data = result.get("data", {})
            logger.log(f"data内容: {json.dumps(data, ensure_ascii=False)[:500]}")

        if result.get("code") != 0:
            logger.log(f"✗ 获取记录失败: {result.get('msg')}")
            logger.log(f"完整响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
            break

        data = result.get("data", {})
        records = data.get("items", [])
        if records:
            all_records.extend(records)
            logger.log(f"本批次获取到 {len(records)} 条记录")

        has_more = data.get("has_more", False)
        page_token = data.get("page_token")

        if not has_more:
            break

    logger.log(f"✓ 获取到 {len(all_records)} 条记录")

    # 5. 创建微信号到记录的映射
    logger.log(f"\n[5] 创建微信号映射...")
    wechat_to_record = {}

    for record in all_records:
        fields = record.get("fields", {})
        wechat_id = fields.get("微信号")
        if wechat_id:
            if wechat_id not in wechat_to_record:
                wechat_to_record[wechat_id] = []
            wechat_to_record[wechat_id].append(record)

    logger.log(f"✓ 映射完成，找到 {len(wechat_to_record)} 个唯一微信号")

    # 6. 更新记录
    logger.log(f"\n[6] 更新记录附件...")

    update_success_count = 0
    update_fail_count = 0
    error_details = []

    for wechat_id, files in wechat_files.items():
        if wechat_id in wechat_to_record:
            # 如果有多条记录，只更新第一条
            record = wechat_to_record[wechat_id][0]
            record_id = record.get("record_id")

            # 更新附件字段
            update_fields = {
                "如微信号内容为图片，放在这里": files
            }

            success, msg = update_bitable_record(
                token,
                target_app_token,
                target_table_id,
                record_id,
                update_fields,
                logger
            )

            if success:
                update_success_count += 1
                logger.log(f"✓ 更新成功: {wechat_id} ({len(files)} 个文件)")
            else:
                update_fail_count += 1
                error_msg = f"更新失败: {wechat_id}, 错误: {msg}"
                logger.log(f"✗ {error_msg}")
                error_details.append({
                    "wechat_id": wechat_id,
                    "error": msg,
                    "file_count": len(files)
                })

            # 添加延迟避免限流
            time.sleep(0.3)
        else:
            logger.log(f"! 未找到记录: {wechat_id}")
            error_details.append({
                "wechat_id": wechat_id,
                "error": "未找到对应记录",
                "file_count": len(files)
            })

    # 7. 生成迁移报告
    logger.log(f"\n" + "=" * 70)
    logger.log(f" " * 20 + "迁移完成总结")
    logger.log(f"=" * 70)

    logger.log(f"\n【统计信息】")
    logger.log(f"  待迁移微信号: {total_wechat}")
    logger.log(f"  待迁移文件: {total_files}")
    logger.log(f"  更新成功: {update_success_count}")
    logger.log(f"  更新失败: {update_fail_count}")

    logger.log(f"\n【成功率】")
    success_rate = (update_success_count / total_wechat * 100) if total_wechat > 0 else 0
    logger.log(f"  成功率: {success_rate:.1f}%")

    if error_details:
        logger.log(f"\n【错误详情】(前10条)")
        for i, error in enumerate(error_details[:10]):
            logger.log(f"  {i+1}. {error['wechat_id']}: {error['error']} ({error['file_count']} 个文件)")

    # 保存详细报告
    report = {
        "migration_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "statistics": {
            "total_wechat": total_wechat,
            "total_files": total_files,
            "update_success": update_success_count,
            "update_fail": update_fail_count,
            "success_rate": f"{success_rate:.1f}%"
        },
        "errors": error_details
    }

    report_path = BASE_DIR / f"direct_migration_report_{time.strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    logger.log(f"\n✓ 详细报告已保存: {report_path}")
    logger.log(f"=" * 70)

if __name__ == "__main__":
    main()
