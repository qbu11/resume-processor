#!/usr/bin/env python3
"""
测试从Wiki URL中提取电子表格Token
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv

def main():
    """主函数"""
    load_dotenv()

    print("="*60)
    print("电子表格Token提取测试")
    print("="*60)

    # Wiki Token
    WIKI_TOKEN = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print(f"\n分析您提供的Wiki URL:")
    print(f"https://u6lb91ymjl.feishu.cn/wiki/{WIKI_TOKEN}")

    print(f"\n如果这个Wiki页面包含飞书电子表格，您需要:")
    print(f"1. 在浏览器中打开Wiki页面")
    print(f"2. 找到嵌入的电子表格")
    print(f"3. 点击进入电子表格（通常会打开新标签页）")
    print(f"4. 复制电子表格的完整URL")

    print(f"\n电子表格的URL格式通常是:")
    print(f"https://u6lb91ymjl.feishu.cn/sheets/SPREADSHEET_TOKEN")

    print(f"\n或者，您可以直接告诉我电子表格的Token")

    # 尝试使用Wiki Token作为电子表格Token
    print(f"\n让我尝试将Wiki Token作为电子表格Token测试...")

    from lark_oapi.api.sheets.v3 import GetSpreadsheetRequest
    import lark_oapi as lark

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    client = lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .log_level(lark.LogLevel.INFO) \
        .build()

    try:
        # 尝试使用Wiki Token作为电子表格Token
        request = GetSpreadsheetRequest.builder() \
            .spreadsheet_token(WIKI_TOKEN) \
            .build()

        response = client.sheets.v3.spreadsheet.get(request)

        if response.success():
            print(f"✓ 成功！Wiki Token就是电子表格Token")
            spreadsheet = response.data.spreadsheet
            print(f"\n电子表格信息:")
            print(f"  - 标题: {spreadsheet.title}")
            print(f"  - Token: {WIKI_TOKEN}")

            if spreadsheet.sheets:
                print(f"  - 工作表数量: {len(spreadsheet.sheets)}")
                for i, sheet in enumerate(spreadsheet.sheets, 1):
                    print(f"    {i}. {sheet.title} (ID: {sheet.sheet_id})")

                # 保存信息
                import json
                output_file = "Output/source_spreadsheet_info.json"
                os.makedirs("Output", exist_ok=True)

                sheet_info = {
                    "spreadsheet_token": WIKI_TOKEN,
                    "title": spreadsheet.title,
                    "sheets": [
                        {
                            "title": sheet.title,
                            "sheet_id": sheet.sheet_id
                        }
                        for sheet in spreadsheet.sheets
                    ]
                }

                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(sheet_info, f, ensure_ascii=False, indent=2)

                print(f"\n电子表格信息已保存到: {output_file}")

                # 询问是否立即执行迁移
                proceed = input("\n是否立即执行迁移? (y/N): ").strip().lower()
                if proceed == 'y':
                    print(f"\n准备执行迁移...")
                    os.system(f'python scripts/sheet_to_bitable_migrator.py')

        else:
            print(f"✗ Wiki Token不是电子表格Token")
            print(f"错误: {response.msg}")
            print(f"\n请提供正确的电子表格Token或URL")

    except Exception as e:
        print(f"✗ 测试失败: {str(e)}")

    print("\n" + "="*60)
    print("测试完成!")
    print("="*60)


if __name__ == "__main__":
    main()