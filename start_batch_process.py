#!/usr/bin/env python3
"""
飞书电子表格简历处理 - 快速启动脚本

这个脚本提供了一个简单的命令行界面来批量处理简历
"""
import os
import sys
import argparse
from datetime import datetime

# 添加项目路径
sys.path.insert(0, 'scripts')

try:
    from spreadsheet_batch_processor import FeishuSpreadsheetProcessor
except ImportError as e:
    print(f"导入错误: {e}")
    print("请确保您在项目根目录下运行此脚本")
    sys.exit(1)


def show_table_info():
    """显示表格信息"""
    print("="*80)
    print("飞书电子表格信息")
    print("="*80)

    processor = FeishuSpreadsheetProcessor()

    # 获取表头
    headers = processor.get_rows(1, 1)
    if headers and len(headers) > 0:
        print("表头结构:")
        for i, header in enumerate(headers[0], 1):
            print(f"  {i}. {header}")

    # 获取数据总数
    all_rows = processor.get_rows(2, 632)  # 假设最多632行
    data_count = len([row for row in all_rows if len(row) > 2 and row[2]])  # 有简历文件的行

    print(f"\\n数据概况:")
    print(f"  总行数: {len(all_rows)}")
    print(f"  包含简历的行数: {data_count}")
    print("="*80)


def process_range(start_row: int, limit: int, dry_run: bool = False, auto_yes: bool = False):
    """处理指定范围的行"""

    if dry_run:
        print(f"[模拟模式] 将处理第 {start_row} 到第 {start_row + limit - 1} 行")
        processor = FeishuSpreadsheetProcessor()
        rows = processor.get_rows(start_row, start_row + limit - 1)

        print(f"\\n预览将要处理的数据:")
        for i, row in enumerate(rows[:3]):  # 只显示前3行
            actual_row = start_row + i
            if len(row) > 2 and row[2] and isinstance(row[2], list):
                file_info = row[2][0]
                if isinstance(file_info, dict):
                    print(f"  第{actual_row}行: {file_info.get('text', 'unknown')}")
            else:
                print(f"  第{actual_row}行: 无简历文件")

        if len(rows) > 3:
            print(f"  ... 还有 {len(rows) - 3} 行")

        print(f"\\n[模拟模式] 如要实际执行，请移除 --dry-run 参数")
        return

    # 确认处理
    print(f"即将处理第 {start_row} 到第 {start_row + limit - 1} 行，共 {limit} 行")

    if not auto_yes:
        confirm = input("确认继续吗？(y/N): ")
        if confirm.lower() != 'y':
            print("已取消处理")
            return
    else:
        print("自动确认模式：继续处理...")

    print("\\n开始处理...")
    processor = FeishuSpreadsheetProcessor()
    stats = processor.process_batch(start_row=start_row, limit=limit)

    print("\\n" + "="*80)
    print("处理完成！")
    print(f"总计: {stats['total']}")
    print(f"成功: {stats['success']}")
    print(f"失败: {stats['failed']}")

    if stats['errors']:
        print("\\n错误详情:")
        for error in stats['errors'][:5]:  # 只显示前5个错误
            print(f"  - 第{error['row']}行: {error['error']}")
        if len(stats['errors']) > 5:
            print(f"  ... 还有 {len(stats['errors']) - 5} 个错误")

    print("="*80)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="飞书电子表格简历批量处理工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 查看表格信息
  python start_batch_process.py --info

  # 模拟处理前5行（不实际执行）
  python start_batch_process.py --start 2 --limit 5 --dry-run

  # 实际处理第2-11行（10条记录）
  python start_batch_process.py --start 2 --limit 10

  # 处理第50-99行（50条记录）
  python start_batch_process.py --start 50 --limit 50
        """
    )

    parser.add_argument('--info', action='store_true', help='显示表格信息')
    parser.add_argument('--start', type=int, default=2, help='起始行号（默认第2行，跳过表头）')
    parser.add_argument('--limit', type=int, default=10, help='处理行数限制（默认10行）')
    parser.add_argument('--dry-run', action='store_true', help='模拟运行，不实际处理')
    parser.add_argument('--yes', '-y', action='store_true', help='自动确认，跳过提示')

    args = parser.parse_args()

    # 检查当前目录
    if not os.path.exists('scripts/spreadsheet_batch_processor.py'):
        print("错误: 请在项目根目录下运行此脚本")
        print("当前目录:", os.getcwd())
        print("应该包含: scripts/spreadsheet_batch_processor.py")
        sys.exit(1)

    # 创建输出目录
    os.makedirs('Output', exist_ok=True)

    print("飞书电子表格简历批量处理工具")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    if args.info:
        show_table_info()
    else:
        process_range(args.start, args.limit, args.dry_run, args.yes)


if __name__ == "__main__":
    main()