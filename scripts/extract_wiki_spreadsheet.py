"""
从wiki URL提取电子表格信息并访问数据
"""
import os
import sys
import requests
import json
import re
from urllib.parse import urlparse, parse_qs

# 设置输出编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 飞书配置
APP_ID = 'cli_a870d0b51439100d'
APP_SECRET = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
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

def analyze_wiki_url(wiki_url):
    """分析wiki URL，提取可能的电子表格token"""
    print(f"分析wiki URL: {wiki_url}")

    # 从URL中提取wiki token
    parsed = urlparse(wiki_url)
    path_parts = parsed.path.split('/')

    if 'wiki' in path_parts:
        wiki_index = path_parts.index('wiki')
        if wiki_index + 1 < len(path_parts):
            wiki_token = path_parts[wiki_index + 1]
            print(f"提取到的wiki token: {wiki_token}")
            return wiki_token

    return None

def get_wiki_node_info(token, wiki_token):
    """获取Wiki节点信息"""
    url = f"{BASE_URL}/wiki/v2/spaces/get_node"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "token": wiki_token
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def find_spreadsheet_in_wiki(token, wiki_token):
    """在wiki中查找电子表格"""
    # 先获取wiki节点信息
    wiki_info = get_wiki_node_info(token, wiki_token)
    print("Wiki节点信息:")
    print(json.dumps(wiki_info, ensure_ascii=False, indent=2)[:1000])

    if wiki_info.get("code") == 0:
        node_info = wiki_info.get("data", {}).get("node", {})
        obj_token = node_info.get("obj_token")

        if obj_token:
            print(f"找到obj_token: {obj_token}")

            # 如果这是一个电子表格，obj_token就是spreadsheet_token
            return obj_token

    return None

def get_spreadsheet_metainfo(token, spreadsheet_token):
    """获取电子表格元信息"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/metainfo"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    response = requests.get(url, headers=headers)

    if response.status_code != 200:
        print(f"HTTP状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        return None

    return response.json()

def get_sheet_data(token, spreadsheet_token, sheet_id, limit_rows=10):
    """获取工作表数据（前几行）"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values/{sheet_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    # 限制行数
    params = {
        "range": f"A1:Z{limit_rows}"  # 获取前limit_rows行，A到Z列
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def main():
    """主函数"""
    wiki_url = "https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f"

    try:
        # 获取访问token
        access_token = get_tenant_access_token()
        print(f"获取到访问token: {access_token[:20]}...")

        # 从URL提取wiki token
        wiki_token = analyze_wiki_url(wiki_url)
        if not wiki_token:
            print("无法从URL提取wiki token")
            return

        # 查找电子表格
        spreadsheet_token = find_spreadsheet_in_wiki(access_token, wiki_token)
        if not spreadsheet_token:
            print("未找到电子表格token")
            return

        print(f"\\n找到电子表格token: {spreadsheet_token}")

        # 获取电子表格信息
        meta_info = get_spreadsheet_metainfo(access_token, spreadsheet_token)
        if not meta_info:
            print("无法获取电子表格信息")
            return

        print("\\n电子表格信息:")
        print(json.dumps(meta_info, ensure_ascii=False, indent=2)[:2000])

        if meta_info.get("code") == 0:
            sheets = meta_info.get("data", {}).get("sheets", [])
            print(f"\\n找到 {len(sheets)} 个工作表:")

            for i, sheet in enumerate(sheets, 1):
                sheet_id = sheet.get("sheet_id")
                title = sheet.get("title")
                print(f"{i}. {title} (ID: {sheet_id})")

                # 获取第一个工作表的数据
                if i == 1:
                    print(f"\\n获取工作表 '{title}' 的前10行数据:")
                    sheet_data = get_sheet_data(access_token, spreadsheet_token, sheet_id, 10)

                    if sheet_data.get("code") == 0:
                        values = sheet_data.get("data", {}).get("values", [])
                        print(f"数据行数: {len(values)}")

                        for row_idx, row in enumerate(values[:5], 1):  # 只显示前5行
                            print(f"第{row_idx}行: {row}")

            # 保存结果
            result = {
                "wiki_url": wiki_url,
                "wiki_token": wiki_token,
                "spreadsheet_token": spreadsheet_token,
                "meta_info": meta_info
            }

            with open("Output/wiki_spreadsheet_info.json", "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            print(f"\\n信息已保存到: Output/wiki_spreadsheet_info.json")

    except Exception as e:
        print(f"错误: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()