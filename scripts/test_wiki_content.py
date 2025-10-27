#!/usr/bin/env python3
"""
测试获取Wiki文档内容和表格数据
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
    FeishuConfig
)

def main():
    """主函数"""
    # 加载环境变量
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    print("="*60)
    print("Wiki文档内容提取测试")
    print("="*60)

    # 初始化客户端
    print(f"\n1. 初始化飞书客户端")
    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    client = FeishuClient(config)

    # Wiki Token
    WIKI_TOKEN = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print(f"\n2. 获取Wiki文档信息")
    print(f"   Wiki Token: {WIKI_TOKEN}")

    wiki_content = client.get_wiki_content(WIKI_TOKEN)

    if wiki_content:
        print(f"\n   [OK] 成功获取Wiki内容")
        print(f"\n   Wiki内容结构:")

        # 保存到文件以便检查
        output_file = "Output/wiki_content.json"
        os.makedirs("Output", exist_ok=True)

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(wiki_content, f, ensure_ascii=False, indent=2, default=str)

        print(f"   Wiki内容已保存到: {output_file}")

        # 尝试提取关键信息
        if hasattr(wiki_content, 'node'):
            node = wiki_content.node
            print(f"\n   节点信息:")
            print(f"     - 类型: {getattr(node, 'obj_type', 'N/A')}")
            print(f"     - 标题: {getattr(node, 'title', 'N/A')}")
            print(f"     - 创建时间: {getattr(node, 'obj_create_time', 'N/A')}")

            # 检查是否有嵌入的表格
            if hasattr(node, 'obj_token'):
                obj_token = node.obj_token
                print(f"     - 对象Token: {obj_token}")

                # 如果对象类型是bitable，则可以获取表格数据
                if getattr(node, 'obj_type', '') == 'bitable':
                    print(f"\n   [INFO] Wiki文档包含多维表格!")
                    print(f"   可以使用表格API获取数据")
    else:
        print("   [FAIL] 未能获取Wiki内容")
        print("\n   [INFO] 可能的原因:")
        print("   1. Wiki Token 错误")
        print("   2. 应用没有Wiki访问权限")
        print("   3. Wiki文档不存在或已删除")

    print("\n" + "="*60)
    print("测试完成!")
    print("="*60)


if __name__ == "__main__":
    main()
