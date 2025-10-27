#!/usr/bin/env python3
"""
最简化迁移脚本
"""

import os
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import lark_oapi as lark
from src.integrations.feishu_client import FeishuClient, FeishuConfig, TableConfig
from datetime import datetime

def main():
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    print("="*60)
    print("最终迁移执行")
    print("="*60)

    # 初始化客户端
    lark_client = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()
    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    feishu_client = FeishuClient(config)

    # 已知信息
    SPREADSHEET_TOKEN = "IrCrwHYkpioSSOkhCvpcVvt6n0f"
    SHEET_ID = "ppyDFs"

    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"

    print(f"源: {SPREADSHEET_TOKEN}/{SHEET_ID}")
    print(f"目标: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

    try:
        # 1. 读取数据
        print(f"\n1. 读取电子表格数据...")

        from lark_oapi.api.sheets.v3 import BatchGetSpreadsheetSheetValueRequest

        request = BatchGetSpreadsheetSheetValueRequest.builder() \
            .spreadsheet_token(SPREADSHEET_TOKEN) \
            .ranges([f"{SHEET_ID}!A1:Z500"]) \
            .value_render_option("ToString") \
            .build()

        response = lark_client.sheets.v3.spreadsheet_sheet_value.batch_get(request)

        if not response.success():
            print(f"读取失败: {response.msg}")
            return

        # 解析数据
        all_rows = []
        if response.data and response.data.value_ranges:
            for value_range in response.data.value_ranges:
                if value_range.values:
                    all_rows.extend(value_range.values)

        print(f"读取到 {len(all_rows)} 行")

        if len(all_rows) < 2:
            print("数据不足")
            return

        # 2. 获取目标表格字段
        print(f"\n2. 获取目标表格字段...")
        target_config = TableConfig(app_token=TARGET_APP_TOKEN, table_id=TARGET_TABLE_ID)
        target_fields = feishu_client.get_table_fields(target_config)
        target_field_map = {f['field_name']: f for f in target_fields}

        print(f"目标字段: {list(target_field_map.keys())[:5]}...")

        # 3. 解析表头
        headers = []
        for cell in all_rows[0]:
            if isinstance(cell, dict):
                headers.append(str(cell.get('value', '')))
            else:
                headers.append(str(cell))

        print(f"源表头: {headers}")

        # 4. 映射字段
        mapping = {}
        for h in headers:
            if h in target_field_map:
                mapping[h] = target_field_map[h]
                print(f"  ✓ {h}")

        print(f"映射了 {len(mapping)} 个字段")

        # 5. 迁移数据
        print(f"\n3. 开始迁移...")
        success = 0
        failed = 0

        for i, row in enumerate(all_rows[1:], 1):
            try:
                record = {}
                for j, cell in enumerate(row):
                    if j < len(headers):
                        h = headers[j]
                        if h in mapping:
                            val = cell.get('value', '') if isinstance(cell, dict) else str(cell)
                            if val and val.strip():
                                record[h] = val.strip()

                if record:
                    record_id = feishu_client.create_record(target_config, record)
                    if record_id:
                        success += 1
                        if i % 5 == 0:
                            print(f"  处理了 {i} 行，成功 {success}")
                    else:
                        failed += 1
                else:
                    failed += 1

            except Exception as e:
                failed += 1
                print(f"  行 {i} 错误: {str(e)}")

        print(f"\n完成!")
        print(f"成功: {success}")
        print(f"失败: {failed}")

        # 验证结果
        print(f"\n4. 验证结果...")
        final_records = feishu_client.get_table_records(target_config, page_size=10)
        print(f"目标表格现有记录: {len(final_records)}")

    except Exception as e:
        print(f"错误: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()