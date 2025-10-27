"""
附件迁移方案 v2
使用正确的飞书API和权限来下载和上传附件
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

# 确保目录存在
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

def setup_logging():
    """设置日志"""
    log_file = LOGS_DIR / f"file_migration_v2_{time.strftime('%Y%m%d_%H%M%S')}.log"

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

def download_file_with_meta(token, file_token, local_path, logger):
    """
    尝试多种方法下载文件
    1. 使用 drive/v1/medias/{file_token}/download
    2. 使用 drive/v1/files/{file_token}/download
    3. 使用 sheets API 导出
    """

    # 方法1: 使用 drive/v1/medias API (推荐用于附件)
    try:
        logger.log(f"  尝试方法1: drive/v1/medias API")
        url = f"{BASE_URL}/drive/v1/medias/{file_token}/download"
        headers = {
            "Authorization": f"Bearer {token}"
        }

        response = requests.get(url, headers=headers)
        logger.log(f"  响应状态码: {response.status_code}")

        if response.status_code == 200:
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            with open(local_path, 'wb') as f:
                f.write(response.content)
            logger.log(f"  ✓ 下载成功: {file_token} -> {local_path}")
            return True, "方法1成功"
        else:
            logger.log(f"  方法1失败: {response.status_code} - {response.text[:200]}")
    except Exception as e:
        logger.log(f"  方法1异常: {str(e)}")

    # 方法2: 使用 drive/v1/files API
    try:
        logger.log(f"  尝试方法2: drive/v1/files API")
        url = f"{BASE_URL}/drive/v1/files/{file_token}/download"
        headers = {
            "Authorization": f"Bearer {token}"
        }

        response = requests.get(url, headers=headers)
        logger.log(f"  响应状态码: {response.status_code}")

        if response.status_code == 200:
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            with open(local_path, 'wb') as f:
                f.write(response.content)
            logger.log(f"  ✓ 下载成功: {file_token} -> {local_path}")
            return True, "方法2成功"
        else:
            logger.log(f"  方法2失败: {response.status_code} - {response.text[:200]}")
    except Exception as e:
        logger.log(f"  方法2异常: {str(e)}")

    # 方法3: 获取下载URL
    try:
        logger.log(f"  尝试方法3: 获取临时下载URL")
        url = f"{BASE_URL}/drive/v1/medias/{file_token}/download_url"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8"
        }

        response = requests.get(url, headers=headers)
        logger.log(f"  响应状态码: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                download_url = result.get("data", {}).get("tmp_download_url")
                if download_url:
                    # 使用临时URL下载
                    download_response = requests.get(download_url)
                    if download_response.status_code == 200:
                        os.makedirs(os.path.dirname(local_path), exist_ok=True)
                        with open(local_path, 'wb') as f:
                            f.write(download_response.content)
                        logger.log(f"  ✓ 下载成功: {file_token} -> {local_path}")
                        return True, "方法3成功"
        logger.log(f"  方法3失败: {response.text[:200]}")
    except Exception as e:
        logger.log(f"  方法3异常: {str(e)}")

    return False, "所有方法均失败"

def upload_file_to_bitable(token, file_path, app_token, logger=None):
    """
    上传文件到飞书多维表格，获取可用的file_token
    关键：使用 parent_type='bitable_image' 和 parent_node=app_token
    """
    file_name = os.path.basename(file_path)
    mime_type, _ = mimetypes.guess_type(file_path)
    if not mime_type:
        mime_type = 'application/octet-stream'

    # 使用正确的参数上传到多维表格
    try:
        if logger:
            logger.log(f"  使用 bitable_image 格式上传...")
        url = f"{BASE_URL}/drive/v1/medias/upload_all"
        headers = {
            "Authorization": f"Bearer {token}"
        }

        with open(file_path, 'rb') as f:
            files = {
                'file': (file_name, f, mime_type)
            }
            data = {
                'file_name': file_name,
                'parent_type': 'bitable_image',
                'parent_node': app_token  # 关键：使用多维表格的app_token
            }

            response = requests.post(url, headers=headers, files=files, data=data)

        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                file_token = result.get("data", {}).get("file_token")
                if logger:
                    logger.log(f"  ✓ 上传成功: {file_token}")
                return file_token
            else:
                if logger:
                    logger.log(f"  上传失败: {result.get('msg')}")
        else:
            if logger:
                logger.log(f"  上传失败: {response.status_code} - {response.text[:200]}")

    except Exception as e:
        if logger:
            logger.log(f"  上传异常: {str(e)}")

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
    logger.log(" " * 15 + "附件迁移方案 v2")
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

    if resume_col_index == -1:
        logger.log("✗ 未找到简历列")
        return

    # 3. 提取附件信息（限制只处理前5个用于测试）
    logger.log(f"\n[3] 提取附件信息（测试模式：仅处理前5条）...")
    file_info_list = []

    for row_idx, row in enumerate(data_rows[:5]):  # 只处理前5行
        if len(row) > resume_col_index:
            cell_value = row[resume_col_index]

            # 提取微信号
            wechat_id = None
            if wechat_col_index >= 0 and len(row) > wechat_col_index:
                wechat_value = row[wechat_col_index]
                if isinstance(wechat_value, dict):
                    wechat_id = str(wechat_value.get('text', ''))
                elif isinstance(wechat_value, list):
                    wechat_id = str(wechat_value[0]) if wechat_value else None
                else:
                    wechat_id = str(wechat_value) if wechat_value else None

            if not wechat_id:
                wechat_id = f"row_{row_idx}"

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

    if len(file_info_list) == 0:
        logger.log("! 没有找到附件，退出")
        return

    # 4. 尝试下载附件
    logger.log(f"\n[4] 尝试下载附件...")
    download_success_count = 0

    for i, file_info in enumerate(file_info_list):
        logger.log(f"\n下载 {i+1}/{len(file_info_list)}: {file_info['file_name']}")
        logger.log(f"  file_token: {file_info['file_token']}")

        success, msg = download_file_with_meta(
            token,
            file_info['file_token'],
            file_info['local_path'],
            logger
        )

        file_info['downloaded'] = success
        file_info['download_msg'] = msg

        if success:
            download_success_count += 1

        time.sleep(0.5)

    logger.log(f"\n✓ 下载完成: {download_success_count}/{len(file_info_list)}")

    # 5. 上传成功下载的文件
    if download_success_count > 0:
        logger.log(f"\n[5] 上传文件到飞书...")
        upload_success_count = 0

        for i, file_info in enumerate(file_info_list):
            if not file_info.get('downloaded'):
                continue

            logger.log(f"\n上传 {i+1}/{len(file_info_list)}: {file_info['file_name']}")

            new_file_token = upload_file_to_bitable(
                token,
                file_info['local_path'],
                target_app_token,
                logger=logger
            )

            if new_file_token:
                file_info['new_file_token'] = new_file_token
                upload_success_count += 1
            else:
                file_info['new_file_token'] = None

            time.sleep(0.5)

        logger.log(f"\n✓ 上传完成: {upload_success_count}/{download_success_count}")

    # 6. 生成测试报告
    logger.log(f"\n" + "=" * 70)
    logger.log(f" " * 20 + "测试结果")
    logger.log(f"=" * 70)

    logger.log(f"\n【统计】")
    logger.log(f"  发现附件: {len(file_info_list)}")
    logger.log(f"  下载成功: {download_success_count}")
    if download_success_count > 0:
        logger.log(f"  上传成功: {upload_success_count}")

    logger.log(f"\n【详细结果】")
    for file_info in file_info_list:
        logger.log(f"  {file_info['file_name']}:")
        logger.log(f"    原始token: {file_info['file_token']}")
        logger.log(f"    下载: {'✓' if file_info.get('downloaded') else '✗'} ({file_info.get('download_msg', '')})")
        if file_info.get('new_file_token'):
            logger.log(f"    新token: {file_info['new_file_token']}")

    # 保存报告
    report = {
        "test_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "statistics": {
            "total_files": len(file_info_list),
            "download_success": download_success_count,
            "upload_success": upload_success_count if download_success_count > 0 else 0
        },
        "file_details": [{
            "row_index": f["row_index"],
            "wechat_id": f["wechat_id"],
            "file_token": f["file_token"],
            "file_name": f["file_name"],
            "local_path": str(f["local_path"]),
            "downloaded": f.get("downloaded", False),
            "download_msg": f.get("download_msg", ""),
            "new_file_token": f.get("new_file_token")
        } for f in file_info_list]
    }

    report_path = BASE_DIR / f"file_migration_v2_test_{time.strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    logger.log(f"\n✓ 测试报告已保存: {report_path}")
    logger.log(f"=" * 70)

if __name__ == "__main__":
    main()
