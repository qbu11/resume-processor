#!/usr/bin/env python3
"""
简化版：直接尝试将Wiki Token作为多维表格App Token访问
"""

import os
import sys
import json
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
    print("直接尝试访问Wiki Token作为多维表格")
    print("="*60)

    # 初始化客户端
    print(f"\n1. 初始化飞书客户端")
    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    client = FeishuClient(config)

    # Wiki Token - 尝试作为App Token使用
    WIKI_TOKEN = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print(f"\n2. 尝试将Wiki Token作为App Token访问")
    print(f"   Token: {WIKI_TOKEN}")

    # 创建表格配置
    table_config = TableConfig(app_token=WIKI_TOKEN, table_id="")

    try:
        # 方法1：获取多维表格信息
        print(f"\n   步骤1：获取多维表格的数据表列表...")

        # 使用我们现有的客户端尝试获取表格列表
        import lark_oapi as lark
        from lark_oapi.api.bitable.v1 import ListAppTableRequest

        request = ListAppTableRequest.builder() \
            .app_token(WIKI_TOKEN) \
            .build()

        response = client.client.bitable.v1.app_table.list(request)

        if response.success() and response.data and response.data.items:
            print(f"   [OK] 成功！这确实是一个多维表格")
            print(f"   找到 {len(response.data.items)} 个数据表:")

            tables_info = []
            for i, table in enumerate(response.data.items, 1):
                print(f"\n   表 {i}:")
                print(f"     - 名称: {table.name}")
                print(f"     - Table ID: {table.table_id}")

                table_info = {
                    "name": table.name,
                    "table_id": table.table_id,
                    "app_token": WIKI_TOKEN
                }
                tables_info.append(table_info)

                # 获取第一个表的字段和数据样例
                if i == 1:
                    print(f"\n   步骤2：获取表 '{table.name}' 的详细信息...")

                    table_config.table_id = table.table_id

                    # 获取字段
                    fields = client.get_table_fields(table_config)
                    print(f"     字段数: {len(fields)}")

                    if fields:
                        print(f"     前5个字段:")
                        for j, field in enumerate(fields[:5], 1):
                            print(f"       {j}. {field['field_name']} (类型: {field['type']})")

                    # 获取数据样例
                    records = client.get_table_records(table_config, page_size=5)
                    print(f"     记录数样例: {len(records)}")

                    table_info["fields"] = fields
                    table_info["sample_records_count"] = len(records)

            # 保存信息
            output_info = {
                "wiki_token": WIKI_TOKEN,
                "app_token": WIKI_TOKEN,
                "wiki_url": f"https://u6lb91ymjl.feishu.cn/wiki/{WIKI_TOKEN}",
                "bitable_url": f"https://u6lb91ymjl.feishu.cn/base/{WIKI_TOKEN}",
                "tables": tables_info,
                "default_table": tables_info[0] if tables_info else None
            }

            output_file = "Output/source_bitable_info.json"
            os.makedirs("Output", exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(output_info, f, ensure_ascii=False, indent=2)

            print(f"\n源表格信息已保存到: {output_file}")

            if tables_info:
                default_table = tables_info[0]
                print(f"\n默认使用第一个表进行迁移:")
                print(f"  源表格URL: {output_info['bitable_url']}?table={default_table['table_id']}")
                print(f"  App Token: {WIKI_TOKEN}")
                print(f"  Table ID: {default_table['table_id']}")

                # 现在可以执行迁移了！
                print(f"\n准备执行迁移...")
                proceed = input("是否立即执行迁移? (y/N): ").strip().lower()

                if proceed == 'y':
                    execute_migration(client, WIKI_TOKEN, default_table['table_id'])

        else:
            print(f"   [FAIL] 无法访问，可能的原因:")
            print(f"   - Token不是多维表格App Token")
            print(f"   - 应用没有权限")
            print(f"   - Token已过期或无效")

            if response.code:
                print(f"   错误码: {response.code}")
                print(f"   错误信息: {response.msg}")

    except Exception as e:
        print(f"\n[ERROR] 发生异常: {str(e)}")
        import traceback
        traceback.print_exc()

    print("\n" + "="*60)
    print("完成!")
    print("="*60)


def execute_migration(client, source_app_token, source_table_id):
    """执行迁移"""
    print(f"\n执行数据迁移...")

    # 目标表格配置
    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    # 导入迁移器
    sys.path.append(str(Path(__file__).parent))
    from flexible_table_migrator import FlexibleTableMigrator

    # 从环境变量获取配置
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    # 创建迁移器
    migrator = FlexibleTableMigrator(app_id, app_secret)

    # 创建表格配置
    source_config = TableConfig(
        app_token=source_app_token,
        table_id=source_table_id
    )

    target_config = TableConfig(
        app_token=TARGET_APP_TOKEN,
        table_id=TARGET_TABLE_ID,
        view_id=TARGET_VIEW_ID
    )

    # 执行迁移
    print(f"\n开始迁移:")
    print(f"  源: {source_app_token}/{source_table_id}")
    print(f"  目标: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

    report = migrator.migrate_data(source_config, target_config, batch_size=20)

    # 保存报告
    from datetime import datetime
    report_path = f"Output/migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    migrator.save_report(report_path)

    print(f"\n迁移完成!")
    print(f"成功: {report['migrated_rows']} 条")
    print(f"失败: {report['failed_rows']} 条")


if __name__ == "__main__":
    main()