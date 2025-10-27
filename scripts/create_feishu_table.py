#!/usr/bin/env python3
"""
飞书简历管理表创建脚本

使用方法:
1. 确保已设置环境变量 FEISHU_APP_ID 和 FEISHU_APP_SECRET
2. 运行: python scripts/create_feishu_table.py
"""

import sys
import os
import logging
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 加载环境变量
try:
    from dotenv import load_dotenv
    load_dotenv(project_root / '.env')
except ImportError:
    print("警告: python-dotenv 未安装，将使用系统环境变量")

from src.integrations.feishu_client import create_resume_table_from_config

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/feishu_table_creation.log')
    ]
)

logger = logging.getLogger(__name__)


def main():
    """主函数"""
    print("=" * 60)
    print("飞书简历管理表创建工具")
    print("=" * 60)

    # 检查环境变量
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    if not app_id:
        print("错误: 未设置环境变量 FEISHU_APP_ID")
        print("请在 .env 文件中设置或使用命令: export FEISHU_APP_ID=your_app_id")
        return False

    if not app_secret:
        print("错误: 未设置环境变量 FEISHU_APP_SECRET")
        print("请在 .env 文件中设置或使用命令: export FEISHU_APP_SECRET=your_app_secret")
        return False

    print(f"飞书应用配置:")
    print(f"   App ID: {app_id}")
    print(f"   App Secret: {app_secret[:10]}...")
    print()

    # 检查命令行参数
    auto_confirm = "--auto" in sys.argv or "-y" in sys.argv

    if not auto_confirm:
        try:
            confirm = input("是否继续创建简历管理表? (y/N): ").strip().lower()
            if confirm not in ['y', 'yes', '是']:
                print("操作已取消")
                return False
        except EOFError:
            print("检测到非交互环境，自动确认创建")
            auto_confirm = True

    if auto_confirm:
        print("自动确认创建简历管理表")

    print("\n开始创建简历管理表...")

    try:
        # 创建表格
        result = create_resume_table_from_config()

        if result:
            print("\n简历管理表创建成功!")
            print("-" * 40)
            print(f"表格名称: 简历管理表")
            print(f"访问链接: {result['url']}")
            print(f"App Token: {result['app_token']}")
            print(f"Table ID: {result['table_id']}")
            print(f"创建字段数: {len(result.get('created_fields', []))}")

            print("\n已创建的字段:")
            for field in result.get('created_fields', []):
                print(f"   • {field}")

            print("\n重要提醒:")
            print("请将以下配置信息更新到 resume_config.yaml 文件中:")
            print(f"   app_token: \"{result['app_token']}\"")
            print(f"   table_id: \"{result['table_id']}\"")

            # 尝试自动更新配置文件
            config_file = project_root / "resume_config.yaml"
            if config_file.exists():
                try:
                    import yaml

                    with open(config_file, 'r', encoding='utf-8') as f:
                        config = yaml.safe_load(f)

                    # 更新表格配置
                    if 'table' in config:
                        config['table']['app_token'] = result['app_token']
                        config['table']['table_id'] = result['table_id']

                        with open(config_file, 'w', encoding='utf-8') as f:
                            yaml.safe_dump(config, f, default_flow_style=False, allow_unicode=True)

                        print("\n配置文件已自动更新!")
                except Exception as e:
                    print(f"\n自动更新配置文件失败: {e}")
                    print("请手动更新配置文件")

            return True

        else:
            print("\n简历管理表创建失败!")
            print("请检查日志获取详细错误信息")
            return False

    except Exception as e:
        print(f"\n创建过程中发生异常: {e}")
        logger.exception("创建简历管理表异常")
        return False


if __name__ == "__main__":
    # 确保日志目录存在
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    success = main()

    if success:
        print("\n下一步:")
        print("1. 访问创建的飞书表格确认结构正确")
        print("2. 开始使用简历处理系统上传和处理简历")
        print("3. 查看处理结果在飞书表格中的展示")
        sys.exit(0)
    else:
        sys.exit(1)