"""
列出多维表格中的所有数据表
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


def list_all_tables(app_id: str, app_secret: str, app_token: str):
    """列出所有数据表"""

    # 创建飞书客户端
    client = lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .log_level(lark.LogLevel.WARNING) \
        .build()

    print("=" * 80)
    print(f"列出多维表格中的所有数据表")
    print(f"app_token: {app_token}")
    print("=" * 80)

    # 获取表格列表
    request = ListAppTableRequest.builder() \
        .app_token(app_token) \
        .build()

    response = client.bitable.v1.app_table.list(request)

    if not response.success():
        print(f"获取表格列表失败: {response.msg}")
        return

    if response.data and response.data.items:
        print(f"\n找到 {len(response.data.items)} 个数据表:\n")

        tables_info = []
        for i, table in enumerate(response.data.items, 1):
            print(f"{i}. 表名: {table.name}")
            print(f"   table_id: {table.table_id}")
            print()

            tables_info.append({
                "name": table.name,
                "table_id": table.table_id
            })

            # 获取每个表的记录数
            try:
                rec_request = ListAppTableRecordRequest.builder() \
                    .app_token(app_token) \
                    .table_id(table.table_id) \
                    .page_size(1) \
                    .build()

                rec_response = client.bitable.v1.app_table_record.list(rec_request)

                if rec_response.success() and rec_response.data:
                    print(f"   记录数: {rec_response.data.total}")
                    tables_info[-1]["record_count"] = rec_response.data.total
            except Exception as e:
                print(f"   记录数: 获取失败 - {e}")

            print()

        # 保存结果
        with open("Output/tables_list.json", "w", encoding="utf-8") as f:
            json.dump({
                "app_token": app_token,
                "tables": tables_info
            }, f, ensure_ascii=False, indent=2)

        print(f"表格列表已保存到: Output/tables_list.json")
    else:
        print("没有找到数据表")


if __name__ == "__main__":
    app_id = 'cli_a870d0b51439100d'
    app_secret = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
    app_token = 'UxY8byQnGaufHusM87pcgmZ2nmb'

    list_all_tables(app_id, app_secret, app_token)
