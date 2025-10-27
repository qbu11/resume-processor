#!/usr/bin/env python3
"""
飞书电子表格到多维表格迁移工具
读取飞书电子表格（Sheets）数据，迁移到多维表格（Bitable）
"""

import os
import sys
import logging
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import lark_oapi as lark
from lark_oapi.api.sheets.v3 import *
from dotenv import load_dotenv

from src.integrations.feishu_client import (
    FeishuClient,
    FeishuConfig,
    TableConfig
)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'logs/sheet_migration_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class SheetToBitableMigrator:
    """电子表格到多维表格迁移器"""

    def __init__(self, app_id: str, app_secret: str):
        """初始化迁移器"""
        self.config = FeishuConfig(app_id=app_id, app_secret=app_secret)
        self.client = FeishuClient(self.config)
        self.lark_client = lark.Client.builder() \
            .app_id(app_id) \
            .app_secret(app_secret) \
            .log_level(lark.LogLevel.INFO) \
            .build()

        self.migration_report = {
            "start_time": datetime.now().isoformat(),
            "source_sheet": None,
            "target_bitable": None,
            "total_rows": 0,
            "migrated_rows": 0,
            "failed_rows": 0,
            "errors": []
        }

    def get_sheet_data(self, spreadsheet_token: str, sheet_id: Optional[str] = None, range_str: Optional[str] = None) -> Dict[str, Any]:
        """获取电子表格数据

        Args:
            spreadsheet_token: 电子表格token
            sheet_id: 工作表ID（可选）
            range_str: 范围，如 "A1:Z1000"（可选）

        Returns:
            包含数据的字典
        """
        logger.info(f"获取电子表格数据: {spreadsheet_token}")

        try:
            # 1. 获取电子表格的元数据
            meta_request = GetSpreadsheetRequest.builder() \
                .spreadsheet_token(spreadsheet_token) \
                .build()

            meta_response = self.lark_client.sheets.v3.spreadsheet.get(meta_request)

            if not meta_response.success():
                logger.error(f"获取电子表格元数据失败: {meta_response.msg}")
                return {}

            spreadsheet = meta_response.data.spreadsheet
            logger.info(f"电子表格标题: {spreadsheet.title}")

            # 获取第一个工作表 - 修复sheets属性访问
            sheets_list = None
            if hasattr(spreadsheet, 'sheets') and spreadsheet.sheets:
                sheets_list = spreadsheet.sheets
            elif hasattr(meta_response.data, 'sheets') and meta_response.data.sheets:
                sheets_list = meta_response.data.sheets

            if not sheet_id:
                if sheets_list and len(sheets_list) > 0:
                    sheet_id = sheets_list[0].sheet_id
                    logger.info(f"使用第一个工作表: {sheets_list[0].title} (ID: {sheet_id})")
                else:
                    # 如果无法获取工作表列表，使用默认方法
                    logger.warning("无法获取工作表列表，尝试使用默认工作表...")
                    # 尝试获取工作表列表的另一种方法
                    from lark_oapi.api.sheets.v3 import GetSpreadsheetSheetRequest

                    # 先尝试获取第一个工作表的信息
                    try:
                        # 使用空的sheet_id会返回第一个工作表
                        test_request = GetSpreadsheetSheetRequest.builder() \
                            .spreadsheet_token(spreadsheet_token) \
                            .build()

                        test_response = self.lark_client.sheets.v3.spreadsheet_sheet.get(test_request)
                        if test_response.success():
                            sheet_id = test_response.data.sheet.sheet_id
                            logger.info(f"获取到默认工作表ID: {sheet_id}")
                    except Exception as e:
                        logger.warning(f"获取默认工作表失败: {str(e)}")
                        sheet_id = "Sheet1"  # 使用常见的默认名称

            # 2. 获取工作表数据
            if not range_str:
                # 默认读取所有数据
                range_str = f"{sheet_id}"

            values_request = GetSpreadsheetSheetRequest.builder() \
                .spreadsheet_token(spreadsheet_token) \
                .sheet_id(sheet_id) \
                .build()

            values_response = self.lark_client.sheets.v3.spreadsheet_sheet.get(values_request)

            if not values_response.success():
                logger.error(f"获取工作表数据失败: {values_response.msg}")
                return {}

            sheet = values_response.data.sheet

            # 3. 读取单元格数据 - 使用批量读取
            logger.info(f"读取工作表数据...")

            # 获取工作表的行列数
            properties = sheet.properties if hasattr(sheet, 'properties') else None
            row_count = properties.row_count if properties and hasattr(properties, 'row_count') else 1000
            col_count = properties.column_count if properties and hasattr(properties, 'column_count') else 26

            logger.info(f"工作表大小: {row_count} 行 x {col_count} 列")

            # 使用批量读取API
            batch_get_request = BatchGetSpreadsheetSheetValueRequest.builder() \
                .spreadsheet_token(spreadsheet_token) \
                .ranges([f"{sheet_id}!A1:{self._col_index_to_letter(col_count)}{min(row_count, 1000)}"]) \
                .value_render_option("ToString") \
                .build()

            batch_response = self.lark_client.sheets.v3.spreadsheet_sheet_value.batch_get(batch_get_request)

            if not batch_response.success():
                logger.error(f"批量读取数据失败: {batch_response.msg}")
                return {}

            # 解析数据
            all_rows = []
            if batch_response.data and batch_response.data.value_ranges:
                for value_range in batch_response.data.value_ranges:
                    if value_range.values:
                        all_rows.extend(value_range.values)

            logger.info(f"成功读取 {len(all_rows)} 行数据")

            result = {
                "spreadsheet_token": spreadsheet_token,
                "sheet_id": sheet_id,
                "title": spreadsheet.title,
                "sheet_title": sheet.title,
                "rows": all_rows,
                "row_count": len(all_rows),
                "col_count": len(all_rows[0]) if all_rows else 0
            }

            return result

        except Exception as e:
            logger.error(f"获取电子表格数据异常: {str(e)}")
            import traceback
            traceback.print_exc()
            return {}

    def _col_index_to_letter(self, col_index: int) -> str:
        """将列索引转换为字母（1 -> A, 27 -> AA）"""
        result = ""
        while col_index > 0:
            col_index -= 1
            result = chr(col_index % 26 + ord('A')) + result
            col_index //= 26
        return result

    def parse_sheet_to_records(self, sheet_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """将电子表格数据解析为记录列表

        Args:
            sheet_data: 电子表格数据

        Returns:
            记录列表，每条记录是一个字典
        """
        rows = sheet_data.get("rows", [])
        if not rows:
            logger.warning("电子表格没有数据")
            return []

        # 第一行作为表头
        headers = []
        for cell in rows[0]:
            if isinstance(cell, dict):
                headers.append(str(cell.get('value', '')))
            else:
                headers.append(str(cell))

        logger.info(f"表头: {headers}")

        # 解析数据行
        records = []
        for i, row in enumerate(rows[1:], 1):
            record = {}
            for j, cell in enumerate(row):
                if j < len(headers):
                    header = headers[j]
                    if isinstance(cell, dict):
                        value = cell.get('value', '')
                    else:
                        value = cell

                    # 清理数据
                    if value is not None and value != '':
                        record[header] = str(value).strip()

            if record:  # 只添加非空记录
                records.append(record)

        logger.info(f"解析得到 {len(records)} 条有效记录")
        return records

    def migrate_to_bitable(
        self,
        spreadsheet_token: str,
        target_config: TableConfig,
        sheet_id: Optional[str] = None,
        batch_size: int = 20
    ) -> Dict[str, Any]:
        """执行电子表格到多维表格的迁移

        Args:
            spreadsheet_token: 源电子表格token
            target_config: 目标多维表格配置
            sheet_id: 工作表ID
            batch_size: 批处理大小

        Returns:
            迁移报告
        """
        logger.info("="*60)
        logger.info("开始电子表格到多维表格迁移")
        logger.info("="*60)

        try:
            # 1. 获取电子表格数据
            logger.info("\n步骤 1/5: 获取源电子表格数据")
            sheet_data = self.get_sheet_data(spreadsheet_token, sheet_id)

            if not sheet_data:
                raise Exception("获取电子表格数据失败")

            self.migration_report["source_sheet"] = {
                "spreadsheet_token": spreadsheet_token,
                "sheet_id": sheet_data.get("sheet_id"),
                "title": sheet_data.get("title"),
                "row_count": sheet_data.get("row_count"),
                "col_count": sheet_data.get("col_count")
            }

            # 2. 解析数据
            logger.info("\n步骤 2/5: 解析电子表格数据")
            records = self.parse_sheet_to_records(sheet_data)

            if not records:
                raise Exception("没有有效的数据记录")

            self.migration_report["total_rows"] = len(records)

            # 保存原始数据
            output_file = f"Output/sheet_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            os.makedirs("Output", exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "metadata": sheet_data,
                    "records": records
                }, f, ensure_ascii=False, indent=2)
            logger.info(f"原始数据已保存到: {output_file}")

            # 3. 获取目标表格结构
            logger.info("\n步骤 3/5: 获取目标多维表格字段结构")
            target_fields = self.client.get_table_fields(target_config)

            if not target_fields:
                raise Exception("获取目标表格字段失败")

            logger.info(f"目标表格有 {len(target_fields)} 个字段")

            # 4. 建立字段映射
            logger.info("\n步骤 4/5: 建立字段映射")
            field_mapping = self._create_field_mapping(records[0].keys(), target_fields)

            logger.info(f"成功映射 {len(field_mapping)} 个字段")

            # 5. 批量迁移数据
            logger.info(f"\n步骤 5/5: 批量迁移数据（每批 {batch_size} 条）")

            success_count = 0
            failed_count = 0

            for i in range(0, len(records), batch_size):
                batch = records[i:i+batch_size]
                batch_num = i // batch_size + 1
                total_batches = (len(records) + batch_size - 1) // batch_size

                logger.info(f"\n处理第 {batch_num}/{total_batches} 批（记录 {i+1}-{min(i+batch_size, len(records))}）")

                for j, record in enumerate(batch):
                    try:
                        # 转换数据格式
                        transformed_data = self._transform_record(record, field_mapping, target_fields)

                        if not transformed_data:
                            logger.warning(f"记录 {i+j+1} 转换后为空，跳过")
                            failed_count += 1
                            continue

                        # 创建记录
                        record_id = self.client.create_record(target_config, transformed_data)

                        if record_id:
                            success_count += 1
                            if (i+j+1) % 10 == 0:
                                logger.info(f"  已处理 {i+j+1}/{len(records)} 条记录")
                        else:
                            failed_count += 1
                            self.migration_report["errors"].append(f"记录 {i+j+1} 创建失败")

                    except Exception as e:
                        failed_count += 1
                        error_msg = f"记录 {i+j+1} 处理异常: {str(e)}"
                        logger.error(error_msg)
                        self.migration_report["errors"].append(error_msg)

            # 更新报告
            self.migration_report["migrated_rows"] = success_count
            self.migration_report["failed_rows"] = failed_count
            self.migration_report["end_time"] = datetime.now().isoformat()
            self.migration_report["target_bitable"] = {
                "app_token": target_config.app_token,
                "table_id": target_config.table_id,
                "view_id": target_config.view_id
            }

            # 输出结果
            logger.info("\n" + "="*60)
            logger.info("迁移完成!")
            logger.info("="*60)
            logger.info(f"总记录数: {self.migration_report['total_rows']}")
            logger.info(f"成功迁移: {self.migration_report['migrated_rows']}")
            logger.info(f"失败记录: {self.migration_report['failed_rows']}")

            if self.migration_report["errors"]:
                logger.warning(f"错误数量: {len(self.migration_report['errors'])}")

        except Exception as e:
            error_msg = f"迁移过程发生异常: {str(e)}"
            logger.error(error_msg)
            self.migration_report["errors"].append(error_msg)

        return self.migration_report

    def _create_field_mapping(self, source_headers: List[str], target_fields: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """创建字段映射"""
        target_field_map = {field['field_name']: field for field in target_fields}
        field_mapping = {}

        for header in source_headers:
            if header in target_field_map:
                field_mapping[header] = target_field_map[header]
                logger.info(f"  ✓ 映射: {header}")
            else:
                logger.warning(f"  ✗ 未找到匹配字段: {header}")

        return field_mapping

    def _transform_record(self, record: Dict[str, Any], field_mapping: Dict[str, Dict[str, Any]], target_fields: List[Dict[str, Any]]) -> Dict[str, Any]:
        """转换记录数据"""
        transformed_data = {}

        for source_field, target_field in field_mapping.items():
            if source_field not in record:
                continue

            value = record[source_field]
            if value is None or value == "":
                continue

            target_field_name = target_field['field_name']
            target_field_type = target_field.get('type', 1)

            try:
                # 根据目标字段类型转换值
                if target_field_type == 1:  # 文本
                    transformed_data[target_field_name] = str(value)
                elif target_field_type == 2:  # 数字
                    transformed_data[target_field_name] = float(value) if value else 0
                elif target_field_type == 3:  # 单选
                    transformed_data[target_field_name] = str(value)
                elif target_field_type == 17:  # 附件 - 保持原样
                    transformed_data[target_field_name] = value
                else:
                    transformed_data[target_field_name] = str(value)

            except Exception as e:
                logger.warning(f"字段 {source_field} 转换失败: {str(e)}")

        return transformed_data

    def save_report(self, output_path: str):
        """保存迁移报告"""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.migration_report, f, ensure_ascii=False, indent=2)

        logger.info(f"迁移报告已保存到: {output_path}")


