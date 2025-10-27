#!/usr/bin/env python3
"""
自动检测和获取电子表格Token
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import lark_oapi as lark
from lark_oapi.api.sheets.v3 import GetSpreadsheetRequest

def test_token_as_spreadsheet(token: str, client) -> dict:
    """测试Token是否为电子表格Token"""
    try:
        request = GetSpreadsheetRequest.builder().spreadsheet_token(token).build()
        response = client.sheets.v3.spreadsheet.get(request)

        if response.success():
            spreadsheet = response.data.spreadsheet
            return {
                "is_spreadsheet": True,
                "title": spreadsheet.title,
                "sheets": [{"title": sheet.title, "sheet_id": sheet.sheet_id} for sheet in spreadsheet.sheets]
            }
        else:
            return {"is_spreadsheet": False, "error": response.msg}
    except Exception as e:
        return {"is_spreadsheet": False, "error": str(e)}

def main():
    """主函数"""
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    client = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()

    print("="*60)
    print("飞书电子表格Token检测工具")
    print("="*60)

    # 已知的Wiki Token
    wiki_token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print(f"\n1. 测试Wiki Token: {wiki_token}")
    result = test_token_as_spreadsheet(wiki_token, client)

    if result["is_spreadsheet"]:
        print(f"   [OK] 这是一个电子表格!")
        print(f"   标题: {result['title']}")
        print(f"   工作表数量: {len(result['sheets'])}")

        for i, sheet in enumerate(result['sheets'], 1):
            print(f"     {i}. {sheet['title']} (ID: {sheet['sheet_id']})")

        # 保存信息并执行迁移
        import json
        output_file = "Output/detected_spreadsheet.json"
        os.makedirs("Output", exist_ok=True)

        sheet_info = {
            "spreadsheet_token": wiki_token,
            "title": result["title"],
            "sheets": result["sheets"]
        }

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(sheet_info, f, ensure_ascii=False, indent=2)

        print(f"\n   信息已保存到: {output_file}")
        print(f"\n   准备执行迁移...")

        # 直接调用迁移功能
        execute_migration(wiki_token)

    else:
        print(f"   [FAIL] 不是电子表格: {result.get('error', 'Unknown error')}")
        print(f"\n2. 请手动获取电子表格Token:")
        print(f"   a) 在浏览器中打开: https://u6lb91ymjl.feishu.cn/wiki/{wiki_token}")
        print(f"   b) 找到页面中的表格，点击进入")
        print(f"   c) 复制新页面的URL中的Token")
        print(f"   d) 电子表格URL格式: https://u6lb91ymjl.feishu.cn/sheets/TOKEN")

        # 让用户手动输入
        manual_token = input(f"\n   请输入电子表格Token: ").strip()
        if manual_token:
            print(f"\n   测试手动输入的Token: {manual_token}")
            manual_result = test_token_as_spreadsheet(manual_token, client)

            if manual_result["is_spreadsheet"]:
                print(f"   [OK] 验证成功!")
                execute_migration(manual_token)
            else:
                print(f"   [FAIL] Token无效: {manual_result.get('error')}")

def execute_migration(spreadsheet_token: str):
    """执行迁移"""
    print(f"\n" + "="*60)
    print("开始执行迁移")
    print("="*60)

    # 目标表格配置
    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    print(f"\n配置信息:")
    print(f"  源电子表格Token: {spreadsheet_token}")
    print(f"  目标多维表格: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

    confirm = input(f"\n确认执行迁移? (y/N): ").strip().lower()
    if confirm != 'y':
        print("迁移已取消")
        return

    # 导入并执行迁移
    from sheet_to_bitable_migrator import SheetToBitableMigrator
    from src.integrations.feishu_client import TableConfig
    from datetime import datetime

    # 获取配置
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    # 创建迁移器
    migrator = SheetToBitableMigrator(app_id, app_secret)

    # 配置目标表格
    target_config = TableConfig(
        app_token=TARGET_APP_TOKEN,
        table_id=TARGET_TABLE_ID,
        view_id=TARGET_VIEW_ID
    )

    # 执行迁移
    report = migrator.migrate_to_bitable(spreadsheet_token, target_config)

    # 保存报告
    report_path = f"Output/migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    migrator.save_report(report_path)

    print(f"\n迁移完成!")
    print(f"详细报告: {report_path}")

if __name__ == "__main__":
    main()