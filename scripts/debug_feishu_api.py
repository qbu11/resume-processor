"""
调试飞书API响应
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


def debug_api_response(app_id: str, app_secret: str, app_token: str, table_id: str):
    """调试API响应"""

    # 创建飞书客户端
    client = lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .log_level(lark.LogLevel.DEBUG) \
        .build()

    print("=" * 80)
    print("调试飞书API响应")
    print("=" * 80)
    print(f"app_id: {app_id}")
    print(f"app_token: {app_token}")
    print(f"table_id: {table_id}")
    print()

    # 构建请求
    request = ListAppTableRecordRequest.builder() \
        .app_token(app_token) \
        .table_id(table_id) \
        .page_size(5) \
        .build()

    print("发送请求...")
    response = client.bitable.v1.app_table_record.list(request)

    print(f"\n响应状态: {response.success()}")
    print(f"响应code: {response.code}")
    print(f"响应msg: {response.msg}")

    if response.raw:
        print(f"\n原始响应:")
        try:
            raw_data = json.loads(response.raw.content.decode('utf-8'))
            print(json.dumps(raw_data, ensure_ascii=False, indent=2))
        except:
            print(response.raw.content[:1000])

    if response.data:
        print(f"\n解析后的数据:")
        print(f"  has_more: {response.data.has_more}")
        print(f"  page_token: {response.data.page_token}")
        print(f"  total: {response.data.total}")

        if response.data.items:
            print(f"  items数量: {len(response.data.items)}")
            print(f"\n第一条记录:")
            item = response.data.items[0]
            print(f"    record_id: {item.record_id}")
            print(f"    created_time: {item.created_time}")
            print(f"    last_modified_time: {item.last_modified_time}")

            if item.fields:
                print(f"    fields数量: {len(item.fields)}")
                for field_name in item.fields.keys():
                    print(f"      - {field_name}")
        else:
            print(f"  items: None 或空列表")
    else:
        print("\n没有data字段")


if __name__ == "__main__":
    app_id = 'cli_a870d0b51439100d'
    app_secret = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
    app_token = 'UxY8byQnGaufHusM87pcgmZ2nmb'
    table_id = 'tbl1peqv1uGZyayI'

    debug_api_response(app_id, app_secret, app_token, table_id)
