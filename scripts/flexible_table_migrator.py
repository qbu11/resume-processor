#!/usr/bin/env python3
"""
飞书表格迁移脚本 - 支持手动配置源表格
将源多维表格的数据迁移到目标多维表格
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


class FlexibleTableMigrator:
    """灵活的飞书表格迁移器"""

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
            "source_table": None,
            "target_table": None,
            "total_rows": 0,
            "migrated_rows": 0,
            "failed_rows": 0,
            "errors": []
        }

    def get_table_data(self, table_config: TableConfig, max_records: int = 1000) -> List[Dict[str, Any]]:
        """获取表格所有数据

        Args:
            table_config: 表格配置
            max_records: 最大记录数

        Returns:
            所有记录数据
        """
        logger.info(f"获取表格数据: {table_config.app_token}/{table_config.table_id}")

        all_records = []
        page_size = 100
        page_token = None

        while len(all_records) < max_records:
            try:
                # 获取一页数据
                records = self.client.get_table_records(
                    table_config,
                    page_size=min(page_size, max_records - len(all_records))
                )

                if not records:
                    break

                all_records.extend(records)
                logger.info(f"已获取 {len(all_records)} 条记录")

                # 如果记录数少于请求数，说明已经到最后一页
                if len(records) < page_size:
                    break

            except Exception as e:
                logger.error(f"获取表格数据异常: {str(e)}")
                break

        logger.info(f"总共获取到 {len(all_records)} 条记录")
        return all_records

    def analyze_table_structure(self, table_config: TableConfig) -> Dict[str, Any]:
        """分析表格结构

        Args:
            table_config: 表格配置

        Returns:
            表格结构分析结果
        """
        logger.info(f"分析表格结构...")

        # 获取字段信息
        fields = self.client.get_table_fields(table_config)

        # 获取样本数据
        sample_records = self.client.get_table_records(table_config, page_size=5)

        structure = {
            "fields": fields,
            "field_count": len(fields),
            "sample_records": sample_records,
            "sample_count": len(sample_records)
        }

        logger.info(f"表格结构: {structure['field_count']} 个字段, {structure['sample_count']} 条样本记录")

        return structure

    def create_field_mapping(
        self,
        source_fields: List[Dict[str, Any]],
        target_fields: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Any]]:
        """创建字段映射

        Args:
            source_fields: 源表格字段
            target_fields: 目标表格字段

        Returns:
            字段映射字典
        """
        logger.info("创建字段映射...")

        # 创建目标字段映射
        target_field_map = {field['field_name']: field for field in target_fields}

        field_mapping = {}

        for source_field in source_fields:
            source_name = source_field['field_name']

            if source_name in target_field_map:
                # 直接匹配
                target_field = target_field_map[source_name]
                field_mapping[source_name] = {
                    "target_field": target_field,
                    "mapping_type": "direct",
                    "compatible": self._check_field_compatibility(source_field, target_field)
                }
                logger.info(f"  ✓ 直接映射: {source_name}")
            else:
                # 尝试模糊匹配
                best_match = self._find_best_field_match(source_name, target_fields)
                if best_match:
                    field_mapping[source_name] = {
                        "target_field": best_match,
                        "mapping_type": "fuzzy",
                        "compatible": self._check_field_compatibility(source_field, best_match)
                    }
                    logger.info(f"  ~ 模糊映射: {source_name} -> {best_match['field_name']}")
                else:
                    logger.warning(f"  ✗ 未找到匹配字段: {source_name}")

        return field_mapping

    def _find_best_field_match(self, source_name: str, target_fields: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """寻找最佳字段匹配"""
        # 简单的相似度匹配
        for target_field in target_fields:
            target_name = target_field['field_name']
            # 检查是否包含相同的关键词
            if any(keyword in target_name for keyword in source_name.split()) or \
               any(keyword in source_name for keyword in target_name.split()):
                return target_field
        return None

    def _check_field_compatibility(self, source_field: Dict[str, Any], target_field: Dict[str, Any]) -> bool:
        """检查字段兼容性"""
        source_type = source_field.get('type', 1)
        target_type = target_field.get('type', 1)

        # 基本类型兼容性检查
        compatible_types = {
            1: [1, 13, 15],  # 文本可以转换为电话、链接
            2: [2],          # 数字只能是数字
            3: [3],          # 单选只能是单选
            5: [5],          # 日期只能是日期
            17: [17],        # 附件只能是附件
        }

        return target_type in compatible_types.get(source_type, [source_type])

    def transform_record_data(
        self,
        source_record: Dict[str, Any],
        field_mapping: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """转换记录数据"""
        transformed_data = {}
        source_fields = source_record.get('fields', {})

        for source_field_name, field_info in field_mapping.items():
            if source_field_name not in source_fields:
                continue

            source_value = source_fields[source_field_name]
            if source_value is None or source_value == "":
                continue

            target_field = field_info['target_field']
            target_field_name = target_field['field_name']
            target_field_type = target_field.get('type', 1)

            try:
                # 根据目标字段类型转换值
                if target_field_type == 1:  # 文本
                    transformed_data[target_field_name] = str(source_value)
                elif target_field_type == 2:  # 数字
                    transformed_data[target_field_name] = float(source_value) if source_value else 0
                elif target_field_type == 3:  # 单选
                    transformed_data[target_field_name] = str(source_value)
                elif target_field_type == 5:  # 日期
                    transformed_data[target_field_name] = source_value
                elif target_field_type == 13:  # 电话
                    transformed_data[target_field_name] = str(source_value)
                elif target_field_type == 15:  # 链接
                    if isinstance(source_value, dict):
                        transformed_data[target_field_name] = source_value
                    else:
                        transformed_data[target_field_name] = {
                            "link": str(source_value),
                            "text": str(source_value)
                        }
                elif target_field_type == 17:  # 附件
                    transformed_data[target_field_name] = source_value
                else:
                    transformed_data[target_field_name] = str(source_value)

            except Exception as e:
                logger.warning(f"字段 {source_field_name} -> {target_field_name} 转换失败: {str(e)}")

        return transformed_data

    def migrate_data(
        self,
        source_config: TableConfig,
        target_config: TableConfig,
        batch_size: int = 50
    ) -> Dict[str, Any]:
        """执行数据迁移

        Args:
            source_config: 源表格配置
            target_config: 目标表格配置
            batch_size: 批处理大小

        Returns:
            迁移报告
        """
        logger.info("="*60)
        logger.info("开始飞书表格数据迁移")
        logger.info("="*60)

        # 记录配置信息
        self.migration_report["source_table"] = {
            "app_token": source_config.app_token,
            "table_id": source_config.table_id,
            "view_id": source_config.view_id
        }
        self.migration_report["target_table"] = {
            "app_token": target_config.app_token,
            "table_id": target_config.table_id,
            "view_id": target_config.view_id
        }

        try:
            # 1. 分析源表格结构
            logger.info("\n步骤 1/6: 分析源表格结构")
            source_structure = self.analyze_table_structure(source_config)
            source_fields = source_structure["fields"]

            # 2. 分析目标表格结构
            logger.info("\n步骤 2/6: 分析目标表格结构")
            target_structure = self.analyze_table_structure(target_config)
            target_fields = target_structure["fields"]

            # 3. 创建字段映射
            logger.info("\n步骤 3/6: 创建字段映射")
            field_mapping = self.create_field_mapping(source_fields, target_fields)

            if not field_mapping:
                raise Exception("无法创建字段映射")

            # 4. 获取源数据
            logger.info("\n步骤 4/6: 获取源表格数据")
            source_records = self.get_table_data(source_config)
            self.migration_report["total_rows"] = len(source_records)

            if not source_records:
                logger.warning("源表格没有数据")
                return self.migration_report

            # 5. 批量迁移数据
            logger.info(f"\n步骤 5/6: 批量迁移数据 (每批 {batch_size} 条)")

            success_count = 0
            failed_count = 0

            for i in range(0, len(source_records), batch_size):
                batch_records = source_records[i:i+batch_size]
                batch_num = i // batch_size + 1
                total_batches = (len(source_records) + batch_size - 1) // batch_size

                logger.info(f"\n处理第 {batch_num}/{total_batches} 批 (记录 {i+1}-{min(i+batch_size, len(source_records))})")

                for j, record in enumerate(batch_records):
                    try:
                        # 转换数据
                        transformed_data = self.transform_record_data(record, field_mapping)

                        if not transformed_data:
                            logger.warning(f"记录 {i+j+1} 转换后为空，跳过")
                            failed_count += 1
                            continue

                        # 创建记录
                        record_id = self.client.create_record(target_config, transformed_data)

                        if record_id:
                            success_count += 1
                            if (i+j+1) % 10 == 0:  # 每10条记录输出一次进度
                                logger.info(f"  已处理 {i+j+1}/{len(source_records)} 条记录")
                        else:
                            failed_count += 1
                            self.migration_report["errors"].append(f"记录 {i+j+1} 创建失败")

                    except Exception as e:
                        failed_count += 1
                        error_msg = f"记录 {i+j+1} 处理异常: {str(e)}"
                        logger.error(error_msg)
                        self.migration_report["errors"].append(error_msg)

            # 6. 验证结果
            logger.info("\n步骤 6/6: 验证迁移结果")
            target_records = self.client.get_table_records(target_config, page_size=10)
            logger.info(f"目标表格当前记录数: {len(target_records)}")

            # 更新报告
            self.migration_report["migrated_rows"] = success_count
            self.migration_report["failed_rows"] = failed_count
            self.migration_report["end_time"] = datetime.now().isoformat()

            # 输出结果
            logger.info("\n" + "="*60)
            logger.info("迁移完成!")
            logger.info("="*60)
            logger.info(f"源表格: {source_config.app_token}/{source_config.table_id}")
            logger.info(f"目标表格: {target_config.app_token}/{target_config.table_id}")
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

    def save_report(self, output_path: str):
        """保存迁移报告"""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.migration_report, f, ensure_ascii=False, indent=2)

        logger.info(f"迁移报告已保存到: {output_path}")


def main():
    """主函数"""
    from dotenv import load_dotenv
    load_dotenv()

    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    if not app_id or not app_secret:
        logger.error("请在 .env 文件中配置 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
        sys.exit(1)

    # 配置信息
    print("="*60)
    print("飞书表格迁移工具")
    print("="*60)

    # 请用户输入源表格信息
    print("\n请提供源表格信息:")
    print("可以提供完整URL，例如:")
    print("https://u6lb91ymjl.feishu.cn/base/SOURCE_APP_TOKEN?table=SOURCE_TABLE_ID&view=SOURCE_VIEW_ID")
    print("或者分别输入 app_token 和 table_id")

    source_input = input("\n源表格URL或app_token: ").strip()

    if source_input.startswith("https://"):
        # 解析URL
        try:
            import re
            url_pattern = r'https://[^/]+/base/([^?]+)\?table=([^&]+)(?:&view=([^&]+))?'
            match = re.match(url_pattern, source_input)
            if match:
                source_app_token = match.group(1)
                source_table_id = match.group(2)
                source_view_id = match.group(3) if match.group(3) else None
            else:
                logger.error("URL格式不正确")
                sys.exit(1)
        except Exception as e:
            logger.error(f"解析URL失败: {str(e)}")
            sys.exit(1)
    else:
        # 手动输入
        source_app_token = source_input
        source_table_id = input("源表格 table_id: ").strip()
        source_view_id = input("源表格 view_id (可选): ").strip() or None

    # 目标表格配置（已知）
    TARGET_APP_TOKEN = "UxY8byQnGaufHusM87pcgmZ2nmb"
    TARGET_TABLE_ID = "tbl1peqv1uGZyayI"
    TARGET_VIEW_ID = "vewK36RUT2"

    print(f"\n配置确认:")
    print(f"源表格: {source_app_token}/{source_table_id}")
    print(f"目标表格: {TARGET_APP_TOKEN}/{TARGET_TABLE_ID}")

    confirm = input("\n确认开始迁移? (y/N): ").strip().lower()
    if confirm != 'y':
        print("迁移已取消")
        sys.exit(0)

    # 创建迁移器
    migrator = FlexibleTableMigrator(app_id, app_secret)

    # 配置表格
    source_config = TableConfig(
        app_token=source_app_token,
        table_id=source_table_id,
        view_id=source_view_id
    )

    target_config = TableConfig(
        app_token=TARGET_APP_TOKEN,
        table_id=TARGET_TABLE_ID,
        view_id=TARGET_VIEW_ID
    )

    # 执行迁移
    report = migrator.migrate_data(source_config, target_config, batch_size=50)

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