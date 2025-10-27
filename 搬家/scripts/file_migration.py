"""
完整的文件附件迁移工具
从源电子表格下载简历文件，上传到飞书云盘，然后更新多维表格
"""
import os
import sys
import requests
import json
import time
import mimetypes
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
DOWNLOADS_DIR = BASE_DIR / "downloads"
LOGS_DIR = BASE_DIR / "logs"

def setup_logging():
    """设置日志"""
    log_file = LOGS_DIR / f"file_migration_{time.strftime('%Y%m%d_%H%M%S')}.log"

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

def download_feishu_file(token, file_token, local_path, logger):
    """下载飞书文件到本地"""
    try:
        # 获取文件下载链接
        url = f"{BASE_URL}/drive/v1/files/{file_token}/download"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8"
        }

        response = requests.get(url, headers=headers)
        if response.status_code != 200:
            logger.log(f"✗ 获取下载链接失败: {file_token}, 状态码: {response.status_code}")
            return False

        # 下载文件内容
        file_content = response.content

        # 保存到本地
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        with open(local_path, 'wb') as f:
            f.write(file_content)

        logger.log(f"✓ 下载成功: {file_token} -> {local_path}")
        return True

    except Exception as e:
        logger.log(f"✗ 下载失败: {file_token}, 错误: {str(e)}")
        return False

def upload_file_to_feishu(token, file_path, logger):
    """上传文件到飞书云盘获取新的file_token"""
    try:
        # 第一步：上传文件
        url = f"{BASE_URL}/drive/v1/files/upload_all"
        headers = {
            "Authorization": f"Bearer {token}"
        }

        file_name = os.path.basename(file_path)

        # 确定文件类型
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = 'application/octet-stream'

        with open(file_path, 'rb') as f:
            files = {
                'file': (file_name, f, mime_type)
            }
            data = {
                'file_name': file_name,
                'parent_type': 'explorer',
                'parent_node': 'root'
            }

            response = requests.post(url, headers=headers, files=files, data=data)

        if response.status_code != 200:
            logger.log(f"✗ 上传失败: {file_path}, 状态码: {response.status_code}")
            logger.log(f"响应内容: {response.text}")
            return None

        result = response.json()
        if result.get("code") == 0:
            file_token = result.get("data", {}).get("file_token")
            logger.log(f"✓ 上传成功: {file_path} -> {file_token}")
            return file_token
        else:
            logger.log(f"✗ 上传失败: {file_path}, 错误: {result.get('msg')}")
            return None

    except Exception as e:
        logger.log(f"✗ 上传异常: {file_path}, 错误: {str(e)}")
        return None