def main():
    """主函数"""
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    if not app_id or not app_secret:
        logger.error("请在 .env 文件中配置 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
        sys.exit(1)

    print("="*60)
    print("飞书电子表格到多维表格迁移工具")
    print("="*60)

    # 请用户输入源电子表格信息
    print("\n请提供源电子表格信息:")
    print("可以提供完整URL，例如:")
    print("https://u6lb91ymjl.feishu.cn/sheets/SPREADSHEET_TOKEN")
    print("或直接输入 spreadsheet_token")

    source_input = input("\n源电子表格URL或Token: ").strip()

    # 解析输入
    if "sheets/" in source_input:
        # 从URL提取token
        import re
        match = re.search(r'sheets/([a-zA-Z0-9_-]+)', source_input)
        if match:
            spreadsheet_token = match.group(1)
        else:
            logger.error("无法从URL中提取spreadsheet_token")
            sys.exit(1)
    else:
        spreadsheet_token = source_input

    # 目标表格配置
    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    print(f"\n配置确认:")
    print(f"源电子表格Token: {spreadsheet_token}")
    print(f"目标多维表格: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

    confirm = input("\n确认开始迁移? (y/N): ").strip().lower()
    if confirm != 'y':
        print("迁移已取消")
        sys.exit(0)

    # 创建迁移器
    migrator = SheetToBitableMigrator(app_id, app_secret)

    # 配置目标表格
    target_config = TableConfig(
        app_token=TARGET_APP_TOKEN,
        table_id=TARGET_TABLE_ID,
        view_id=TARGET_VIEW_ID
    )

    # 执行迁移
    report = migrator.migrate_to_bitable(spreadsheet_token, target_config)

    # 保存报告
    report_path = f"Output/sheet_migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    migrator.save_report(report_path)

    # 返回状态码
    if report["failed_rows"] > 0:
        logger.warning("迁移完成但有失败记录")
        sys.exit(1)
    else:
        logger.info("迁移完全成功!")
        sys.exit(0)


if __name__ == "__main__":
    main()
