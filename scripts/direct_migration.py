#!/usr/bin/env python3
"""
直接数据迁移 - 基于之前的成功读取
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

def main():
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    # 使用已知成功的方法
    token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"

    print("直接迁移数据...")
    print(f"源: {token}")
    print(f"目标: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

    # 初始化客户端
    lark_client = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()
    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    feishu_client = FeishuClient(config)

    try:
        # 使用和之前成功的脚本相同的方法
        print("\n1. 读取数据...")
        batch_request = BatchGetSpreadsheetSheetValueRequest.builder() \
            .spreadsheet_token(token) \
            .ranges(["A1:Z100"]) \
            .value_render_option("ToString") \
            .build()

        batch_response = lark_client.sheets.v3.spreadsheet_sheet_value.batch_get(batch_request)

        if not batch_response.success():
            print(f"读取失败: {batch_response.msg}")
            return

        print("读取成功!")

        # 获取数据
        rows = []
        if batch_response.data and batch_response.data.value_ranges:
            for value_range in batch_response.data.value_ranges:
                if value_range.values:
                    rows.extend(value_range.values)

        print(f"获取到 {len(rows)} 行数据")

        if len(rows) < 2:
            print("数据不足")
            return

        # 显示前几行数据样本
        print(f"\n数据样本:")
        for i, row in enumerate(rows[:3]):
            print(f"行 {i+1}: {row[:5] if len(row) > 5 else row}")

        # 2. 获取目标表格字段
        print(f"\n2. 获取目标表格字段...")
        target_config = TableConfig(app_token=TARGET_APP_TOKEN, table_id=TARGET_TABLE_ID)
        target_fields = feishu_client.get_table_fields(target_config)
        target_field_map = {f['field_name']: f for f in target_fields}

        print(f"目标字段: {list(target_field_map.keys())[:5]}...")

        # 3. 解析表头
        print(f"\n3. 解析表头...")
        headers = []
        for cell in rows[0]:
            if isinstance(cell, dict):
                headers.append(str(cell.get('value', '')))
            else:
                headers.append(str(cell))

        print(f"表头: {headers}")

        # 4. 建立映射
        print(f"\n4. 建立字段映射...")
        valid_mappings = {}
        for h in headers:
            if h and h in target_field_map:
                valid_mappings[h] = target_field_map[h]
                print(f"  ✓ {h}")
            elif h:
                print(f"  ✗ {h} (目标表中不存在)")

        print(f"有效映射: {len(valid_mappings)} 个")

        if len(valid_mappings) == 0:
            print("没有匹配的字段，无法迁移")
            return

        # 5. 执行迁移
        print(f"\n5. 开始迁移数据...")
        success = 0
        failed = 0

        for i, row in enumerate(rows[1:], 1):
            try:
                record = {}
                for j, cell in enumerate(row):
                    if j < len(headers):
                        header = headers[j]
                        if header in valid_mappings:
                            # 提取值
                            if isinstance(cell, dict):
                                value = cell.get('value', '')
                            else:
                                value = str(cell) if cell is not None else ''

                            # 清理和验证值
                            if value and str(value).strip():
                                cleaned_value = str(value).strip()
                                if cleaned_value:
                                    record[header] = cleaned_value

                # 创建记录
                if record:
                    record_id = feishu_client.create_record(target_config, record)
                    if record_id:
                        success += 1
                        if i % 5 == 0:
                            print(f"  进度: {i}/{len(rows)-1}, 成功: {success}")
                    else:
                        failed += 1
                        print(f"  行 {i} 创建失败")
                else:
                    failed += 1

            except Exception as e:
                failed += 1
                print(f"  行 {i} 异常: {str(e)}")

        # 6. 结果报告
        print(f"\n" + "="*50)
        print("迁移完成!")
        print("="*50)
        print(f"总行数: {len(rows)-1}")
        print(f"成功迁移: {success}")
        print(f"失败记录: {failed}")
        print(f"成功率: {success/(len(rows)-1)*100:.1f}%" if len(rows) > 1 else "0%")

        # 验证最终结果
        print(f"\n最终验证...")
        final_records = feishu_client.get_table_records(target_config, page_size=20)
        print(f"目标表格当前总记录数: {len(final_records)}")

        if len(final_records) > 0:
            print(f"最新记录示例:")
            latest = final_records[0]
            for k, v in list(latest.get('fields', {}).items())[:3]:
                print(f"  {k}: {v}")

    except Exception as e:
        print(f"迁移失败: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()