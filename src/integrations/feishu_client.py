"""
飞书API集成客户端 - 使用官方lark-oapi SDK

基于飞书官方Python SDK实现多维表格操作功能。
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass

try:
    import lark_oapi as lark
    from lark_oapi.api.bitable.v1 import *
except ImportError:
    raise ImportError("请安装官方飞书SDK: pip install lark-oapi")

from ..models.resume_schema import ResumeData

logger = logging.getLogger(__name__)


@dataclass
class FeishuConfig:
    """飞书配置"""
    app_id: str
    app_secret: str
    log_level: lark.LogLevel = lark.LogLevel.WARNING


@dataclass
class TableConfig:
    """多维表格配置"""
    app_token: str
    table_id: str
    view_id: Optional[str] = None


class FeishuAPIError(Exception):
    """飞书API异常"""
    def __init__(self, code: int, message: str, response_data: Optional[Dict] = None):
        self.code = code
        self.message = message
        self.response_data = response_data
        super().__init__(f"飞书API错误 [{code}]: {message}")


class FeishuClient:
    """飞书API客户端 - 使用官方SDK"""

    def __init__(self, config: FeishuConfig):
        """初始化飞书客户端

        Args:
            config: 飞书配置对象
        """
        self.config = config
        self.client = self._init_client()

    def _init_client(self) -> lark.Client:
        """初始化飞书客户端"""
        try:
            client = lark.Client.builder() \
                .app_id(self.config.app_id) \
                .app_secret(self.config.app_secret) \
                .log_level(self.config.log_level) \
                .build()

            logger.info("飞书客户端初始化成功")
            return client

        except Exception as e:
            logger.error(f"飞书客户端初始化失败: {str(e)}")
            raise

    def test_connection(self) -> bool:
        """测试飞书API连接"""
        try:
            # 测试获取应用信息（这里改用获取表格列表来测试连接）
            request = GetAppRequest.builder().build()
            response = self.client.bitable.v1.app.get(request)

            if not response.success():
                logger.error(f"飞书连接测试失败: {response.code} - {response.msg}")
                return False

            logger.info("飞书API连接测试成功")
            return True

        except Exception as e:
            logger.error(f"飞书连接测试异常: {str(e)}")
            return False

    def get_table_records(
        self,
        table_config: TableConfig,
        filter_condition: Optional[str] = None,
        page_size: int = 20
    ) -> List[Dict[str, Any]]:
        """获取表格记录

        Args:
            table_config: 表格配置
            filter_condition: 过滤条件
            page_size: 每页记录数

        Returns:
            记录列表
        """
        try:
            request_builder = ListAppTableRecordRequest.builder() \
                .app_token(table_config.app_token) \
                .table_id(table_config.table_id) \
                .page_size(min(page_size, 500))  # 最大500条

            if filter_condition:
                request_builder.filter(filter_condition)

            if table_config.view_id:
                request_builder.view_id(table_config.view_id)

            request = request_builder.build()
            response = self.client.bitable.v1.app_table_record.list(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "获取表格记录失败",
                    response.raw
                )

            records = []
            if response.data and response.data.items:
                for item in response.data.items:
                    record = {
                        "record_id": item.record_id,
                        "fields": item.fields or {}
                    }
                    records.append(record)

            logger.info(f"成功获取 {len(records)} 条记录")
            return records

        except Exception as e:
            logger.error(f"获取表格记录异常: {str(e)}")
            return []

    def create_record(self, table_config: TableConfig, fields: Dict[str, Any]) -> Optional[str]:
        """创建新记录

        Args:
            table_config: 表格配置
            fields: 字段数据

        Returns:
            创建成功返回record_id，失败返回None
        """
        try:
            request = CreateAppTableRecordRequest.builder() \
                .app_token(table_config.app_token) \
                .table_id(table_config.table_id) \
                .request_body(AppTableRecord.builder()
                    .fields(fields)
                    .build()) \
                .build()

            response = self.client.bitable.v1.app_table_record.create(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "创建记录失败",
                    response.raw
                )

            record_id = response.data.record.record_id if response.data and response.data.record else None
            if record_id:
                logger.info(f"成功创建记录: {record_id}")

            return record_id

        except Exception as e:
            logger.error(f"创建记录异常: {str(e)}")
            return None

    def update_record(self, table_config: TableConfig, record_id: str, fields: Dict[str, Any]) -> bool:
        """更新记录

        Args:
            table_config: 表格配置
            record_id: 记录ID
            fields: 字段数据

        Returns:
            更新是否成功
        """
        try:
            request = UpdateAppTableRecordRequest.builder() \
                .app_token(table_config.app_token) \
                .table_id(table_config.table_id) \
                .record_id(record_id) \
                .request_body(AppTableRecord.builder()
                    .fields(fields)
                    .build()) \
                .build()

            response = self.client.bitable.v1.app_table_record.update(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "更新记录失败",
                    response.raw
                )

            logger.info(f"成功更新记录: {record_id}")
            return True

        except Exception as e:
            logger.error(f"更新记录异常: {str(e)}")
            return False

    def get_table_fields(self, table_config: TableConfig) -> List[Dict[str, Any]]:
        """获取表格字段信息

        Args:
            table_config: 表格配置

        Returns:
            字段信息列表
        """
        try:
            request = ListAppTableFieldRequest.builder() \
                .app_token(table_config.app_token) \
                .table_id(table_config.table_id) \
                .build()

            response = self.client.bitable.v1.app_table_field.list(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "获取表格字段失败",
                    response.raw
                )

            fields = []
            if response.data and response.data.items:
                for field in response.data.items:
                    fields.append({
                        "field_id": field.field_id,
                        "field_name": field.field_name,
                        "type": field.type,
                        "description": getattr(field, 'description', '')
                    })

            logger.info(f"获取到 {len(fields)} 个字段")
            return fields

        except Exception as e:
            logger.error(f"获取表格字段异常: {str(e)}")
            return []


class ResumeFeishuIntegration:
    """简历飞书集成"""

    def __init__(self, client: FeishuClient, table_config: TableConfig):
        """初始化简历飞书集成

        Args:
            client: 飞书客户端
            table_config: 表格配置
        """
        self.client = client
        self.table_config = table_config

        # 飞书表格字段映射
        self.field_mapping = {
            "文件名": "来源文件名",
            "姓名": "姓名",
            "手机号": "手机号",
            "邮箱": "电子邮箱",
            "现居住地": "现居住地",
            "最高学历": "最高学历",
            "毕业院校": "毕业院校",
            "累计工作年限": "累计工作年限",
            "最近公司": "最近公司",
            "主要技能": "主要技能",
            "项目经历摘要": "项目经历摘要",
            "抽取状态": "抽取状态",
            "上传时间": None  # 自动填充当前时间
        }

    def find_duplicate_record(self, resume_data: ResumeData) -> Optional[str]:
        """查找重复记录

        Args:
            resume_data: 简历数据

        Returns:
            如果找到重复记录，返回record_id，否则返回None
        """
        try:
            # 优先通过邮箱查找重复
            if resume_data.电子邮箱:
                filter_condition = f'邮箱 = "{resume_data.电子邮箱}"'
                records = self.client.get_table_records(self.table_config, filter_condition=filter_condition)
                if records:
                    return records[0]["record_id"]

            # 其次通过手机号查找
            if resume_data.手机号:
                filter_condition = f'手机号 = "{resume_data.手机号}"'
                records = self.client.get_table_records(self.table_config, filter_condition=filter_condition)
                if records:
                    return records[0]["record_id"]

            # 最后通过文件名查找
            if resume_data.来源文件名:
                filter_condition = f'文件名 = "{resume_data.来源文件名}"'
                records = self.client.get_table_records(self.table_config, filter_condition=filter_condition)
                if records:
                    return records[0]["record_id"]

            return None

        except Exception as e:
            logger.error(f"查找重复记录异常: {str(e)}")
            return None

    def _prepare_record_fields(self, resume_data: ResumeData) -> Dict[str, Any]:
        """准备记录字段数据

        Args:
            resume_data: 简历数据

        Returns:
            飞书表格字段数据
        """
        fields = {}

        # 映射简历字段到飞书表格字段
        for feishu_field, resume_field in self.field_mapping.items():
            if resume_field is None:
                continue

            value = getattr(resume_data, resume_field, None)
            if value is not None:
                # 处理特殊字段类型
                if feishu_field == "主要技能" and isinstance(value, list):
                    # 技能列表转为文本
                    fields[feishu_field] = ", ".join(value)
                elif feishu_field == "累计工作年限" and isinstance(value, (int, float)):
                    # 确保工作年限是数字类型
                    fields[feishu_field] = float(value)
                else:
                    fields[feishu_field] = str(value)

        # 添加上传时间
        fields["上传时间"] = int(datetime.now().timestamp() * 1000)  # 飞书时间戳格式

        return fields

    def upload_resume_data(self, resume_data_list: List[ResumeData]) -> Dict[str, Any]:
        """批量上传简历数据

        Args:
            resume_data_list: 简历数据列表

        Returns:
            上传结果统计
        """
        result = {
            "total": len(resume_data_list),
            "created": 0,
            "updated": 0,
            "failed": 0,
            "errors": []
        }

        for i, resume_data in enumerate(resume_data_list):
            try:
                # 查找是否存在重复记录
                duplicate_record_id = self.find_duplicate_record(resume_data)
                fields = self._prepare_record_fields(resume_data)

                if duplicate_record_id:
                    # 更新现有记录
                    if self.client.update_record(self.table_config, duplicate_record_id, fields):
                        result["updated"] += 1
                    else:
                        result["failed"] += 1
                        result["errors"].append(f"更新记录失败: {resume_data.姓名 or f'第{i+1}条记录'}")
                else:
                    # 创建新记录
                    record_id = self.client.create_record(self.table_config, fields)
                    if record_id:
                        result["created"] += 1
                    else:
                        result["failed"] += 1
                        result["errors"].append(f"创建记录失败: {resume_data.姓名 or f'第{i+1}条记录'}")

            except Exception as e:
                result["failed"] += 1
                result["errors"].append(f"处理第{i+1}条记录异常: {str(e)}")
                logger.error(f"处理简历数据异常: {str(e)}")

        logger.info(f"批量上传完成: 创建{result['created']}条, 更新{result['updated']}条, 失败{result['failed']}条")
        return result

    def validate_table_structure(self) -> Tuple[bool, List[str]]:
        """验证表格结构是否符合要求

        Returns:
            (是否有效, 缺失字段列表)
        """
        try:
            # 获取表格字段信息
            fields = self.client.get_table_fields(self.table_config)

            # 检查必需字段
            existing_fields = {field["field_name"] for field in fields if field.get("field_name")}
            required_fields = set(self.field_mapping.keys())
            missing_fields = required_fields - existing_fields

            is_valid = len(missing_fields) == 0
            return is_valid, list(missing_fields)

        except Exception as e:
            logger.error(f"验证表格结构异常: {str(e)}")
            return False, [f"验证异常: {str(e)}"]

    def get_table_statistics(self) -> Dict[str, Any]:
        """获取表格统计信息"""
        try:
            records = self.client.get_table_records(self.table_config, page_size=500)

            stats = {
                "total_records": len(records),
                "extraction_status": {},
                "filter_status": {},
                "recent_uploads": 0
            }

            # 统计各种状态
            for record in records:
                fields = record.get("fields", {})

                # 抽取状态统计
                extraction_status = fields.get("抽取状态", "未知")
                stats["extraction_status"][extraction_status] = stats["extraction_status"].get(extraction_status, 0) + 1

                # 筛选状态统计（如果有的话）
                filter_status = fields.get("筛选结果", "未筛选")
                stats["filter_status"][filter_status] = stats["filter_status"].get(filter_status, 0) + 1

                # 最近上传统计（根据时间戳）
                upload_timestamp = fields.get("上传时间")
                if upload_timestamp:
                    try:
                        upload_time = datetime.fromtimestamp(int(upload_timestamp) / 1000)
                        if (datetime.now() - upload_time).days == 0:  # 今天上传的
                            stats["recent_uploads"] += 1
                    except (ValueError, TypeError):
                        pass

            return stats

        except Exception as e:
            logger.error(f"获取表格统计信息失败: {str(e)}")
            return {"error": str(e)}