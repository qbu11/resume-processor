#!/usr/bin/env python3
"""
测试飞书连接并获取表格结构
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
from src.integrations.feishu_client import (
    FeishuClient,
    FeishuConfig,
    TableConfig
)

def main():
    """主函数"""
    # 加载环境变量
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    print("="*60)
    print("飞书连接测试")
    print("="*60)

    # 初始化客户端
    print(f"\n1. 初始化飞书客户端")
    print(f"   APP_ID: {app_id}")
    print(f"   APP_SECRET: {'*' * len(app_secret) if app_secret else 'None'}")

    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    client = FeishuClient(config)

    # 测试连接
    print(f"\n2. 测试API连接")
    if client.test_connection():
        print("   [OK] 连接成功!")
    else:
        print("   [FAIL] 连接失败!")
        sys.exit(1)

    # 获取目标表格结构
    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    print(f"\n3. 获取目标表格结构")
    print(f"   App Token: {TARGET_APP_TOKEN}")
    print(f"   Table ID: {TARGET_TABLE_ID}")
    print(f"   View ID: {TARGET_VIEW_ID}")

    table_config = TableConfig(
        app_token=TARGET_APP_TOKEN,
        table_id=TARGET_TABLE_ID,
        view_id=TARGET_VIEW_ID
    )

    # 获取字段
    fields = client.get_table_fields(table_config)

    if fields:
        print(f"\n   [OK] 成功获取 {len(fields)} 个字段:")
        for i, field in enumerate(fields, 1):
            print(f"\n   字段 {i}:")
            print(f"     - 名称: {field['field_name']}")
            print(f"     - ID: {field['field_id']}")
            print(f"     - 类型: {field['type']}")
            if field.get('description'):
                print(f"     - 描述: {field['description']}")
    else:
        print("   [FAIL] 未获取到字段")

    # 获取现有记录
    print(f"\n4. 获取表格现有记录")
    records = client.get_table_records(table_config, page_size=10)

    print(f"   当前记录数: {len(records)}")

    if records:
        print(f"\n   前 {min(3, len(records))} 条记录示例:")
        for i, record in enumerate(records[:3], 1):
            print(f"\n   记录 {i}:")
            print(f"     - Record ID: {record['record_id']}")
            print(f"     - 字段数: {len(record.get('fields', {}))}")

            # 显示部分字段
            fields_data = record.get('fields', {})
            for key, value in list(fields_data.items())[:5]:
                # 截断长值
                value_str = str(value)
                if len(value_str) > 50:
                    value_str = value_str[:47] + "..."
                print(f"       {key}: {value_str}")

    print("\n" + "="*60)
    print("测试完成!")
    print("="*60)


if __name__ == "__main__":
    main()
