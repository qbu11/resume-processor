#!/usr/bin/env python3
"""
列出电子表格的所有工作表
"""

import os
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import lark_oapi as lark
from lark_oapi.api.sheets.v3 import *

def main():
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    client = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()

    token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print("="*60)
    print(f"获取电子表格工作表列表: {token}")
    print("="*60)

    try:
        # 方法1: 使用Query API
        print("\n方法1: 使用Query API查询工作表...")
        query_request = QuerySpreadsheetSheetRequest.builder() \
            .spreadsheet_token(token) \
            .build()

        query_response = client.sheets.v3.spreadsheet_sheet.query(query_request)

        if query_response.success():
            print("[OK] 成功!")
            if query_response.data and query_response.data.sheets:
                print(f"工作表数量: {len(query_response.data.sheets)}")
                for i, sheet in enumerate(query_response.data.sheets, 1):
                    print(f"  {i}. {sheet.title} (ID: {sheet.sheet_id})")

                # 保存第一个工作表ID并执行迁移
                first_sheet_id = query_response.data.sheets[0].sheet_id
                print(f"\n使用第一个工作表进行迁移: {first_sheet_id}")

                proceed = input("是否开始迁移? (y/N): ").strip().lower()
                if proceed == 'y':
                    execute_migration(token, first_sheet_id)
                return
        else:
            print(f"[FAIL] {query_response.msg}")

        # 方法2: 直接读取数据并推断
        print("\n方法2: 尝试读取默认范围的数据...")
        batch_request = BatchGetSpreadsheetSheetValueRequest.builder() \
            .spreadsheet_token(token) \
            .ranges(["A1:Z100"]) \
            .value_render_option("ToString") \
            .build()

        batch_response = client.sheets.v3.spreadsheet_sheet_value.batch_get(batch_request)

        if batch_response.success():
            print("[OK] 成功读取数据!")
            if batch_response.data and batch_response.data.value_ranges:
                for value_range in batch_response.data.value_ranges:
                    if value_range.values:
                        print(f"读取到 {len(value_range.values)} 行数据")
                        print(f"第一行: {value_range.values[0][:5] if len(value_range.values) > 0 else 'N/A'}")

                        # 直接使用范围进行迁移
                        proceed = input("\n是否使用此数据进行迁移? (y/N): ").strip().lower()
                        if proceed == 'y':
                            execute_migration_direct(token, batch_response.data.value_ranges)
                        return

        print("\n[INFO] 所有方法均失败")
        print("请在浏览器中打开电子表格并复制工作表ID")

    except Exception as e:
        print(f"[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()

def execute_migration(spreadsheet_token: str, sheet_id: str):
    """使用sheet_id执行迁移"""
    from sheet_to_bitable_migrator import SheetToBitableMigrator
    from src.integrations.feishu_client import TableConfig
    from datetime import datetime

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    print(f"\n开始迁移...")
    print(f"源: {spreadsheet_token} / {sheet_id}")
    print(f"目标: {TARGET_APP_TOKEN} / {TARGET_TABLE_ID}")

    migrator = SheetToBitableMigrator(app_id, app_secret)

    target_config = TableConfig(
        app_token=TARGET_APP_TOKEN,
        table_id=TARGET_TABLE_ID,
        view_id=TARGET_VIEW_ID
    )

    report = migrator.migrate_to_bitable(spreadsheet_token, target_config, sheet_id)

    report_path = f"Output/migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    migrator.save_report(report_path)

    print(f"\n迁移完成!")
    print(f"成功: {report.get('migrated_rows', 0)}")
    print(f"失败: {report.get('failed_rows', 0)}")

def execute_migration_direct(spreadsheet_token: str, value_ranges):
    """直接使用已读取的数据执行迁移"""
    from src.integrations.feishu_client import FeishuClient, FeishuConfig, TableConfig
    from datetime import datetime
    import json

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    print(f"\n开始直接迁移数据...")

    # 初始化客户端
    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    client = FeishuClient(config)

    target_config = TableConfig(
        app_token=TARGET_APP_TOKEN,
        table_id=TARGET_TABLE_ID,
        view_id=TARGET_VIEW_ID
    )

    # 获取目标表格字段
    target_fields = client.get_table_fields(target_config)
    target_field_map = {f['field_name']: f for f in target_fields}

    print(f"目标表格字段: {len(target_fields)}")

    # 解析数据
    rows = []
    for value_range in value_ranges:
        if value_range.values:
            rows.extend(value_range.values)

    if not rows or len(rows) < 2:
        print("数据不足，需要至少2行（表头+数据）")
        return

    # 第一行作为表头
    headers = [str(cell) if not isinstance(cell, dict) else str(cell.get('value', '')) for cell in rows[0]]
    print(f"\n表头: {headers[:5]}...")

    # 迁移数据
    success_count = 0
    failed_count = 0

    for i, row in enumerate(rows[1:], 1):
        try:
            record = {}
            for j, cell in enumerate(row):
                if j < len(headers):
                    header = headers[j]
                    value = cell if not isinstance(cell, dict) else cell.get('value', '')

                    # 如果字段在目标表格中存在
                    if header in target_field_map:
                        if value and value != '':
                            record[header] = str(value).strip()

            if record:
                record_id = client.create_record(target_config, record)
                if record_id:
                    success_count += 1
                    if i % 10 == 0:
                        print(f"已处理 {i} 行")
                else:
                    failed_count += 1
            else:
                failed_count += 1

        except Exception as e:
            print(f"行 {i} 失败: {str(e)}")
            failed_count += 1

    print(f"\n迁移完成!")
    print(f"成功: {success_count}")
    print(f"失败: {failed_count}")

if __name__ == "__main__":
    main()