def get_bitable_records(token, app_token, table_id, page_size=500, page_token=None):
    """获取多维表格的记录"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "page_size": page_size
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
        logger.log(f"✓ 更新记录成功: {record_id}")
        return True
    else:
        logger.log(f"✗ 更新记录失败: {record_id}, 错误: {result.get('msg')}")
        return False

def main():
    # 配置信息
    source_spreadsheet_token = "ZvYissq5khBkkStwMzrcBrj3nde"
    source_sheet_id = "ppyDFs"
    target_app_token = "UxY8byQnGaufHusM87pcgmZ2nmb"
    target_table_id = "tbl1peqv1uGZyayI"

    # 设置日志
    logger = setup_logging()

    logger.log("=" * 70)
    logger.log(" " * 15 + "开始文件附件迁移")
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

    # 找到简历列索引
    resume_col_index = -1
    wechat_col_index = -1
    for i, col_name in enumerate(header):
        if '简历' in str(col_name):
            resume_col_index = i
        if '微信号' in str(col_name):
            wechat_col_index = i

    logger.log(f"简历列索引: {resume_col_index}")
    logger.log(f"微信号列索引: {wechat_col_index}")

    if resume_col_index == -1:
        logger.log("✗ 未找到简历列")
        return

    # 3. 提取所有附件信息
    logger.log(f"\n[3] 提取附件信息...")
    file_info_list = []

    for row_idx, row in enumerate(data_rows):
        if len(row) > resume_col_index:
            cell_value = row[resume_col_index]
            wechat_id = row[wechat_col_index] if wechat_col_index >= 0 and len(row) > wechat_col_index else f"row_{row_idx}"

            if isinstance(cell_value, list):
                for item in cell_value:
                    if isinstance(item, dict) and item.get('type') == 'attachment':
                        file_token = item.get("fileToken")
                        file_name = item.get("text", f"file_{row_idx}")

                        if file_token:
                            file_info_list.append({
                                "row_index": row_idx,
                                "wechat_id": wechat_id,
                                "file_token": file_token,
                                "file_name": file_name,
                                "local_path": DOWNLOADS_DIR / f"{row_idx}_{file_name}"
                            })

    logger.log(f"✓ 找到 {len(file_info_list)} 个附件")

    # 4. 下载所有附件
    logger.log(f"\n[4] 下载附件到本地...")
    download_success_count = 0

    for i, file_info in enumerate(file_info_list):
        logger.log(f"下载 {i+1}/{len(file_info_list)}: {file_info['file_name']}")

        success = download_feishu_file(
            token,
            file_info['file_token'],
            file_info['local_path'],
            logger
        )

        if success:
            download_success_count += 1
            file_info['downloaded'] = True
        else:
            file_info['downloaded'] = False

        # 添加延迟避免限流
        time.sleep(0.2)

    logger.log(f"✓ 下载完成: {download_success_count}/{len(file_info_list)}")

    # 5. 上传文件到飞书云盘
    logger.log(f"\n[5] 上传文件到飞书云盘...")
    upload_success_count = 0

    for i, file_info in enumerate(file_info_list):
        if not file_info.get('downloaded'):
            continue

        logger.log(f"上传 {i+1}/{len(file_info_list)}: {file_info['file_name']}")

        new_file_token = upload_file_to_feishu(
            token,
            file_info['local_path'],
            logger
        )

        if new_file_token:
            file_info['new_file_token'] = new_file_token
            upload_success_count += 1
        else:
            file_info['new_file_token'] = None

        # 添加延迟避免限流
        time.sleep(0.5)

    logger.log(f"✓ 上传完成: {upload_success_count}/{len(file_info_list)}")

    # 6. 获取目标表格现有记录
    logger.log(f"\n[6] 获取目标表格记录...")

    # 获取所有记录
    all_records = []
    page_token = None

    while True:
        result = get_bitable_records(token, target_app_token, target_table_id, page_token=page_token)

        if result.get("code") != 0:
            logger.log(f"✗ 获取记录失败: {result.get('msg')}")
            break

        data = result.get("data", {})
        records = data.get("items", [])
        all_records.extend(records)

        has_more = data.get("has_more", False)
        page_token = data.get("page_token")

        if not has_more:
            break

    logger.log(f"✓ 获取到 {len(all_records)} 条记录")

    # 7. 根据微信号匹配记录并更新附件
    logger.log(f"\n[7] 更新记录附件...")

    # 创建微信号到记录的映射
    wechat_to_record = {}
    for record in all_records:
        fields = record.get("fields", {})
        wechat_id = fields.get("微信号")
        if wechat_id:
            wechat_to_record[wechat_id] = record

    update_success_count = 0

    # 按微信号分组文件
    wechat_files = {}
    for file_info in file_info_list:
        if file_info.get('new_file_token'):
            wechat_id = file_info['wechat_id']
            if wechat_id not in wechat_files:
                wechat_files[wechat_id] = []
            wechat_files[wechat_id].append({
                "file_token": file_info['new_file_token'],
                "name": file_info['file_name']
            })

    # 更新记录
    for wechat_id, files in wechat_files.items():
        if wechat_id in wechat_to_record:
            record = wechat_to_record[wechat_id]
            record_id = record.get("record_id")

            # 将文件添加到"如微信号内容为图片，放在这里"字段
            update_fields = {
                "如微信号内容为图片，放在这里": files
            }

            success = update_bitable_record(
                token,
                target_app_token,
                target_table_id,
                record_id,
                update_fields,
                logger
            )

            if success:
                update_success_count += 1

            time.sleep(0.3)

    logger.log(f"✓ 更新完成: {update_success_count}/{len(wechat_files)}")

    # 8. 生成迁移报告
    logger.log(f"\n" + "=" * 70)
    logger.log(f" " * 20 + "迁移完成总结")
    logger.log(f"=" * 70)

    logger.log(f"\n【文件统计】")
    logger.log(f"  发现附件: {len(file_info_list)}")
    logger.log(f"  下载成功: {download_success_count}")
    logger.log(f"  上传成功: {upload_success_count}")
    logger.log(f"  记录更新: {update_success_count}")

    logger.log(f"\n【成功率】")
    logger.log(f"  下载成功率: {download_success_count/len(file_info_list)*100:.1f}%")
    logger.log(f"  上传成功率: {upload_success_count/len(file_info_list)*100:.1f}%")

    # 保存详细报告
    report = {
        "migration_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "statistics": {
            "total_files": len(file_info_list),
            "download_success": download_success_count,
            "upload_success": upload_success_count,
            "record_updates": update_success_count
        },
        "file_details": [
            {
                "row_index": f["row_index"],
                "wechat_id": f["wechat_id"],
                "file_name": f["file_name"],
                "original_token": f["file_token"],
                "new_token": f.get("new_file_token"),
                "downloaded": f.get("downloaded", False)
            }
            for f in file_info_list
        ]
    }

    report_path = BASE_DIR / f"file_migration_report_{time.strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    logger.log(f"\n✓ 详细报告已保存: {report_path}")
    logger.log(f"=" * 70)

if __name__ == "__main__":
    main()