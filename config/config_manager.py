"""
简历处理系统配置模块

提供配置文件管理和验证功能。
"""

import os
import yaml
import json
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger(__name__)


@dataclass
class FeishuConfig:
    """飞书配置"""
    app_id: str = ""
    app_secret: str = ""
    log_level: str = "WARN"  # 日志级别: DEBUG, INFO, WARN, ERROR


@dataclass
class TableConfig:
    """表格配置"""
    app_token: str = ""  # 多维表格的app_token
    table_id: str = ""   # 数据表ID
    view_id: str = ""    # 视图ID（可选）


@dataclass
class ProcessingConfig:
    """处理配置"""
    mineru_method: str = "auto"  # MinerU处理方法: auto/txt/ocr/vlm
    batch_size: int = 100        # 批处理大小
    output_formats: list = None  # 输出格式
    temp_dir: str = ""           # 临时目录


@dataclass
class SystemConfig:
    """完整系统配置"""
    feishu: FeishuConfig
    table: TableConfig
    processing: ProcessingConfig

    def __post_init__(self):
        if self.processing.output_formats is None:
            self.processing.output_formats = ["json", "feishu"]


class ConfigManager:
    """配置管理器"""

    def __init__(self, config_file: Optional[str] = None):
        self.config_file = config_file or self._get_default_config_path()
        self.config: Optional[SystemConfig] = None

    def _get_default_config_path(self) -> str:
        """获取默认配置文件路径"""
        # 优先级：当前目录 > 用户目录 > 项目配置目录
        possible_paths = [
            "./resume_config.yaml",
            os.path.expanduser("~/.resume_processor/config.yaml"),
            "./config/resume_config.yaml"
        ]

        for path in possible_paths:
            if os.path.exists(path):
                return path

        # 如果都不存在，返回用户目录路径（将创建）
        return os.path.expanduser("~/.resume_processor/config.yaml")

    def load_config(self) -> SystemConfig:
        """加载配置文件"""
        if not os.path.exists(self.config_file):
            logger.warning(f"配置文件不存在: {self.config_file}")
            return self._create_default_config()

        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)

            if not config_data:
                logger.warning("配置文件为空")
                return self._create_default_config()

            # 创建配置对象
            feishu_config = FeishuConfig(**config_data.get('feishu', {}))
            table_config = TableConfig(**config_data.get('table', {}))
            processing_config = ProcessingConfig(**config_data.get('processing', {}))

            self.config = SystemConfig(
                feishu=feishu_config,
                table=table_config,
                processing=processing_config
            )

            logger.info(f"成功加载配置文件: {self.config_file}")
            return self.config

        except Exception as e:
            logger.error(f"加载配置文件失败: {str(e)}")
            return self._create_default_config()

    def save_config(self, config: SystemConfig) -> bool:
        """保存配置文件"""
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)

            # 转换为字典
            config_dict = {
                'feishu': asdict(config.feishu),
                'table': asdict(config.table),
                'processing': asdict(config.processing)
            }

            # 写入文件
            with open(self.config_file, 'w', encoding='utf-8') as f:
                yaml.dump(config_dict, f, default_flow_style=False, allow_unicode=True, indent=2)

            logger.info(f"配置文件保存成功: {self.config_file}")
            return True

        except Exception as e:
            logger.error(f"保存配置文件失败: {str(e)}")
            return False

    def _create_default_config(self) -> SystemConfig:
        """创建默认配置"""
        config = SystemConfig(
            feishu=FeishuConfig(),
            table=TableConfig(),
            processing=ProcessingConfig()
        )

        # 如果配置文件不存在，创建模板
        if not os.path.exists(self.config_file):
            self.save_config(config)

        return config

    def validate_config(self, config: SystemConfig) -> tuple[bool, list[str]]:
        """验证配置有效性"""
        errors = []

        # 验证飞书配置
        if not config.feishu.app_id:
            errors.append("飞书 app_id 未配置")
        if not config.feishu.app_secret:
            errors.append("飞书 app_secret 未配置")

        # 验证表格配置
        if not config.table.app_token:
            errors.append("多维表格 app_token 未配置")
        if not config.table.table_id:
            errors.append("数据表 table_id 未配置")

        # 验证处理配置
        valid_methods = ["auto", "txt", "ocr", "vlm"]
        if config.processing.mineru_method not in valid_methods:
            errors.append(f"无效的 mineru_method: {config.processing.mineru_method}")

        is_valid = len(errors) == 0
        return is_valid, errors

    def get_config(self) -> SystemConfig:
        """获取当前配置"""
        if self.config is None:
            self.config = self.load_config()
        return self.config

    def update_feishu_config(self, app_id: str, app_secret: str) -> bool:
        """更新飞书配置"""
        config = self.get_config()
        config.feishu.app_id = app_id
        config.feishu.app_secret = app_secret
        return self.save_config(config)

    def update_table_config(self, app_token: str, table_id: str, view_id: str = "") -> bool:
        """更新表格配置"""
        config = self.get_config()
        config.table.app_token = app_token
        config.table.table_id = table_id
        config.table.view_id = view_id
        return self.save_config(config)


def load_config_from_env() -> SystemConfig:
    """从环境变量加载配置"""
    import lark_oapi as lark

    # 转换日志级别字符串到lark.LogLevel枚举
    log_level_str = os.getenv("FEISHU_LOG_LEVEL", "WARNING").upper()
    log_level_map = {
        "DEBUG": lark.LogLevel.DEBUG,
        "INFO": lark.LogLevel.INFO,
        "WARN": lark.LogLevel.WARNING,
        "WARNING": lark.LogLevel.WARNING,
        "ERROR": lark.LogLevel.ERROR,
        "CRITICAL": lark.LogLevel.CRITICAL
    }
    log_level = log_level_map.get(log_level_str, lark.LogLevel.WARNING)

    feishu_config = FeishuConfig(
        app_id=os.getenv("FEISHU_APP_ID", ""),
        app_secret=os.getenv("FEISHU_APP_SECRET", ""),
        log_level=log_level_str
    )

    table_config = TableConfig(
        app_token=os.getenv("FEISHU_APP_TOKEN", ""),
        table_id=os.getenv("FEISHU_TABLE_ID", ""),
        view_id=os.getenv("FEISHU_VIEW_ID", "")
    )

    processing_config = ProcessingConfig(
        mineru_method=os.getenv("MINERU_METHOD", "auto"),
        batch_size=int(os.getenv("BATCH_SIZE", "100")),
        output_formats=os.getenv("OUTPUT_FORMATS", "json,feishu").split(","),
        temp_dir=os.getenv("TEMP_DIR", "")
    )

    return SystemConfig(
        feishu=feishu_config,
        table=table_config,
        processing=processing_config
    )