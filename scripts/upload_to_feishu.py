#!/usr/bin/env python3
"""
简历数据上传到飞书表格脚本

使用方法:
python scripts/upload_to_feishu.py [简历数据文件路径]
"""

import sys
import json
import os
from pathlib import Path
from datetime import datetime

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 加载环境变量
try:
    from dotenv import load_dotenv
    load_dotenv(project_root / '.env')
except ImportError:
    print("警告: python-dotenv 未安装，将使用系统环境变量")

from src.integrations.feishu_client import (
    FeishuClient, FeishuConfig, TableConfig, ResumeFeishuIntegration
)
from src.models.resume_schema import ResumeData
import yaml

def load_config():
    """加载配置文件"""
    config_file = project_root / "resume_config.yaml"

    if not config_file.exists():
        raise FileNotFoundError("配置文件 resume_config.yaml 不存在")

    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    return config

def create_feishu_client(config):
    """创建飞书客户端"""
    app_id = os.getenv("FEISHU_APP_ID") or config['feishu']['app_id']
    app_secret = os.getenv("FEISHU_APP_SECRET") or config['feishu']['app_secret']

    if not app_id or not app_secret:
        raise ValueError("未设置飞书应用配置")

    feishu_config = FeishuConfig(app_id=app_id, app_secret=app_secret)
    return feishu_config

def upload_resume_data(resume_data_file: str):
    """上传简历数据到飞书表格

    Args:
        resume_data_file: 简历数据JSON文件路径
    """
    print("=" * 60)
    print("简历数据上传到飞书表格")
    print("=" * 60)

    try:
        # 1. 加载配置
        print("加载配置...")
        config = load_config()

        # 2. 创建飞书客户端
        print("创建飞书客户端...")
        client = FeishuClient(create_feishu_client(config))

        # 3. 创建表格配置
        table_config = TableConfig(
            app_token=config['table']['app_token'],
            table_id=config['table']['table_id']
        )

        print(f"表格配置: {table_config.app_token[:20]}...")

        # 4. 读取简历数据
        print(f"读取简历数据: {resume_data_file}")

        resume_data_path = Path(resume_data_file)
        if not resume_data_path.exists():
            raise FileNotFoundError(f"简历数据文件不存在: {resume_data_file}")

        with open(resume_data_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # 5. 创建ResumeData对象
        resume_data = ResumeData(**data)
        print(f"简历数据加载成功:")
        print(f"   姓名: {resume_data.姓名 or '未识别'}")
        print(f"   手机: {resume_data.手机号 or '未识别'}")
        print(f"   邮箱: {resume_data.电子邮箱 or '未识别'}")
        print(f"   完整性: {resume_data.get_completion_score():.1%}")

        # 6. 创建飞书集成对象并上传
        print("\n开始上传到飞书表格...")
        integration = ResumeFeishuIntegration(client, table_config)

        # 上传数据（作为列表传入）
        upload_result = integration.upload_resume_data([resume_data])

        # 7. 显示结果
        print("\n上传结果:")
        print(f"   总计: {upload_result['total']} 条")
        print(f"   创建: {upload_result['created']} 条")
        print(f"   更新: {upload_result['updated']} 条")
        print(f"   失败: {upload_result['failed']} 条")

        if upload_result['errors']:
            print("\n错误信息:")
            for error in upload_result['errors']:
                print(f"   - {error}")

        if upload_result['created'] > 0 or upload_result['updated'] > 0:
            print(f"\n数据已成功同步到飞书表格!")
            print(f"访问链接: https://u6lb91ymjl.feishu.cn/base/HelybKMeoaQB3csDXk4cfQAAnSb")
            return True
        else:
            print(f"\n数据上传未成功")
            return False

    except Exception as e:
        print(f"\n上传失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def upload_batch_results(output_dir: str):
    """批量上传处理结果中的所有简历数据

    Args:
        output_dir: 输出目录路径
    """
    output_path = Path(output_dir)

    if not output_path.exists():
        raise FileNotFoundError(f"输出目录不存在: {output_dir}")

    # 查找所有 *_extracted.json 文件
    json_files = list(output_path.glob("*_extracted.json"))

    if not json_files:
        print("没有找到提取的简历数据文件")
        return False

    print(f"找到 {len(json_files)} 个简历数据文件")

    success_count = 0
    for json_file in json_files:
        print(f"\n处理: {json_file.name}")
        if upload_resume_data(str(json_file)):
            success_count += 1

    print(f"\n批量上传完成: {success_count}/{len(json_files)} 成功")
    return success_count == len(json_files)

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="上传简历数据到飞书表格")
    parser.add_argument("file_or_dir", nargs="?",
                       help="简历数据JSON文件路径或输出目录路径")
    parser.add_argument("--batch", "-b", action="store_true",
                       help="批量上传模式，处理目录下所有简历文件")

    args = parser.parse_args()

    if not args.file_or_dir:
        # 默认使用 Output 目录
        args.file_or_dir = "Output"
        args.batch = True

    try:
        if args.batch:
            success = upload_batch_results(args.file_or_dir)
        else:
            success = upload_resume_data(args.file_or_dir)

        sys.exit(0 if success else 1)

    except Exception as e:
        print(f"执行失败: {str(e)}")
        sys.exit(1)