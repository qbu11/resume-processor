"""
将电子表格数据迁移到多维表格
"""
import os
import sys
import requests
import json
import time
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

def get_file_token_info(token, file_token):
    """获取文件token信息"""
    url = f"{BASE_URL}/drive/v1/files/{file_token}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    return response.json()

def main():
    # 源电子表格信息
    source_spreadsheet_token = "ZvYissq5khBkkStwMzrcBrj3nde"
    source_sheet_id = "ppyDFs"

    # 目标多维表格信息
    # URL: https://u6lb91ymjl.feishu.cn/base/UxY8byQnGaufHusM87pcgmZ2nmb?table=tbl1peqv1uGZyayI&view=vewK36RUT2
    target_app_token = "UxY8byQnGaufHusM87pcgmZ2nmb"
    target_table_id = "tbl1peqv1uGZyayI"

    print("=" * 70)
    print(" " * 20 + "数据迁移工具")
    print("=" * 70)

    # 1. 获取访问令牌
    print("\n[1] 获取访问令牌...")
    token = get_tenant_access_token()
    print("✓ Token获取成功")

    # 2. 获取源电子表格数据
    print(f"\n[2] 获取源电子表格数据...")
    print(f"  电子表格Token: {source_spreadsheet_token}")
    print(f"  工作表ID: {source_sheet_id}")

    values_result = get_sheet_all_values(token, source_spreadsheet_token, source_sheet_id)

    if values_result.get("code") != 0:
        print(f"✗ 获取数据失败: {values_result.get('msg')}")
        return

    data = values_result.get("data", {})
    value_range = data.get("valueRange", {})
    values = value_range.get("values", [])

    print(f"✓ 获取到 {len(values)} 行数据")

    if not values:
        print("✗ 没有数据可迁移")
        return

    # 解析表头和数据
    header = values[0]
    data_rows = values[1:]

    print(f"  表头: {header}")
    print(f"  数据行数: {len(data_rows)}")

    # 3. 获取目标多维表格的字段信息
    print(f"\n[3] 获取目标多维表格字段信息...")
    print(f"  多维表格Token: {target_app_token}")
    print(f"  数据表ID: {target_table_id}")

    fields_result = get_bitable_fields(token, target_app_token, target_table_id)

    if fields_result.get("code") != 0:
        print(f"✗ 获取字段信息失败: {fields_result.get('msg')}")
        return

    fields = fields_result.get("data", {}).get("items", [])
    print(f"✓ 找到 {len(fields)} 个字段")

    # 打印字段信息
    field_map = {}
    for field in fields:
        field_id = field.get("field_id")
        field_name = field.get("field_name")
        field_type = field.get("type")
        field_map[field_name] = {
            "field_id": field_id,
            "field_type": field_type
        }
        print(f"  - {field_name} ({field_type}): {field_id}")

    # 4. 映射字段
    print(f"\n[4] 映射源表和目标表字段...")

    # 手动定义字段映射关系（源表列名 -> 目标表字段名）
    manual_mapping = {
        "微信号": "微信号",
        "是否发送好友申请": None,  # 目标表中没有此字段
        "简历": "简历文件",  # 映射到"简历文件"字段
        "意向岗位": "意向岗位",
        "意向城市": "意向城市"
    }

    # 建立映射关系
    field_mapping = {}
    for i, col_name in enumerate(header):
        target_field_name = manual_mapping.get(col_name, col_name)

        if target_field_name and target_field_name in field_map:
            field_mapping[i] = {
                "source_name": col_name,
                "target_field_id": field_map[target_field_name]["field_id"],
                "target_field_name": target_field_name,
                "field_type": field_map[target_field_name]["field_type"]
            }
            print(f"  ✓ 列 {i}: {col_name} -> {target_field_name} ({field_map[target_field_name]['field_type']})")
        else:
            print(f"  ! 列 {i}: {col_name} 在目标表中未找到映射")

    # 5. 准备批量导入的数据
    print(f"\n[5] 准备批量导入数据...")

    batch_size = 100  # 每次批量导入100条
    total_batches = (len(data_rows) + batch_size - 1) // batch_size

    print(f"  总数据行数: {len(data_rows)}")
    print(f"  批次大小: {batch_size}")
    print(f"  总批次数: {total_batches}")

    success_count = 0
    error_count = 0
    error_details = []

    # 6. 批量导入数据
    print(f"\n[6] 开始批量导入数据...")

    for batch_idx in range(total_batches):
        start_idx = batch_idx * batch_size
        end_idx = min(start_idx + batch_size, len(data_rows))
        batch_rows = data_rows[start_idx:end_idx]

        print(f"\n  批次 {batch_idx + 1}/{total_batches} (行 {start_idx + 1}-{end_idx})...")

        # 准备记录
        records = []
        for row in batch_rows:
            fields_data = {}

            for col_idx, mapping in field_mapping.items():
                if col_idx < len(row):
                    cell_value = row[col_idx]
                    # 使用字段名称而不是字段ID
                    field_name = mapping["target_field_name"]
                    field_type = mapping["field_type"]

                    # 根据字段类型处理数据
                    if field_type == 1:  # 文本
                        if cell_value:
                            # 如果是附件列表，转换为文本
                            if isinstance(cell_value, list):
                                # 提取文件名
                                file_names = []
                                for item in cell_value:
                                    if isinstance(item, dict) and item.get('type') == 'attachment':
                                        file_names.append(item.get("text", ""))
                                if file_names:
                                    fields_data[field_name] = ", ".join(file_names)
                            else:
                                fields_data[field_name] = str(cell_value)

                    elif field_type == 17:  # 附件
                        if isinstance(cell_value, list):
                            # 提取文件token
                            attachments = []
                            for item in cell_value:
                                if isinstance(item, dict) and item.get('type') == 'attachment':
                                    attachments.append({
                                        "file_token": item.get("fileToken")
                                    })
                            if attachments:
                                fields_data[field_name] = attachments

                    else:
                        # 其他类型，尝试直接赋值
                        if cell_value:
                            fields_data[field_name] = cell_value

            if fields_data:
                records.append({"fields": fields_data})

        # 批量创建记录
        if records:
            # 调试：打印第一条记录
            if batch_idx == 0:
                print(f"\n  调试信息 - 第一条记录:")
                print(f"  {json.dumps(records[0], ensure_ascii=False, indent=4)}")

            result = create_bitable_records_batch(token, target_app_token, target_table_id, records)

            if result.get("code") == 0:
                created_count = len(result.get("data", {}).get("records", []))
                success_count += created_count
                print(f"  ✓ 成功导入 {created_count} 条记录")
            else:
                error_count += len(records)
                error_msg = result.get("msg")
                print(f"  ✗ 导入失败: {error_msg}")
                print(f"  完整错误响应: {json.dumps(result, ensure_ascii=False, indent=4)}")
                error_details.append({
                    "batch": batch_idx + 1,
                    "error": error_msg,
                    "records_count": len(records)
                })

            # 添加延迟，避免API限流
            time.sleep(0.5)

    # 7. 生成迁移报告
    print("\n" + "=" * 70)
    print(" " * 25 + "迁移结果")
    print("=" * 70)
    print(f"\n【源表信息】")
    print(f"  电子表格Token: {source_spreadsheet_token}")
    print(f"  工作表ID: {source_sheet_id}")
    print(f"  总数据行数: {len(data_rows)}")

    print(f"\n【目标表信息】")
    print(f"  多维表格Token: {target_app_token}")
    print(f"  数据表ID: {target_table_id}")
    print(f"  URL: https://u6lb91ymjl.feishu.cn/base/{target_app_token}?table={target_table_id}")

    print(f"\n【迁移统计】")
    print(f"  成功导入: {success_count} 条")
    print(f"  失败: {error_count} 条")
    print(f"  成功率: {success_count / len(data_rows) * 100:.2f}%")

    if error_details:
        print(f"\n【错误详情】")
        for error in error_details:
            print(f"  批次 {error['batch']}: {error['error']} ({error['records_count']} 条记录)")

    print("\n" + "=" * 70)

    # 保存报告
    report = {
        "migration_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source": {
            "spreadsheet_token": source_spreadsheet_token,
            "sheet_id": source_sheet_id,
            "total_rows": len(data_rows)
        },
        "target": {
            "app_token": target_app_token,
            "table_id": target_table_id,
            "url": f"https://u6lb91ymjl.feishu.cn/base/{target_app_token}?table={target_table_id}"
        },
        "result": {
            "success_count": success_count,
            "error_count": error_count,
            "success_rate": f"{success_count / len(data_rows) * 100:.2f}%"
        },
        "errors": error_details
    }

    report_path = f"Output/migration_report_{time.strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"\n✓ 迁移报告已保存到: {report_path}")

if __name__ == "__main__":
    main()
