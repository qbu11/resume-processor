"""
检查飞书表格记录的详细数据结构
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


def inspect_records(app_id: str, app_secret: str, app_token: str, table_id: str):
    """检查记录详细数据"""

    # 创建飞书客户端
    client = lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .log_level(lark.LogLevel.WARNING) \
        .build()

    print("获取前5条记录的详细数据...")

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
            print(f"\n{'='*80}")
            print(f"记录 {i}")
            print(f"{'='*80}")
            print(f"record_id: {item.record_id}")

            if item.fields:
                print(f"\n字段数据:")
                for field_name, field_value in item.fields.items():
                    print(f"\n  [{field_name}]")
                    print(f"    类型: {type(field_value)}")
                    if isinstance(field_value, list) and field_value:
                        print(f"    是列表，包含 {len(field_value)} 项")
                        print(f"    第一项: {field_value[0]}")
                    else:
                        value_str = str(field_value)
                        if len(value_str) > 100:
                            value_str = value_str[:100] + "..."
                        print(f"    值: {value_str}")

            # 保存第一条记录的完整数据
            if i == 1:
                record_data = {
                    "record_id": item.record_id,
                    "fields": {}
                }
                if item.fields:
                    for k, v in item.fields.items():
                        if isinstance(v, (str, int, float, bool)):
                            record_data["fields"][k] = v
                        else:
                            record_data["fields"][k] = str(v)

                with open("Output/sample_record.json", "w", encoding="utf-8") as f:
                    json.dump(record_data, f, ensure_ascii=False, indent=2)
                print(f"\n第一条记录已保存到: Output/sample_record.json")


if __name__ == "__main__":
    app_id = 'cli_a870d0b51439100d'
    app_secret = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
    app_token = 'UxY8byQnGaufHusM87pcgmZ2nmb'
    table_id = 'tbl1peqv1uGZyayI'

    inspect_records(app_id, app_secret, app_token, table_id)
