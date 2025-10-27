#!/usr/bin/env python3
"""
尝试获取Wiki中嵌入的表格信息
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
from src.integrations.feishu_client import FeishuClient, FeishuConfig

def main():
    """尝试获取Wiki表格信息"""
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    print("="*60)
    print("尝试获取Wiki中的表格信息")
    print("="*60)

    config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    client = FeishuClient(config)

    wiki_token = "IrCrwHYkpioSSOkhCvpcVvt6n0f"

    print(f"\n正在尝试获取Wiki信息...")
    print(f"Wiki Token: {wiki_token}")

    try:
        # 尝试使用Wiki API
        wiki_content = client.get_wiki_content(wiki_token)

        if wiki_content:
            print("\n[成功] 获取到Wiki内容!")

            # 尝试从内容中提取表格信息
            # 这里需要根据实际返回的数据结构调整
            print("\nWiki内容结构:")
            print(f"类型: {type(wiki_content)}")

            # 如果是字典，显示键
            if isinstance(wiki_content, dict):
                print(f"键: {list(wiki_content.keys())}")

                # 查找可能包含表格信息的字段
                for key, value in wiki_content.items():
                    if 'token' in str(key).lower() or 'table' in str(key).lower() or 'bitable' in str(key).lower():
                        print(f"可能的表格信息 - {key}: {value}")

        else:
            print("\n[失败] 无法获取Wiki内容")
            print("\n可能的原因:")
            print("1. Wiki Token不正确")
            print("2. 应用权限不足")
            print("3. Wiki文档不存在")

    except Exception as e:
        print(f"\n[错误] {str(e)}")

    print("\n" + "="*60)
    print("如果上述方法无法获取信息，请手动提供源表格URL")
    print("="*60)

if __name__ == "__main__":
    main()