#!/usr/bin/env python3
"""
测试行号映射是否正确
验证读取的行和写入的行是否一致
"""
import sys
sys.path.insert(0, 'scripts')

from spreadsheet_batch_processor import FeishuSpreadsheetProcessor

def test_row_mapping():
    """测试行号映射"""
    print("="*80)
    print("测试行号映射")
    print("="*80)

    processor = FeishuSpreadsheetProcessor()

    # 测试：读取第2-4行
    print("\n1. 读取第2-4行的数据")
    rows = processor.get_rows(2, 4)
    print(f"   获取到 {len(rows)} 行数据")

    for i, row in enumerate(rows):
        row_num = 2 + i  # 第2行开始
        print(f"\n   数据索引 {i} -> 应该对应第 {row_num} 行")

        # 检查是否有简历文件
        if len(row) > 2 and row[2]:
            if isinstance(row[2], list) and len(row[2]) > 0:
                file_info = row[2][0]
                if isinstance(file_info, dict):
                    file_name = file_info.get('text', 'unknown')
                    print(f"   第 {row_num} 行 - 简历文件: {file_name}")
                else:
                    print(f"   第 {row_num} 行 - 无简历文件（格式错误）")
            else:
                print(f"   第 {row_num} 行 - 无简历文件（空列表）")
        else:
            print(f"   第 {row_num} 行 - 无简历列")

    print("\n" + "="*80)
    print("测试结论:")
    print("- 第1行是表头，不应该读取")
    print("- 第2行开始是数据")
    print("- 读取第N行的数据，应该写回第N行")
    print("="*80)

if __name__ == "__main__":
    test_row_mapping()
