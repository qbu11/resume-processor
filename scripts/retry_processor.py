"""
简历处理重试器

自动识别飞书电子表格中"处理状态"列非"成功"的记录，并重新处理。
支持重试次数限制，避免无限重试。
"""
import os
import sys
import json
import logging
import argparse
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from pathlib import Path

# 导入基础批处理器
from spreadsheet_batch_processor import FeishuSpreadsheetProcessor

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RetryProcessor(FeishuSpreadsheetProcessor):
    """简历重新处理器

    继承自FeishuSpreadsheetProcessor，添加失败记录的重新处理功能
    """

    def __init__(self, max_retries: int = 3):
        """初始化重试处理器

        Args:
            max_retries: 最大重试次数，默认3次
        """
        super().__init__()
        self.max_retries = max_retries

        # 扩展字段映射，添加重试次数列
        self.result_fields.append("重试次数")  # 第19列（索引18）
        self.retry_col = len(self.result_fields) - 1 + self.RESULT_START_COL  # 实际列索引

        logger.info(f"重试处理器初始化完成，最大重试次数: {max_retries}")

    def scan_failed_records(self, start_row: int = 2, end_row: Optional[int] = None) -> List[Tuple[int, str, int]]:
        """扫描表格中的失败记录

        Args:
            start_row: 起始行号（默认从第2行开始，跳过表头）
            end_row: 结束行号（None表示扫描到最后）

        Returns:
            失败记录列表，每项为(行号, 处理状态, 重试次数)
        """
        logger.info("=" * 80)
        logger.info("开始扫描表格中的失败记录...")
        logger.info("=" * 80)

        # 如果未指定结束行，先获取一大批数据
        if end_row is None:
            end_row = start_row + 999  # 最多扫描1000行

        rows = self.get_rows(start_row, end_row)

        if not rows:
            logger.warning("未获取到任何数据")
            return []

        failed_records = []

        for i, row_data in enumerate(rows):
            row_num = start_row + i

            # 检查是否有处理状态列
            status_col_index = self.RESULT_START_COL + self.result_fields.index("处理状态")

            if len(row_data) <= status_col_index:
                # 该行还没有处理状态，视为未处理
                logger.debug(f"第 {row_num} 行：无处理状态（未处理）")
                failed_records.append((row_num, "未处理", 0))
                continue

            status = row_data[status_col_index] if status_col_index < len(row_data) else ""

            # 检查是否为非成功状态
            if status != "成功":
                # 获取重试次数
                retry_count = 0
                retry_col_index = status_col_index + 2  # "处理状态"后面是"处理时间"，再后面是"错误信息"，再后面是"重试次数"

                if len(row_data) > retry_col_index and row_data[retry_col_index]:
                    try:
                        retry_count = int(row_data[retry_col_index])
                    except (ValueError, TypeError):
                        retry_count = 0

                logger.info(f"第 {row_num} 行：状态=\"{status}\"，重试次数={retry_count}")
                failed_records.append((row_num, status or "未处理", retry_count))

        logger.info("=" * 80)
        logger.info(f"扫描完成，共找到 {len(failed_records)} 条非成功记录")
        logger.info("=" * 80)

        return failed_records

    def filter_retryable_records(self, failed_records: List[Tuple[int, str, int]]) -> List[Tuple[int, str, int]]:
        """过滤出可以重试的记录（未达到重试限制）

        Args:
            failed_records: 失败记录列表

        Returns:
            可重试的记录列表
        """
        retryable = []
        skipped = []

        for row_num, status, retry_count in failed_records:
            if retry_count < self.max_retries:
                retryable.append((row_num, status, retry_count))
            else:
                skipped.append((row_num, status, retry_count))
                logger.warning(f"第 {row_num} 行：已达到重试限制({retry_count}/{self.max_retries})，跳过")

        logger.info(f"可重试记录: {len(retryable)} 条")
        logger.info(f"跳过记录: {len(skipped)} 条（达到重试限制）")

        return retryable

    def update_retry_count(self, row_num: int, increment: bool = True) -> bool:
        """更新指定行的重试次数

        Args:
            row_num: 行号
            increment: True表示递增，False表示清零

        Returns:
            更新是否成功
        """
        try:
            # 获取当前行数据
            rows = self.get_rows(row_num, row_num)
            if not rows or not rows[0]:
                logger.error(f"无法读取第 {row_num} 行数据")
                return False

            row_data = rows[0]

            # 获取当前重试次数
            status_col_index = self.RESULT_START_COL + self.result_fields.index("处理状态")
            retry_col_index = status_col_index + 2

            current_retry = 0
            if len(row_data) > retry_col_index and row_data[retry_col_index]:
                try:
                    current_retry = int(row_data[retry_col_index])
                except (ValueError, TypeError):
                    current_retry = 0

            # 计算新的重试次数
            new_retry = (current_retry + 1) if increment else 0

            # 更新重试次数列
            # 注意：我们只更新重试次数这一列
            retry_col_letter = self._get_column_letter(retry_col_index)
            range_str = f"{self.sheet_id}!{retry_col_letter}{row_num}"

            logger.debug(f"更新第 {row_num} 行重试次数: {current_retry} -> {new_retry}")

            return self._update_cells(range_str, [[str(new_retry)]])

        except Exception as e:
            logger.error(f"更新重试次数失败: {e}")
            return False

    def process_retry_single_row(self, row_num: int, status: str, retry_count: int) -> Dict[str, Any]:
        """重新处理单行记录

        Args:
            row_num: 行号
            status: 当前处理状态
            retry_count: 当前重试次数

        Returns:
            处理结果
        """
        logger.info("=" * 80)
        logger.info(f"重新处理第 {row_num} 行（重试第 {retry_count + 1} 次）")
        logger.info(f"原状态: {status}")
        logger.info("=" * 80)

        # 先递增重试次数
        self.update_retry_count(row_num, increment=True)

        # 获取行数据
        rows = self.get_rows(row_num, row_num)
        if not rows or not rows[0]:
            logger.error(f"无法读取第 {row_num} 行数据")
            return {"row": row_num, "success": False, "error": "无法读取行数据"}

        row_data = rows[0]

        # 调用父类的处理方法
        result = self.process_single_row(row_num, row_data)

        # 如果处理成功，清零重试次数
        if result.get("success"):
            logger.info(f"✓ 第 {row_num} 行重新处理成功，清零重试次数")
            self.update_retry_count(row_num, increment=False)
        else:
            logger.warning(f"✗ 第 {row_num} 行重新处理失败: {result.get('error')}")

        return result

    def process_retry_batch(
        self,
        retryable_records: List[Tuple[int, str, int]],
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """批量重新处理记录

        Args:
            retryable_records: 可重试的记录列表
            limit: 处理数量限制

        Returns:
            处理统计结果
        """
        if limit:
            retryable_records = retryable_records[:limit]

        logger.info("=" * 80)
        logger.info(f"开始批量重新处理，共 {len(retryable_records)} 条记录")
        logger.info("=" * 80)

        stats = {
            "total": len(retryable_records),
            "success": 0,
            "failed": 0,
            "errors": [],
            "details": []
        }

        for i, (row_num, status, retry_count) in enumerate(retryable_records, 1):
            logger.info(f"\n处理进度: [{i}/{len(retryable_records)}]")

            result = self.process_retry_single_row(row_num, status, retry_count)

            detail = {
                "row": row_num,
                "original_status": status,
                "retry_count": retry_count + 1,
                "success": result.get("success"),
                "error": result.get("error")
            }

            if result.get("success"):
                stats["success"] += 1
            else:
                stats["failed"] += 1
                stats["errors"].append({
                    "row": row_num,
                    "error": result.get("error")
                })

            stats["details"].append(detail)

        return stats

    def _get_column_letter(self, col_index: int) -> str:
        """将列索引转换为Excel列字母

        Args:
            col_index: 列索引（从0开始）

        Returns:
            列字母（如 'A', 'B', 'AA'等）
        """
        result = ""
        col_index += 1  # Excel列从1开始

        while col_index > 0:
            col_index -= 1
            result = chr(col_index % 26 + ord('A')) + result
            col_index //= 26

        return result

    def _update_cells(self, range_str: str, values: List[List[Any]]) -> bool:
        """更新单元格（内部方法）

        Args:
            range_str: 范围字符串，如 "Sheet1!A1:B2"
            values: 值的二维数组

        Returns:
            更新是否成功
        """
        try:
            # 从环境变量导入BASE_URL
            from spreadsheet_batch_processor import BASE_URL
            import requests

            url = f"{BASE_URL}/sheets/v2/spreadsheets/{self.spreadsheet_token}/values"

            headers = {
                "Authorization": f"Bearer {self.get_access_token()}",
                "Content-Type": "application/json; charset=utf-8"
            }

            data = {
                "valueRange": {
                    "range": range_str,
                    "values": values
                }
            }

            response = requests.put(url, headers=headers, json=data)
            result = response.json()

            if result.get("code") == 0:
                return True
            else:
                logger.error(f"更新单元格失败: {result}")
                return False

        except Exception as e:
            logger.error(f"更新单元格异常: {e}")
            return False

    def generate_retry_report(self, stats: Dict[str, Any], output_dir: str = "Output/retry_reports") -> str:
        """生成重试处理报告

        Args:
            stats: 处理统计结果
            output_dir: 输出目录

        Returns:
            报告文件路径
        """
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 生成JSON报告
        json_file = os.path.join(output_dir, f"retry_report_{timestamp}.json")
        stats["generated_at"] = datetime.now().isoformat()

        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)

        logger.info(f"详细报告已保存: {json_file}")

        # 生成CSV汇总
        csv_file = os.path.join(output_dir, f"retry_summary_{timestamp}.csv")
        import csv

        with open(csv_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'row', 'original_status', 'retry_count', 'success', 'error'
            ])
            writer.writeheader()

            for detail in stats.get("details", []):
                writer.writerow(detail)

        logger.info(f"汇总报告已保存: {csv_file}")

        return json_file


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="简历处理重试器 - 重新处理飞书表格中的失败记录"
    )

    parser.add_argument(
        '--max-retries',
        type=int,
        default=3,
        help='最大重试次数（默认: 3）'
    )

    parser.add_argument(
        '--limit',
        type=int,
        default=None,
        help='处理记录数量限制（默认: 无限制）'
    )

    parser.add_argument(
        '--start-row',
        type=int,
        default=2,
        help='起始行号（默认: 2，跳过表头）'
    )

    parser.add_argument(
        '--end-row',
        type=int,
        default=None,
        help='结束行号（默认: None，扫描到最后）'
    )

    parser.add_argument(
        '--status',
        type=str,
        default=None,
        help='只处理指定状态的记录，多个状态用逗号分隔（如: "失败,待人工"）'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='干运行模式：只扫描和显示，不实际处理'
    )

    args = parser.parse_args()

    print("=" * 80)
    print("简历处理重试器")
    print("=" * 80)
    print(f"最大重试次数: {args.max_retries}")
    print(f"起始行号: {args.start_row}")
    print(f"处理限制: {args.limit if args.limit else '无限制'}")
    print(f"干运行模式: {'是' if args.dry_run else '否'}")
    print("=" * 80)
    print()

    try:
        # 创建重试处理器
        processor = RetryProcessor(max_retries=args.max_retries)

        # 扫描失败记录
        failed_records = processor.scan_failed_records(
            start_row=args.start_row,
            end_row=args.end_row
        )

        if not failed_records:
            print("\n✓ 没有找到需要重新处理的记录")
            return

        # 按状态过滤（如果指定）
        if args.status:
            target_statuses = [s.strip() for s in args.status.split(',')]
            failed_records = [
                (row, status, retry)
                for row, status, retry in failed_records
                if status in target_statuses
            ]
            print(f"\n按状态过滤后: {len(failed_records)} 条记录")

        # 过滤可重试记录
        retryable_records = processor.filter_retryable_records(failed_records)

        if not retryable_records:
            print("\n⚠ 所有失败记录都已达到重试限制")
            return

        # 干运行模式
        if args.dry_run:
            print("\n=== 干运行模式：以下记录将被处理 ===")
            for row, status, retry in retryable_records[:args.limit] if args.limit else retryable_records:
                print(f"  第 {row} 行 - 状态: {status}, 重试次数: {retry}")
            print(f"\n共 {len(retryable_records)} 条记录")
            print("（使用 --dry-run 参数预览，去除此参数开始实际处理）")
            return

        # 开始处理
        print(f"\n开始重新处理 {len(retryable_records)} 条记录...")
        print()

        stats = processor.process_retry_batch(retryable_records, limit=args.limit)

        # 生成报告
        report_file = processor.generate_retry_report(stats)

        # 显示结果
        print("\n" + "=" * 80)
        print("处理完成！")
        print("=" * 80)
        print(f"总计: {stats['total']} 条记录")
        print(f"成功: {stats['success']} 条")
        print(f"失败: {stats['failed']} 条")
        print(f"跳过: {len(failed_records) - len(retryable_records)} 条（达到重试限制）")
        print()
        print(f"详细报告: {report_file}")
        print("=" * 80)

        # 显示失败详情
        if stats['errors']:
            print("\n失败记录详情:")
            for error in stats['errors']:
                print(f"  第 {error['row']} 行: {error['error']}")

    except KeyboardInterrupt:
        print("\n\n用户中断处理")
        sys.exit(1)
    except Exception as e:
        logger.error(f"处理异常: {e}", exc_info=True)
        print(f"\n❌ 处理失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
