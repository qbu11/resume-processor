"""
检查飞书Wiki页面中的多维表格内容
"""
import os
import sys
import requests
import json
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

def get_wiki_node_info(token, node_token):
    """获取Wiki节点信息"""
    url = f"{BASE_URL}/wiki/v2/spaces/get_node"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "token": node_token
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def get_bitable_tables(token, app_token):
    """获取多维表格的所有表"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "page_size": 100
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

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

def get_all_bitable_records(token, app_token, table_id):
    """获取所有多维表格记录（处理分页）"""
    all_records = []
    page_token = None

    while True:
        result = get_bitable_records(token, app_token, table_id, page_token=page_token)

        if result.get("code") != 0:
            print(f"  ✗ 获取记录失败: {result.get('msg')}")
            break

        data = result.get("data", {})
        records = data.get("items", [])
        all_records.extend(records)

        # 检查是否有下一页
        has_more = data.get("has_more", False)
        page_token = data.get("page_token")

        if not has_more:
            break

    return all_records

def main():
    # Wiki URL: https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f
    node_token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print("=" * 60)
    print("获取飞书Wiki多维表格内容")
    print("=" * 60)

    # 1. 获取访问令牌
    print("\n[1] 获取访问令牌...")
    token = get_tenant_access_token()
    print(f"✓ Token获取成功")

    # 2. 获取Wiki节点信息
    print(f"\n[2] 获取Wiki节点信息 (node_token: {node_token})...")
    node_info = get_wiki_node_info(token, node_token)

    if node_info.get("code") != 0:
        print(f"✗ 获取节点信息失败: {node_info.get('msg')}")
        return

    # 获取文档ID
    node_data = node_info.get("data", {}).get("node", {})
    app_token = node_data.get("obj_token")
    obj_type = node_data.get("obj_type")
    title = node_data.get("title")

    print(f"✓ 文档类型: {obj_type}")
    print(f"✓ 文档标题: {title}")
    print(f"✓ 多维表格Token: {app_token}")

    # 尝试作为多维表格访问
    print(f"\n[3] 尝试获取多维表格的所有数据表...")
    tables_result = get_bitable_tables(token, app_token)

    if tables_result.get("code") != 0:
        print(f"✗ 获取数据表失败: {tables_result.get('msg')}")
        print(f"完整响应: {json.dumps(tables_result, indent=2, ensure_ascii=False)}")

        # 如果是sheet类型，尝试使用电子表格API
        if obj_type == "sheet":
            print("\n这是一个电子表格(sheet)，不是多维表格(bitable)")
            print("请使用电子表格API访问")
        return

    # 获取所有表
    tables = tables_result.get("data", {}).get("items", [])
    total_tables = len(tables)

    print(f"✓ 找到 {total_tables} 个数据表")

    total_records = 0

    # 遍历每个表
    for idx, table in enumerate(tables, 1):
        table_id = table.get("table_id")
        table_name = table.get("name")

        print(f"\n[{idx}] 数据表: {table_name}")
        print(f"  表ID: {table_id}")

        # 获取表的所有记录
        print(f"  获取记录...")
        records = get_all_bitable_records(token, app_token, table_id)

        record_count = len(records)
        total_records += record_count

        print(f"  ✓ 记录数: {record_count}")

        # 显示前几条记录
        if records:
            print(f"  前3条记录预览:")
            for i, record in enumerate(records[:3], 1):
                fields = record.get("fields", {})
                print(f"    记录 {i}:")
                # 显示字段（最多显示前5个字段）
                field_items = list(fields.items())[:5]
                for key, value in field_items:
                    # 截断长字符串
                    if isinstance(value, str) and len(value) > 50:
                        value = value[:50] + "..."
                    print(f"      {key}: {value}")
                if len(fields) > 5:
                    print(f"      ... (还有 {len(fields) - 5} 个字段)")

    print("\n" + "=" * 60)
    print(f"统计结果:")
    print(f"  文档标题: {title}")
    print(f"  数据表数量: {total_tables}")
    print(f"  总记录数: {total_records}")
    print(f"  总文件数: {total_records}")  # 假设每条记录对应一个文件
    print("=" * 60)

if __name__ == "__main__":
    main()
