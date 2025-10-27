"""
详细检查飞书Wiki电子表格内容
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

def get_spreadsheet_metainfo(token, spreadsheet_token):
    """获取电子表格元信息"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/metainfo"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    print(f"  API响应状态码: {response.status_code}")
    print(f"  API响应内容: {response.text[:500]}")

    if response.status_code != 200:
        return {"code": response.status_code, "msg": "HTTP请求失败"}

    try:
        return response.json()
    except Exception as e:
        return {"code": -1, "msg": f"JSON解析失败: {str(e)}"}

def get_spreadsheet_sheets(token, spreadsheet_token):
    """获取电子表格的所有工作表（sheets）"""
    url = f"{BASE_URL}/sheets/v3/spreadsheets/{spreadsheet_token}/sheets/query"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    print(f"  V3 API响应状态码: {response.status_code}")
    print(f"  V3 API响应: {response.text[:500]}")

    if response.status_code != 200:
        return {"code": response.status_code, "msg": "HTTP请求失败"}

    try:
        return response.json()
    except Exception as e:
        return {"code": -1, "msg": f"JSON解析失败: {str(e)}"}

def get_sheet_range_values(token, spreadsheet_token, sheet_id, range_str):
    """获取工作表指定范围的值"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values/{sheet_id}!{range_str}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    return response.json()

def get_sheet_all_values(token, spreadsheet_token, sheet_id):
    """获取工作表的所有值"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values/{sheet_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)
    return response.json()

def main():
    # Wiki URL: https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f
    node_token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print("=" * 60)
    print("详细检查飞书Wiki电子表格内容")
    print("=" * 60)

    # 1. 获取访问令牌
    print("\n[1] 获取访问令牌...")
    token = get_tenant_access_token()
    print(f"✓ Token获取成功")

    # 2. 获取Wiki节点信息
    print(f"\n[2] 获取Wiki节点信息...")
    node_info = get_wiki_node_info(token, node_token)

    if node_info.get("code") != 0:
        print(f"✗ 获取节点信息失败: {node_info.get('msg')}")
        return

    node_data = node_info.get("data", {}).get("node", {})
    spreadsheet_token = node_data.get("obj_token")
    obj_type = node_data.get("obj_type")
    title = node_data.get("title")

    print(f"✓ 文档类型: {obj_type}")
    print(f"✓ 文档标题: {title}")
    print(f"✓ 电子表格Token: {spreadsheet_token}")

    # 3. 获取电子表格元信息 (v2)
    print(f"\n[3] 获取电子表格元信息 (V2 API)...")
    metainfo = get_spreadsheet_metainfo(token, spreadsheet_token)
    print(f"V2 完整响应: {json.dumps(metainfo, indent=2, ensure_ascii=False)}")

    # 4. 尝试使用v3 API获取工作表列表
    print(f"\n[4] 获取工作表列表 (V3 API)...")
    sheets_result = get_spreadsheet_sheets(token, spreadsheet_token)
    print(f"V3 完整响应: {json.dumps(sheets_result, indent=2, ensure_ascii=False)}")

    if sheets_result.get("code") == 0:
        sheets = sheets_result.get("data", {}).get("sheets", [])
        print(f"\n✓ 找到 {len(sheets)} 个工作表")

        total_records = 0

        for idx, sheet in enumerate(sheets, 1):
            sheet_id = sheet.get("sheet_id")
            title = sheet.get("title")

            print(f"\n[{idx}] 工作表: {title}")
            print(f"  工作表ID: {sheet_id}")

            # 获取工作表数据
            print(f"  获取数据...")
            values_result = get_sheet_all_values(token, spreadsheet_token, sheet_id)

            if values_result.get("code") != 0:
                print(f"  ✗ 获取数据失败: {values_result.get('msg')}")
                continue

            data = values_result.get("data", {})
            value_range = data.get("valueRange", {})
            values = value_range.get("values", [])

            row_count = len(values)
            total_records += row_count

            print(f"  ✓ 总行数: {row_count}")

            # 统计非空行
            non_empty_rows = 0
            for row in values:
                if row and any(cell for cell in row if cell):
                    non_empty_rows += 1

            print(f"  ✓ 非空行数: {non_empty_rows}")

            # 显示前几行
            if values:
                print(f"  前3行数据预览:")
                for i, row in enumerate(values[:3], 1):
                    print(f"    行 {i}: {row}")

        print("\n" + "=" * 60)
        print(f"统计结果:")
        print(f"  工作表数量: {len(sheets)}")
        print(f"  总行数: {total_records}")
        print(f"  有效数据行数(预估): {max(0, total_records - len(sheets))}")
        print("=" * 60)

if __name__ == "__main__":
    main()
