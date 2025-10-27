"""
分析飞书表格结构
获取表格字段和示例记录
"""
import sys
import json
sys.path.insert(0, 'src')

try:
    import lark_oapi as lark
    from lark_oapi.api.bitable.v1 import *
except ImportError:
    print("请安装官方飞书SDK: pip install lark-oapi")
    sys.exit(1)


def analyze_table(app_id: str, app_secret: str, app_token: str, table_id: str):
    """分析表格结构"""

    # 创建飞书客户端
    client = lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .log_level(lark.LogLevel.WARNING) \
        .build()

    print(f"正在分析飞书表格...")
    print(f"app_token: {app_token}")
    print(f"table_id: {table_id}")
    print("-" * 80)

    # 获取表格字段信息
    print("\n【表格字段信息】")
    request = ListAppTableFieldRequest.builder() \
        .app_token(app_token) \
        .table_id(table_id) \
        .build()

    response = client.bitable.v1.app_table_field.list(request)

    if not response.success():
        print(f"获取字段失败: {response.msg}")
        return

    fields = []
    if response.data and response.data.items:
        for i, field in enumerate(response.data.items, 1):
            field_info = {
                "field_id": field.field_id,
                "field_name": field.field_name,
                "type": field.type
            }
            fields.append(field_info)
            print(f"{i}. {field.field_name}")
            print(f"   ID: {field.field_id}")
            print(f"   Type: {field.type}")

    print(f"\n共 {len(fields)} 个字段")

    # 获取前5条记录作为示例
    print("\n" + "-" * 80)
    print("【示例记录】（前5条）")

    request = ListAppTableRecordRequest.builder() \
        .app_token(app_token) \
        .table_id(table_id) \
        .page_size(5) \
        .build()

    response = client.bitable.v1.app_table_record.list(request)

    if not response.success():
        print(f"获取记录失败: {response.msg}")
        return

    if response.data and response.data.items:
        for i, item in enumerate(response.data.items, 1):
            print(f"\n记录 {i}:")
            print(f"  record_id: {item.record_id}")
            if item.fields:
                for field_name, field_value in item.fields.items():
                    print(f"  {field_name}: {field_value}")

    # 保存分析结果
    result = {
        "app_token": app_token,
        "table_id": table_id,
        "fields": fields,
        "total_fields": len(fields)
    }

    with open("Output/table_analysis.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("\n" + "-" * 80)
    print("分析结果已保存到: Output/table_analysis.json")


if __name__ == "__main__":
    # 从 validation_report.json 获取目标表格信息
    app_id = 'cli_a870d0b51439100d'
    app_secret = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
    app_token = 'UxY8byQnGaufHusM87pcgmZ2nmb'
    table_id = 'tbl1peqv1uGZyayI'

    analyze_table(app_id, app_secret, app_token, table_id)
