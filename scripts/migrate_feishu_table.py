#!/usr/bin/env python3
"""
飞书表格迁移脚本
将飞书Wiki文档中的数据表格迁移到飞书多维表格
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

from src.integrations.feishu_client import (
    FeishuClient,
    FeishuConfig,
    TableConfig,
    FeishuAPIError
)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'logs/migration_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class FeishuTableMigrator:
    """飞书表格迁移器"""

    def __init__(self, app_id: str, app_secret: str):
        """初始化迁移器

        Args:
            app_id: 飞书应用ID
            app_secret: 飞书应用密钥
        """
        self.config = FeishuConfig(app_id=app_id, app_secret=app_secret)
        self.client = FeishuClient(self.config)
        self.migration_report = {
            "start_time": datetime.now().isoformat(),
            "source_wiki": None,
            "target_table": None,
            "total_rows": 0,
            "migrated_rows": 0,
            "failed_rows": 0,
            "errors": []
        }

    def test_connection(self) -> bool:
        """测试飞书连接"""
        logger.info("测试飞书API连接...")
        if self.client.test_connection():
            logger.info("✓ 飞书API连接成功")
            return True
        else:
            logger.error("✗ 飞书API连接失败")
            return False

    def get_wiki_table_data(self, wiki_token: str) -> List[Dict[str, Any]]:
        """获取Wiki文档中的表格数据

        Args:
            wiki_token: Wiki文档token

        Returns:
            表格数据列表
        """
        logger.info(f"正在获取Wiki文档数据: {wiki_token}")

        try:
            # 使用飞书文档API获取Wiki内容
            # 这里需要使用飞书的文档API来获取表格数据
            # 由于Wiki文档中的表格可能是文档表格或数据表格,需要具体实现

            # TODO: 实现Wiki文档表格数据提取
            # 目前返回空列表，需要根据实际Wiki结构实现
            logger.warning("Wiki表格数据提取功能待实现")
            return []

        except Exception as e:
            logger.error(f"获取Wiki数据失败: {str(e)}")
            self.migration_report["errors"].append(f"获取Wiki数据异常: {str(e)}")
            return []

    def get_target_table_schema(self, table_config: TableConfig) -> List[Dict[str, Any]]:
        """获取目标表格的字段结构

        Args:
            table_config: 目标表格配置

        Returns:
            字段列表
        """
        logger.info("正在获取目标表格字段结构...")
        fields = self.client.get_table_fields(table_config)

        if fields:
            logger.info(f"✓ 成功获取 {len(fields)} 个字段:")
            for field in fields:
                logger.info(f"  - {field['field_name']} (ID: {field['field_id']}, 类型: {field['type']})")
        else:
            logger.warning("✗ 未获取到字段信息")

        return fields

    def map_fields(
        self,
        source_fields: List[str],
        target_fields: List[Dict[str, Any]]
    ) -> Dict[str, str]:
        """建立源字段到目标字段的映射

        Args:
            source_fields: 源字段名称列表
            target_fields: 目标字段信息列表

        Returns:
            字段映射字典 {源字段名: 目标字段名}
        """
        logger.info("建立字段映射关系...")

        target_field_names = {field['field_name'] for field in target_fields}
        field_mapping = {}

        for source_field in source_fields:
            if source_field in target_field_names:
                field_mapping[source_field] = source_field
                logger.info(f"  ✓ 映射: {source_field} -> {source_field}")
            else:
                logger.warning(f"  ✗ 目标表格中未找到字段: {source_field}")

        return field_mapping

    def transform_row_data(
        self,
        source_row: Dict[str, Any],
        field_mapping: Dict[str, str],
        target_fields: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """转换单行数据格式

        Args:
            source_row: 源数据行
            field_mapping: 字段映射
            target_fields: 目标字段信息

        Returns:
            转换后的数据
        """
        transformed_data = {}
        target_field_types = {f['field_name']: f['type'] for f in target_fields}

        for source_field, target_field in field_mapping.items():
            if source_field not in source_row:
                continue

            value = source_row[source_field]
            if value is None or value == "":
                continue

            # 根据目标字段类型转换数据
            field_type = target_field_types.get(target_field, 1)

            try:
                if field_type == 1:  # 单行文本
                    transformed_data[target_field] = str(value)
                elif field_type == 2:  # 数字
                    transformed_data[target_field] = float(value) if value else 0
                elif field_type == 3:  # 单选
                    transformed_data[target_field] = str(value)
                elif field_type == 5:  # 日期
                    # 保持日期格式
                    transformed_data[target_field] = value
                elif field_type == 13:  # 电话
                    transformed_data[target_field] = str(value)
                elif field_type == 15:  # 链接
                    transformed_data[target_field] = {
                        "link": str(value),
                        "text": str(value)
                    }
                elif field_type == 17:  # 附件
                    # 附件需要特殊处理
                    transformed_data[target_field] = value
                else:
                    transformed_data[target_field] = str(value)

            except Exception as e:
                logger.warning(f"字段 {source_field} 数据转换失败: {str(e)}")

        return transformed_data

    def migrate_batch(
        self,
        table_config: TableConfig,
        rows: List[Dict[str, Any]],
        field_mapping: Dict[str, str],
        target_fields: List[Dict[str, Any]]
    ) -> Dict[str, int]:
        """批量迁移数据

        Args:
            table_config: 目标表格配置
            rows: 数据行列表
            field_mapping: 字段映射
            target_fields: 目标字段信息

        Returns:
            迁移结果统计
        """
        result = {"success": 0, "failed": 0}

        for i, row in enumerate(rows):
            try:
                # 转换数据格式
                transformed_data = self.transform_row_data(row, field_mapping, target_fields)

                if not transformed_data:
                    logger.warning(f"第 {i+1} 行数据为空，跳过")
                    result["failed"] += 1
                    continue

                # 创建记录
                record_id = self.client.create_record(table_config, transformed_data)

                if record_id:
                    result["success"] += 1
                    logger.info(f"✓ 第 {i+1} 行迁移成功: {record_id}")
                else:
                    result["failed"] += 1
                    logger.error(f"✗ 第 {i+1} 行迁移失败")
                    self.migration_report["errors"].append(f"第 {i+1} 行创建记录失败")

            except Exception as e:
                result["failed"] += 1
                error_msg = f"第 {i+1} 行迁移异常: {str(e)}"
                logger.error(error_msg)
                self.migration_report["errors"].append(error_msg)

        return result

    def migrate(
        self,
        source_wiki_token: str,
        target_app_token: str,
        target_table_id: str,
        target_view_id: Optional[str] = None,
        batch_size: int = 50
    ) -> Dict[str, Any]:
        """执行完整的迁移流程

        Args:
            source_wiki_token: 源Wiki文档token
            target_app_token: 目标多维表格app_token
            target_table_id: 目标表ID
            target_view_id: 目标视图ID (可选)
            batch_size: 批处理大小

        Returns:
            迁移报告
        """
        logger.info("="*60)
        logger.info("开始飞书表格迁移")
        logger.info("="*60)

        # 记录迁移配置
        self.migration_report["source_wiki"] = source_wiki_token
        self.migration_report["target_table"] = {
            "app_token": target_app_token,
            "table_id": target_table_id,
            "view_id": target_view_id
        }

        # 1. 测试连接
        if not self.test_connection():
            self.migration_report["errors"].append("飞书API连接失败")
            return self.migration_report

        # 2. 获取源数据
        logger.info("\n步骤 1/5: 获取源Wiki表格数据")
        source_data = self.get_wiki_table_data(source_wiki_token)

        if not source_data:
            logger.error("未获取到源数据，迁移终止")
            self.migration_report["errors"].append("源数据为空")
            return self.migration_report

        self.migration_report["total_rows"] = len(source_data)
        logger.info(f"✓ 成功获取 {len(source_data)} 行数据")

        # 3. 获取目标表格结构
        logger.info("\n步骤 2/5: 获取目标表格字段结构")
        table_config = TableConfig(
            app_token=target_app_token,
            table_id=target_table_id,
            view_id=target_view_id
        )
        target_fields = self.get_target_table_schema(table_config)

        if not target_fields:
            logger.error("未获取到目标表格字段，迁移终止")
            self.migration_report["errors"].append("目标表格字段为空")
            return self.migration_report

        # 4. 建立字段映射
        logger.info("\n步骤 3/5: 建立字段映射关系")
        source_fields = list(source_data[0].keys()) if source_data else []
        field_mapping = self.map_fields(source_fields, target_fields)

        if not field_mapping:
            logger.error("字段映射失败，迁移终止")
            self.migration_report["errors"].append("字段映射失败")
            return self.migration_report

        # 5. 批量迁移数据
        logger.info("\n步骤 4/5: 批量迁移数据")
        logger.info(f"共 {len(source_data)} 行数据，每批 {batch_size} 行")

        total_success = 0
        total_failed = 0

        for i in range(0, len(source_data), batch_size):
            batch_data = source_data[i:i+batch_size]
            batch_num = i // batch_size + 1
            total_batches = (len(source_data) + batch_size - 1) // batch_size

            logger.info(f"\n处理第 {batch_num}/{total_batches} 批 (行 {i+1}-{min(i+batch_size, len(source_data))})")

            result = self.migrate_batch(table_config, batch_data, field_mapping, target_fields)
            total_success += result["success"]
            total_failed += result["failed"]

            logger.info(f"本批结果: 成功 {result['success']}, 失败 {result['failed']}")

        self.migration_report["migrated_rows"] = total_success
        self.migration_report["failed_rows"] = total_failed

        # 6. 验证迁移结果
        logger.info("\n步骤 5/5: 验证迁移结果")
        target_records = self.client.get_table_records(table_config, page_size=500)

        logger.info(f"目标表格当前记录数: {len(target_records)}")

        # 完成
        self.migration_report["end_time"] = datetime.now().isoformat()
        logger.info("\n" + "="*60)
        logger.info("迁移完成!")
        logger.info("="*60)
        logger.info(f"总计: {self.migration_report['total_rows']} 行")
        logger.info(f"成功: {self.migration_report['migrated_rows']} 行")
        logger.info(f"失败: {self.migration_report['failed_rows']} 行")

        if self.migration_report["errors"]:
            logger.warning(f"错误数: {len(self.migration_report['errors'])}")

        return self.migration_report

    def save_report(self, output_path: str):
        """保存迁移报告

        Args:
            output_path: 报告文件路径
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.migration_report, f, ensure_ascii=False, indent=2)

        logger.info(f"\n迁移报告已保存到: {output_path}")


def main():
    """主函数"""
    # 从环境变量获取配置
    from dotenv import load_dotenv
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    if not app_id or not app_secret:
        logger.error("请在 .env 文件中配置 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
        sys.exit(1)

    # 迁移配置
    SOURCE_WIKI_TOKEN = "IrCrwHYkpioSSOkhCvpcVvt6n0f"  # 从URL提取
    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    # 创建迁移器
    migrator = FeishuTableMigrator(app_id, app_secret)

    # 执行迁移
    report = migrator.migrate(
        source_wiki_token=SOURCE_WIKI_TOKEN,
        target_app_token=TARGET_APP_TOKEN,
        target_table_id=TARGET_TABLE_ID,
        target_view_id=TARGET_VIEW_ID,
        batch_size=50
    )

    # 保存报告
    report_path = f"Output/migration_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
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
