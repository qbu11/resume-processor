"""
生成飞书Wiki电子表格的详细统计报告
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

def get_spreadsheet_sheets(token, spreadsheet_token):
    """获取电子表格的所有工作表"""
    url = f"{BASE_URL}/sheets/v3/spreadsheets/{spreadsheet_token}/sheets/query"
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

def count_files_in_cell(cell_value):
    """统计单元格中的文件数量"""
    if not cell_value:
        return 0

    if isinstance(cell_value, list):
        # 检查是否是附件列表
        file_count = 0
        for item in cell_value:
            if isinstance(item, dict) and item.get('type') == 'attachment':
                file_count += 1
        return file_count

    return 0

def main():
    # Wiki URL: https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f
    node_token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print("=" * 70)
    print(" " * 15 + "飞书Wiki表格统计报告")
    print("=" * 70)

    # 1. 获取访问令牌
    print("\n[步骤1] 获取访问令牌...")
    token = get_tenant_access_token()
    print("✓ Token获取成功")

    # 2. 获取Wiki节点信息
    print(f"\n[步骤2] 获取Wiki节点信息...")
    node_info = get_wiki_node_info(token, node_token)

    if node_info.get("code") != 0:
        print(f"✗ 获取节点信息失败: {node_info.get('msg')}")
        return

    node_data = node_info.get("data", {}).get("node", {})
    spreadsheet_token = node_data.get("obj_token")
    obj_type = node_data.get("obj_type")
    title = node_data.get("title")

    print(f"✓ 文档标题: {title}")
    print(f"✓ 文档类型: {obj_type}")
    print(f"✓ 电子表格Token: {spreadsheet_token}")

    # 3. 获取工作表列表
    print(f"\n[步骤3] 获取工作表列表...")
    sheets_result = get_spreadsheet_sheets(token, spreadsheet_token)

    if sheets_result.get("code") != 0:
        print(f"✗ 获取工作表失败: {sheets_result.get('msg')}")
        return

    sheets = sheets_result.get("data", {}).get("sheets", [])
    print(f"✓ 找到 {len(sheets)} 个工作表")

    # 4. 统计数据
    print(f"\n[步骤4] 统计数据...")
    total_rows = 0
    total_data_rows = 0
    total_files = 0

    for idx, sheet in enumerate(sheets, 1):
        sheet_id = sheet.get("sheet_id")
        sheet_title = sheet.get("title")
        grid_props = sheet.get("grid_properties", {})
        declared_row_count = grid_props.get("row_count", 0)

        print(f"\n  工作表 {idx}: {sheet_title}")
        print(f"  ├─ 工作表ID: {sheet_id}")
        print(f"  ├─ 声明行数: {declared_row_count}")

        # 获取工作表数据
        values_result = get_sheet_all_values(token, spreadsheet_token, sheet_id)

        if values_result.get("code") != 0:
            print(f"  └─ ✗ 获取数据失败: {values_result.get('msg')}")
            continue

        data = values_result.get("data", {})
        value_range = data.get("valueRange", {})
        values = value_range.get("values", [])

        row_count = len(values)
        total_rows += row_count

        # 找到简历列（假设表头在第一行）
        resume_col_index = -1
        if values:
            header_row = values[0]
            for i, cell in enumerate(header_row):
                if cell and '简历' in str(cell):
                    resume_col_index = i
                    break

        print(f"  ├─ 实际行数: {row_count}")

        # 统计数据行（跳过表头）
        data_rows = max(0, row_count - 1)
        total_data_rows += data_rows

        # 统计文件数
        file_count = 0
        if resume_col_index >= 0:
            for row in values[1:]:  # 跳过表头
                if len(row) > resume_col_index:
                    cell_value = row[resume_col_index]
                    file_count += count_files_in_cell(cell_value)

        total_files += file_count

        print(f"  ├─ 数据行数: {data_rows}")
        print(f"  ├─ 简历列索引: {resume_col_index}")
        print(f"  └─ 简历文件数: {file_count}")

    # 5. 生成报告
    print("\n" + "=" * 70)
    print(" " * 25 + "统计结果")
    print("=" * 70)
    print(f"\n【基本信息】")
    print(f"  文档标题: {title}")
    print(f"  Wiki链接: https://u6lb91ymjl.feishu.cn/wiki/{node_token}")
    print(f"  电子表格Token: {spreadsheet_token}")

    print(f"\n【工作表统计】")
    print(f"  工作表数量: {len(sheets)}")

    print(f"\n【数据统计】")
    print(f"  总行数(含表头): {total_rows}")
    print(f"  数据行数(不含表头): {total_data_rows}")
    print(f"  简历文件总数: {total_files}")

    print(f"\n【答案】")
    print(f"  表格中有 {total_data_rows} 行数据")
    print(f"  表格中有 {total_files} 个简历文件")

    print("\n" + "=" * 70)

    # 保存报告
    report = {
        "document_title": title,
        "wiki_url": f"https://u6lb91ymjl.feishu.cn/wiki/{node_token}",
        "spreadsheet_token": spreadsheet_token,
        "sheet_count": len(sheets),
        "total_rows": total_rows,
        "data_rows": total_data_rows,
        "file_count": total_files,
        "sheets": [
            {
                "title": sheet.get("title"),
                "sheet_id": sheet.get("sheet_id"),
            }
            for sheet in sheets
        ]
    }

    report_path = "Output/wiki_table_report.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"\n✓ 详细报告已保存到: {report_path}")

if __name__ == "__main__":
    main()
