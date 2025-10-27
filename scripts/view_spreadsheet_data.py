"""
查看电子表格的实际数据结构
"""
import os
import sys
import requests
import json

# 设置输出编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 飞书配置
APP_ID = 'cli_a870d0b51439100d'
APP_SECRET = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
BASE_URL = "https://open.feishu.cn/open-apis"

# 从之前的分析中获取
SPREADSHEET_TOKEN = "ZvYissq5khBkkStwMzrcBrj3nde"
SHEET_ID = "ppyDFs"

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

def get_sheet_data(token, spreadsheet_token, sheet_id, start_row, end_row):
    """获取工作表数据"""
    url = f"{BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values/{sheet_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    # 限制行数范围
    params = {
        "range": f"A{start_row}:Z{end_row}",  # A到Z列
        "valueRenderOption": "ToString",  # 以文本形式返回
        "dateTimeRenderOption": "FormattedString"  # 日期格式化为字符串
    }

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def main():
    """主函数"""
    try:
        # 获取访问token
        access_token = get_tenant_access_token()
        print(f"获取到访问token")

        # 获取表头（第1行）
        print("\\n" + "="*80)
        print("获取表头（第1行）")
        print("="*80)

        header_data = get_sheet_data(access_token, SPREADSHEET_TOKEN, SHEET_ID, 1, 1)

        if header_data.get("code") == 0:
            values = header_data.get("data", {}).get("values", [])
            if values and len(values) > 0:
                headers = values[0]
                print(f"\\n共 {len(headers)} 列:")
                for i, header in enumerate(headers, 1):
                    print(f"  {i}. {header}")
                print()

        # 获取前5行数据
        print("\\n" + "="*80)
        print("获取前5行数据（包括表头）")
        print("="*80)

        data = get_sheet_data(access_token, SPREADSHEET_TOKEN, SHEET_ID, 1, 5)

        if data.get("code") == 0:
            values = data.get("data", {}).get("values", [])
            print(f"\\n获取到 {len(values)} 行数据")

            for row_idx, row in enumerate(values, 1):
                print(f"\\n第 {row_idx} 行（共{len(row)}列）:")
                for col_idx, cell in enumerate(row[:5], 1):  # 只显示前5列
                    # 截断太长的内容
                    cell_str = str(cell) if cell else ""
                    if len(cell_str) > 50:
                        cell_str = cell_str[:50] + "..."
                    print(f"    列{col_idx}: {cell_str}")

            # 保存完整数据
            result = {
                "spreadsheet_token": SPREADSHEET_TOKEN,
                "sheet_id": SHEET_ID,
                "sample_data": values
            }

            with open("Output/spreadsheet_sample_data.json", "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            print(f"\\n样本数据已保存到: Output/spreadsheet_sample_data.json")

    except Exception as e:
        print(f"错误: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
