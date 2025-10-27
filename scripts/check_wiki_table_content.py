"""
检查飞书Wiki页面中的表格内容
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

def get_wiki_blocks(token, document_id):
    """获取Wiki文档的块内容"""
    url = f"{BASE_URL}/docx/v1/documents/{document_id}/blocks"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "page_size": 500
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def get_bitable_from_block(token, block_id, document_id):
    """从块中获取多维表格信息"""
    url = f"{BASE_URL}/docx/v1/documents/{document_id}/blocks/{block_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    return response.json()

def get_bitable_views(token, app_token, table_id):
    """获取多维表格的视图列表"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/views"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    return response.json()

def get_bitable_records(token, app_token, table_id, view_id=None):
    """获取多维表格的记录"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "page_size": 500
    }
    if view_id:
        params["view_id"] = view_id

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def main():
    # Wiki URL: https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f
    node_token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print("=" * 60)
    print("获取飞书Wiki表格内容")
    print("=" * 60)

    # 1. 获取访问令牌
    print("\n[1] 获取访问令牌...")
    token = get_tenant_access_token()
    print(f"✓ Token获取成功")

    # 2. 获取Wiki节点信息
    print(f"\n[2] 获取Wiki节点信息 (node_token: {node_token})...")
    node_info = get_wiki_node_info(token, node_token)
    print(f"响应: {json.dumps(node_info, indent=2, ensure_ascii=False)}")

    if node_info.get("code") != 0:
        print(f"✗ 获取节点信息失败: {node_info.get('msg')}")
        return

    # 获取文档ID
    node_data = node_info.get("data", {}).get("node", {})
    obj_token = node_data.get("obj_token")
    obj_type = node_data.get("obj_type")

    print(f"✓ 文档类型: {obj_type}")
    print(f"✓ 文档Token: {obj_token}")

    # 3. 获取Wiki文档块
    print(f"\n[3] 获取Wiki文档内容块...")
    blocks_result = get_wiki_blocks(token, obj_token)
    print(f"响应: {json.dumps(blocks_result, indent=2, ensure_ascii=False)}")

    if blocks_result.get("code") != 0:
        print(f"✗ 获取文档块失败: {blocks_result.get('msg')}")
        return

    blocks = blocks_result.get("data", {}).get("items", [])
    print(f"✓ 找到 {len(blocks)} 个内容块")

    # 4. 查找多维表格块
    print(f"\n[4] 查找多维表格...")
    bitable_blocks = []
    for block in blocks:
        block_type = block.get("block_type")
        if block_type in [17, "bitable"]:  # 17是多维表格的block_type
            bitable_blocks.append(block)
            print(f"✓ 找到多维表格块: {block.get('block_id')}")

    if not bitable_blocks:
        print("✗ 未找到多维表格块")
        return

    # 5. 获取每个多维表格的数据
    total_records = 0
    total_tables = 0

    for bitable_block in bitable_blocks:
        block_id = bitable_block.get("block_id")
        bitable_data = bitable_block.get("bitable", {})
        app_token = bitable_data.get("token")

        print(f"\n[5] 处理多维表格: {app_token}")

        # 获取表格详情
        block_detail = get_bitable_from_block(token, block_id, obj_token)
        print(f"表格详情: {json.dumps(block_detail, indent=2, ensure_ascii=False)}")

        if not app_token:
            print("✗ 无法获取表格token")
            continue

        # 获取表格中的所有数据表
        views_result = get_bitable_views(token, app_token, "")

        # 尝试直接获取记录
        print(f"\n[6] 获取表格记录...")
        # 由于我们不知道table_id，尝试使用app_token作为参数
        # 这里需要先列出所有的表

        # 使用API列出所有表
        tables_url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8"
        }
        tables_response = requests.get(tables_url, headers=headers)
        tables_result = tables_response.json()

        print(f"表列表响应: {json.dumps(tables_result, indent=2, ensure_ascii=False)}")

        if tables_result.get("code") == 0:
            tables = tables_result.get("data", {}).get("items", [])
            print(f"✓ 找到 {len(tables)} 个数据表")
            total_tables += len(tables)

            for table in tables:
                table_id = table.get("table_id")
                table_name = table.get("name")
                print(f"\n  表名: {table_name} (ID: {table_id})")

                # 获取表格记录
                records_result = get_bitable_records(token, app_token, table_id)
                if records_result.get("code") == 0:
                    records = records_result.get("data", {}).get("items", [])
                    record_count = len(records)
                    total_records += record_count
                    print(f"  ✓ 记录数: {record_count}")

                    # 显示前几条记录
                    if records:
                        print(f"  前3条记录预览:")
                        for i, record in enumerate(records[:3]):
                            print(f"    记录 {i+1}: {json.dumps(record.get('fields', {}), indent=6, ensure_ascii=False)}")
                else:
                    print(f"  ✗ 获取记录失败: {records_result.get('msg')}")
        else:
            print(f"✗ 获取表列表失败: {tables_result.get('msg')}")

    print("\n" + "=" * 60)
    print(f"统计结果:")
    print(f"  总表格数: {total_tables}")
    print(f"  总记录数: {total_records}")
    print(f"  总文件数: {total_records}")  # 假设每条记录对应一个文件
    print("=" * 60)

if __name__ == "__main__":
    main()
