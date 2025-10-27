#!/usr/bin/env python3
"""
通过飞书API获取Wiki文档中嵌入的多维表格信息
"""

import os
import sys
import json
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import lark_oapi as lark
from lark_oapi.api.wiki.v2 import *
from lark_oapi.api.bitable.v1 import ListAppTableRequest
from lark_oapi.api.docx.v1 import GetDocumentRequest

def main():
    """主函数"""
    # 加载环境变量
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    print("="*60)
    print("获取Wiki嵌入的多维表格信息")
    print("="*60)

    # 初始化客户端
    print(f"\n1. 初始化飞书客户端")
    client = lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .log_level(lark.LogLevel.INFO) \
        .build()

    # Wiki Token
    WIKI_TOKEN = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print(f"\n2. 获取Wiki节点信息")
    print(f"   Wiki Token: {WIKI_TOKEN}")

    try:
        # 方法1：尝试获取Wiki空间节点
        print(f"\n   方法1：尝试作为Wiki节点获取...")
        request = GetNodeSpaceRequest.builder() \
            .token(WIKI_TOKEN) \
            .build()

        response = client.wiki.v2.space.get_node(request)

        if response.success() and response.data:
            node = response.data.node
            print(f"   [OK] 成功获取Wiki节点信息")
            print(f"\n3. Wiki节点详情:")
            print(f"   - 节点Token: {node.node_token}")
            print(f"   - 对象Token: {node.obj_token}")
            print(f"   - 对象类型: {node.obj_type}")
            print(f"   - 标题: {node.title}")

            process_wiki_node(client, node, WIKI_TOKEN)
            return

        print(f"   [INFO] 方法1失败，尝试其他方法...")

        # 方法2：尝试直接作为多维表格访问
        print(f"\n   方法2：尝试作为多维表格访问...")
        from lark_oapi.api.bitable.v1 import GetAppRequest

        bitable_request = GetAppRequest.builder() \
            .app_token(WIKI_TOKEN) \
            .build()

        bitable_response = client.bitable.v1.app.get(bitable_request)

        if bitable_response.success() and bitable_response.data:
            print(f"   [OK] 这是一个多维表格!")
            app = bitable_response.data.app
            print(f"\n3. 多维表格详情:")
            print(f"   - App Token: {app.app_token}")
            print(f"   - 名称: {app.name}")

            process_bitable(client, app.app_token, app.name)
            return

        print(f"   [INFO] 方法2失败")

        # 如果都失败了
        print(f"\n   [FAIL] 无法识别此Token的类型")
        print(f"   请检查:")
        print(f"   1. Token是否正确")
        print(f"   2. 应用是否有访问权限")
        print(f"   3. 文档是否已被删除")

    except Exception as e:
        print(f"\n[ERROR] 发生异常: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def process_wiki_node(client, node, wiki_token):
    """处理Wiki节点"""
            print(f"\n   [INFO] 这是一个多维表格!")
            print(f"\n   多维表格信息:")
            print(f"   - App Token: {node.obj_token}")
            print(f"\n   您可以使用这个app_token来访问表格数据")

            # 保存信息
            table_info = {
                "type": "bitable",
                "app_token": node.obj_token,
                "node_token": node.node_token,
                "title": node.title,
                "wiki_url": f"https://u6lb91ymjl.feishu.cn/wiki/{WIKI_TOKEN}",
                "bitable_url": f"https://u6lb91ymjl.feishu.cn/base/{node.obj_token}"
            }

            output_file = "Output/wiki_bitable_info.json"
            os.makedirs("Output", exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(table_info, f, ensure_ascii=False, indent=2)

            print(f"\n   表格信息已保存到: {output_file}")

            # 尝试获取表格列表
            print(f"\n4. 获取多维表格中的数据表列表...")

            tables_request = ListAppTableRequest.builder() \
                .app_token(node.obj_token) \
                .build()

            tables_response = client.bitable.v1.app_table.list(tables_request)

            if tables_response.success() and tables_response.data:
                print(f"   [OK] 找到 {len(tables_response.data.items)} 个数据表:")
                for i, table in enumerate(tables_response.data.items, 1):
                    print(f"\n   表 {i}:")
                    print(f"     - 名称: {table.name}")
                    print(f"     - Table ID: {table.table_id}")

                    # 保存第一个表的信息
                    if i == 1:
                        table_info["default_table_id"] = table.table_id
                        table_info["default_table_name"] = table.name

                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(table_info, f, ensure_ascii=False, indent=2)

                        print(f"\n   完整的表格URL:")
                        print(f"   {table_info['bitable_url']}?table={table.table_id}")

        elif node.obj_type == "wiki":
            print(f"\n   [INFO] 这是一个Wiki文档")
            print(f"   需要进一步解析文档内容来查找嵌入的表格")

            # 尝试获取文档内容
            print(f"\n4. 尝试获取文档内容...")

            # 注意：这里需要使用docx API来获取文档内容
            doc_request = GetDocumentRequest.builder() \
                .document_id(node.obj_token) \
                .build()

            doc_response = client.docx.v1.document.get(doc_request)

            if doc_response.success():
                print(f"   [OK] 成功获取文档内容")
                # 保存文档信息
                output_file = "Output/wiki_document_info.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump({
                        "type": "document",
                        "obj_token": node.obj_token,
                        "title": node.title
                    }, f, ensure_ascii=False, indent=2)
            else:
                print(f"   [FAIL] 获取文档内容失败: {doc_response.msg}")

        else:
            print(f"\n   [INFO] 对象类型: {node.obj_type}")
            print(f"   不确定如何处理此类型，请检查飞书文档")

    except Exception as e:
        print(f"\n[ERROR] 发生异常: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    print("\n" + "="*60)
    print("完成!")
    print("="*60)


if __name__ == "__main__":
    main()
