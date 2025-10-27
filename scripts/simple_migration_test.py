#!/usr/bin/env python3
"""
简化的电子表格检测工具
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

def main():
    """主函数"""
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    client = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()

    print("="*60)
    print("电子表格Token检测")
    print("="*60)

    token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    try:
        print(f"\n测试Token: {token}")

        request = GetSpreadsheetRequest.builder().spreadsheet_token(token).build()
        response = client.sheets.v3.spreadsheet.get(request)

        print(f"Response success: {response.success()}")
        print(f"Response code: {response.code}")
        print(f"Response message: {response.msg}")

        if response.success() and response.data:
            print(f"[OK] 这是一个有效的电子表格!")

            spreadsheet = response.data.spreadsheet
            print(f"标题: {spreadsheet.title}")

            # 检查sheets属性
            if hasattr(spreadsheet, 'sheets') and spreadsheet.sheets:
                print(f"工作表数量: {len(spreadsheet.sheets)}")
                for i, sheet in enumerate(spreadsheet.sheets, 1):
                    print(f"  {i}. {sheet.title} (ID: {sheet.sheet_id})")

                # 准备执行迁移
                print(f"\n准备执行迁移...")
                proceed = input("是否立即执行迁移? (y/N): ").strip().lower()
                if proceed == 'y':
                    execute_migration(token, spreadsheet.sheets[0].sheet_id)
            else:
                print("Warning: 无法获取工作表信息")
                # 仍然尝试迁移
                proceed = input("是否尝试迁移? (y/N): ").strip().lower()
                if proceed == 'y':
                    execute_migration(token, None)
        else:
            print(f"[FAIL] 不是有效的电子表格")
            if response.msg:
                print(f"错误: {response.msg}")

    except Exception as e:
        print(f"[ERROR] 异常: {str(e)}")
        import traceback
        traceback.print_exc()

def execute_migration(spreadsheet_token: str, sheet_id: str = None):
    """执行迁移"""
    print(f"\n开始迁移电子表格...")

    # 使用简化的迁移脚本
    from sheet_to_bitable_migrator import SheetToBitableMigrator
    from src.integrations.feishu_client import TableConfig
    from datetime import datetime

    # 获取配置
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    # 目标表格配置
    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    try:
        # 创建迁移器
        migrator = SheetToBitableMigrator(app_id, app_secret)

        # 配置目标表格
        target_config = TableConfig(
            app_token=TARGET_APP_TOKEN,
            table_id=TARGET_TABLE_ID,
            view_id=TARGET_VIEW_ID
        )

        # 执行迁移
        print(f"源: {spreadsheet_token}")
        print(f"目标: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

        report = migrator.migrate_to_bitable(spreadsheet_token, target_config, sheet_id)

        # 保存报告
        report_path = f"Output/migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        migrator.save_report(report_path)

        print(f"\n迁移完成!")
        print(f"成功: {report.get('migrated_rows', 0)} 条")
        print(f"失败: {report.get('failed_rows', 0)} 条")
        print(f"报告: {report_path}")

    except Exception as e:
        print(f"迁移失败: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()