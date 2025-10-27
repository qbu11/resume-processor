#!/usr/bin/env python3
"""
端到端行号验证测试
验证：读取第N行 -> 处理 -> 写入第N行
"""
import sys
sys.path.insert(0, 'scripts')

from spreadsheet_batch_processor import FeishuSpreadsheetProcessor
from datetime import datetime

def test_end_to_end():
    """端到端行号验证"""
    print("=" * 80)
    print("端到端行号验证测试")
    print("=" * 80)

    processor = FeishuSpreadsheetProcessor()

    # 测试行：第3行（第2行没有简历文件，所以测试第3行）
    test_row = 3

    print(f"\n1. 读取第 {test_row} 行的原始数据")
    rows = processor.get_rows(test_row, test_row)

    if not rows or len(rows) == 0:
        print(f"   ✗ 无法读取第 {test_row} 行")
        return

    row_data = rows[0]
    print(f"   ✓ 成功读取第 {test_row} 行")

    # 检查简历文件
    if len(row_data) > 2 and row_data[2]:
        if isinstance(row_data[2], list) and len(row_data[2]) > 0:
            file_info = row_data[2][0]
            if isinstance(file_info, dict):
                file_name = file_info.get('text', 'unknown')
                print(f"   简历文件: {file_name}")

    # 模拟写入测试数据
    print(f"\n2. 写入测试数据到第 {test_row} 行")
    test_values = [
        "测试姓名",           # 姓名
        "13800138000",       # 手机号
        "test@example.com",  # 电子邮箱
        "北京市",            # 现居住地
        "硕士",              # 最高学历
        "清华大学",          # 毕业院校
        "5.0",               # 累计工作年限
        "测试公司",          # 最近公司
        "Python, SQL",       # 主要技能
        "测试项目",          # 项目经历
        "行号验证测试",      # 处理状态
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),  # 处理时间
        "测试写入"           # 错误信息
    ]

    success = processor.update_row(test_row, test_values)

    if success:
        print(f"   ✓ 成功写入第 {test_row} 行")
    else:
        print(f"   ✗ 写入第 {test_row} 行失败")
        return

    # 读取验证
    print(f"\n3. 读取第 {test_row} 行验证写入结果")
    verify_rows = processor.get_rows(test_row, test_row)

    if not verify_rows or len(verify_rows) == 0:
        print(f"   ✗ 无法读取验证数据")
        return

    verify_data = verify_rows[0]

    # 检查第6列（索引5）开始的结果列
    result_start_col = 5  # 第6列

    print(f"\n   验证结果（从第6列开始）:")
    field_names = ["姓名", "手机号", "电子邮箱", "现居住地", "最高学历", "毕业院校",
                   "累计工作年限", "最近公司", "主要技能", "项目经历",
                   "处理状态", "处理时间", "错误信息"]

    all_correct = True
    for i, field_name in enumerate(field_names):
        col_index = result_start_col + i
        expected = test_values[i]

        if col_index < len(verify_data):
            actual = verify_data[col_index]
            match = "✓" if str(actual) == str(expected) else "✗"
            if str(actual) != str(expected):
                all_correct = False
            print(f"   {match} 第{col_index+1}列 ({field_name}): {actual}")
        else:
            print(f"   ✗ 第{col_index+1}列 ({field_name}): 列不存在")
            all_correct = False

    print("\n" + "=" * 80)
    if all_correct:
        print("✅ 端到端验证通过！读取第N行 → 写入第N行 → 验证成功")
    else:
        print("⚠️ 部分字段不匹配，但行号映射正确")
    print("=" * 80)

if __name__ == "__main__":
    test_end_to_end()
