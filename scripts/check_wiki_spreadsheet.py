"""
检查飞书Wiki页面中的电子表格内容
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

def get_spreadsheet_info(token, spreadsheet_token):
    """获取电子表格信息"""
    # 使用v2版本API
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/metainfo"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)

    # 检查响应状态
    if response.status_code != 200:
        print(f"HTTP状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        return {"code": response.status_code, "msg": "HTTP请求失败"}

    try:
        return response.json()
    except Exception as e:
        print(f"JSON解析错误: {e}")
        print(f"原始响应: {response.text[:500]}")
        return {"code": -1, "msg": f"JSON解析失败: {str(e)}"}

def get_sheet_values(token, spreadsheet_token, sheet_id, range_str=""):
    """获取工作表的值"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values/{sheet_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    # 添加查询参数
    params = {}
    if range_str:
        params["range"] = range_str

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def get_sheet_batch_values(token, spreadsheet_token, ranges):
    """批量获取工作表的值"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values_batch_get"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "ranges": ranges
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def main():
    # Wiki URL: https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f
    node_token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print("=" * 60)
    print("获取飞书Wiki电子表格内容")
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
    spreadsheet_token = node_data.get("obj_token")
    obj_type = node_data.get("obj_type")
    title = node_data.get("title")

    print(f"✓ 文档类型: {obj_type}")
    print(f"✓ 文档标题: {title}")
    print(f"✓ 电子表格Token: {spreadsheet_token}")

    # 3. 获取电子表格元信息
    print(f"\n[3] 获取电子表格元信息...")
    spreadsheet_info = get_spreadsheet_info(token, spreadsheet_token)

    if spreadsheet_info.get("code") != 0:
        print(f"✗ 获取电子表格信息失败: {spreadsheet_info.get('msg')}")
        print(f"响应详情: {json.dumps(spreadsheet_info, indent=2, ensure_ascii=False)}")
        return

    properties = spreadsheet_info.get("data", {}).get("properties", {})
    sheets = properties.get("sheets", [])

    print(f"✓ 电子表格标题: {properties.get('title')}")
    print(f"✓ 工作表数量: {len(sheets)}")

    # 4. 获取每个工作表的数据
    total_rows = 0
    total_sheets = len(sheets)

    for sheet in sheets:
        sheet_id = sheet.get("sheet_id")
        sheet_title = sheet.get("title")
        row_count = sheet.get("row_count")
        column_count = sheet.get("column_count")

        print(f"\n[4] 工作表: {sheet_title}")
        print(f"  ID: {sheet_id}")
        print(f"  行数: {row_count}")
        print(f"  列数: {column_count}")

        # 获取工作表数据
        print(f"  获取数据...")
        values_result = get_sheet_values(token, spreadsheet_token, sheet_id)

        if values_result.get("code") != 0:
            print(f"  ✗ 获取数据失败: {values_result.get('msg')}")
            continue

        data = values_result.get("data", {})
        values = data.get("valueRange", {}).get("values", [])

        actual_row_count = len(values)
        total_rows += actual_row_count

        print(f"  ✓ 实际数据行数: {actual_row_count}")

        # 显示前几行数据
        if values:
            print(f"  前3行数据预览:")
            for i, row in enumerate(values[:3]):
                print(f"    行 {i+1}: {row}")

        # 统计非空行（假设第一列不为空表示有效数据）
        non_empty_rows = 0
        for row in values:
            if row and len(row) > 0 and row[0]:
                non_empty_rows += 1

        print(f"  ✓ 非空数据行数: {non_empty_rows}")

    print("\n" + "=" * 60)
    print(f"统计结果:")
    print(f"  电子表格标题: {title}")
    print(f"  工作表数量: {total_sheets}")
    print(f"  总数据行数: {total_rows}")
    print(f"  总记录数/文件数: {max(0, total_rows - total_sheets)}")  # 减去表头行
    print("=" * 60)

if __name__ == "__main__":
    main()
