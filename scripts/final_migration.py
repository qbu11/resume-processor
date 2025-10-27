#!/usr/bin/env python3
"""
快速迁移脚本 - 使用已知的工作表ID
"""

import os
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import lark_oapi as lark
from lark_oapi.api.sheets.v3 import *
from src.integrations.feishu_client import FeishuClient, FeishuConfig, TableConfig
from datetime import datetime

def main():
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    # 已知信息
    SPREADSHEET_TOKEN = "IrCrwHYkpioSSOkhCvpcVvt6n0f"
    SHEET_ID = "ppyDFs"
    SHEET_NAME = "Sheet3"

    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    print("="*60)
    print("快速迁移：电子表格 → 多维表格")
    print("="*60)
    print(f"源电子表格: 微信 收费")
    print(f"源工作表: {SHEET_NAME} ({SHEET_ID})")
    print(f"目标多维表格: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

    # 初始化客户端
    lark_client = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()
    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    feishu_client = FeishuClient(config)

    try:
        # 1. 读取电子表格数据
        print(f"\n步骤1: 读取电子表格数据...")
        batch_request = BatchGetSpreadsheetSheetValueRequest.builder() \
            .spreadsheet_token(SPREADSHEET_TOKEN) \
            .ranges([f"{SHEET_ID}!A1:Z1000"]) \
            .value_render_option("ToString") \
            .build()

        batch_response = lark_client.sheets.v3.spreadsheet_sheet_value.batch_get(batch_request)

        if not batch_response.success():
            print(f"读取失败: {batch_response.msg}")
            return

        # 解析数据
        rows = []
        for value_range in batch_response.data.value_ranges:
            if value_range.values:
                rows.extend(value_range.values)

        print(f"读取到 {len(rows)} 行数据")

        if len(rows) < 2:
            print("数据不足，需要至少2行（表头+数据）")
            return

        # 2. 解析表头和数据
        print(f"\n步骤2: 解析数据结构...")
        headers = []
        for cell in rows[0]:
            if isinstance(cell, dict):
                headers.append(str(cell.get('value', '')))
            else:
                headers.append(str(cell))

        print(f"表头: {headers}")

        # 3. 获取目标表格字段
        print(f"\n步骤3: 获取目标表格字段...")
        target_config = TableConfig(
            app_token=TARGET_APP_TOKEN,
            table_id=TARGET_TABLE_ID,
            view_id=TARGET_VIEW_ID
        )

        target_fields = feishu_client.get_table_fields(target_config)
        target_field_map = {f['field_name']: f for f in target_fields}

        print(f"目标表格有 {len(target_fields)} 个字段")

        # 4. 建立字段映射
        print(f"\n步骤4: 建立字段映射...")
        field_mapping = {}
        for header in headers:
            if header in target_field_map:
                field_mapping[header] = target_field_map[header]
                print(f"  ✓ {header}")
            else:
                print(f"  ✗ {header} (目标表格中不存在)")

        print(f"成功映射 {len(field_mapping)} 个字段")

        # 5. 迁移数据
        print(f"\n步骤5: 迁移数据...")
        success_count = 0
        failed_count = 0

        for i, row in enumerate(rows[1:], 1):
            try:
                record = {}
                for j, cell in enumerate(row):
                    if j < len(headers):
                        header = headers[j]
                        if header in field_mapping:
                            if isinstance(cell, dict):
                                value = cell.get('value', '')
                            else:
                                value = cell

                            if value and str(value).strip():
                                target_field = field_mapping[header]
                                target_type = target_field.get('type', 1)

                                # 根据字段类型转换数据
                                if target_type == 1:  # 文本
                                    record[header] = str(value).strip()
                                elif target_type == 2:  # 数字
                                    try:
                                        record[header] = float(value)
                                    except:
                                        record[header] = 0
                                elif target_type == 17:  # 附件
                                    record[header] = value
                                else:
                                    record[header] = str(value).strip()

                if record:
                    record_id = feishu_client.create_record(target_config, record)
                    if record_id:
                        success_count += 1
                        if i % 10 == 0:
                            print(f"  已处理 {i}/{len(rows)-1} 行")
                    else:
                        failed_count += 1
                        print(f"  行 {i} 创建失败")
                else:
                    failed_count += 1

            except Exception as e:
                failed_count += 1
                print(f"  行 {i} 异常: {str(e)}")

        # 6. 输出结果
        print(f"\n" + "="*60)
        print("迁移完成!")
        print("="*60)
        print(f"总行数: {len(rows)-1}")
        print(f"成功: {success_count}")
        print(f"失败: {failed_count}")

        # 保存报告
        report = {
            "start_time": datetime.now().isoformat(),
            "source": {
                "spreadsheet_token": SPREADSHEET_TOKEN,
                "sheet_id": SHEET_ID,
                "sheet_name": SHEET_NAME,
                "total_rows": len(rows)-1
            },
            "target": {
                "app_token": TARGET_APP_TOKEN,
                "table_id": TARGET_TABLE_ID
            },
            "result": {
                "success_count": success_count,
                "failed_count": failed_count,
                "field_mappings": len(field_mapping)
            }
        }

        report_path = f"Output/final_migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        os.makedirs("Output", exist_ok=True)
        import json
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        print(f"\n详细报告已保存到: {report_path}")

    except Exception as e:
        print(f"迁移失败: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()