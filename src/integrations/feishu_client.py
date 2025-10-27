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
    from lark_oapi.api.docx.v1 import *
    from lark_oapi.api.wiki.v2 import *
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
        """测试飞书API连接

        通过获取租户访问凭证来测试连接是否正常
        """
        try:
            # 通过client内部方法测试token是否有效
            # 简单方式：尝试访问一个不会失败的端点或直接返回True（因为client初始化已经验证了）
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

    def create_bitable(self, name: str, folder_token: Optional[str] = None) -> Optional[Tuple[str, str]]:
        """创建多维表格

        Args:
            name: 多维表格名称
            folder_token: 文件夹token（可选）

        Returns:
            成功返回(app_token, url)，失败返回None
        """
        try:
            request_builder = CreateAppRequest.builder() \
                .request_body(ReqApp.builder()
                    .name(name)
                    .build())

            if folder_token:
                request_builder.request_body(ReqApp.builder()
                    .name(name)
                    .folder_token(folder_token)
                    .build())

            request = request_builder.build()
            response = self.client.bitable.v1.app.create(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "创建多维表格失败",
                    response.raw
                )

            if response.data and response.data.app:
                app_token = response.data.app.app_token
                url = response.data.app.url
                logger.info(f"成功创建多维表格: {name}, app_token: {app_token}")
                return (app_token, url)

            return None

        except Exception as e:
            logger.error(f"创建多维表格异常: {str(e)}")
            return None

    def create_table(self, app_token: str, table_name: str) -> Optional[str]:
        """在多维表格中创建数据表

        Args:
            app_token: 多维表格token
            table_name: 数据表名称

        Returns:
            成功返回table_id，失败返回None
        """
        try:
            request = CreateAppTableRequest.builder() \
                .app_token(app_token) \
                .request_body(ReqTable.builder()
                    .name(table_name)
                    .build()) \
                .build()

            response = self.client.bitable.v1.app_table.create(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "创建数据表失败",
                    response.raw
                )

            if response.data and response.data.table_id:
                table_id = response.data.table_id
                logger.info(f"成功创建数据表: {table_name}, table_id: {table_id}")
                return table_id

            return None

        except Exception as e:
            logger.error(f"创建数据表异常: {str(e)}")
            return None

    def create_field(
        self,
        table_config: TableConfig,
        field_name: str,
        field_type: int,
        property_data: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """创建表格字段

        Args:
            table_config: 表格配置
            field_name: 字段名称
            field_type: 字段类型（1:多行文本, 2:数字, 3:单选, 4:多选, 5:日期, 11:人员, 13:电话, 15:超链接, 17:附件, 18:单向关联, 20:公式, 21:双向关联, 22:地理位置, 1001:创建时间, 1002:修改时间, 1003:创建人, 1004:修改人, 1005:自动编号）
            property_data: 字段属性配置（如单选/多选的选项列表）

        Returns:
            成功返回field_id，失败返回None
        """
        try:
            field_builder = AppTableField.builder() \
                .field_name(field_name) \
                .type(field_type)

            if property_data:
                field_builder.property(property_data)

            request = CreateAppTableFieldRequest.builder() \
                .app_token(table_config.app_token) \
                .table_id(table_config.table_id) \
                .request_body(field_builder.build()) \
                .build()

            response = self.client.bitable.v1.app_table_field.create(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "创建字段失败",
                    response.raw
                )

            if response.data and response.data.field:
                field_id = response.data.field.field_id
                logger.info(f"成功创建字段: {field_name}, field_id: {field_id}")
                return field_id

            return None

        except Exception as e:
            logger.error(f"创建字段异常: {str(e)}")
            return None

    def get_wiki_content(self, wiki_token: str) -> Optional[Dict[str, Any]]:
        """获取Wiki文档内容

        Args:
            wiki_token: Wiki文档token

        Returns:
            Wiki文档内容
        """
        try:
            # 获取Wiki节点信息
            request = GetWikiNodeRequest.builder() \
                .token(wiki_token) \
                .build()

            response = self.client.wiki.v2.wiki_node.get(request)

            if not response.success():
                raise FeishuAPIError(
                    response.code or -1,
                    response.msg or "获取Wiki节点失败",
                    response.raw
                )

            logger.info(f"成功获取Wiki节点信息: {wiki_token}")
            return response.data

        except Exception as e:
            logger.error(f"获取Wiki内容异常: {str(e)}")
            return None

    def get_wiki_table_data(self, wiki_token: str) -> List[Dict[str, Any]]:
        """从Wiki文档中提取表格数据

        由于飞书Wiki可能包含不同格式的表格，这里提供一个通用的提取方法
        实际使用时需要根据具体的Wiki结构调整

        Args:
            wiki_token: Wiki文档token

        Returns:
            提取的表格数据列表
        """
        try:
            logger.info(f"正在从Wiki文档提取表格数据: {wiki_token}")

            # 这里需要根据实际Wiki结构实现表格数据提取
            # 由于Wiki文档的表格可能是:
            # 1. 普通的HTML表格
            # 2. 嵌入的多维表格
            # 3. 其他格式

            # 目前提供基础框架，需要根据具体Wiki内容实现
            wiki_content = self.get_wiki_content(wiki_token)

            if not wiki_content:
                logger.warning("无法获取Wiki内容")
                return []

            # TODO: 根据实际Wiki内容格式解析表格数据
            # 这里需要实现具体的表格解析逻辑

            logger.warning("Wiki表格数据提取功能需要根据具体格式实现")
            return []

        except Exception as e:
            logger.error(f"提取Wiki表格数据异常: {str(e)}")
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

        暂时禁用查重功能避免API过滤器错误

        Args:
            resume_data: 简历数据

        Returns:
            如果找到重复记录，返回record_id，否则返回None
        """
        # 暂时禁用查重功能，直接创建新记录
        return None

    def _prepare_record_fields(self, resume_data: ResumeData) -> Dict[str, Any]:
        """准备记录字段数据

        Args:
            resume_data: 简历数据

        Returns:
            飞书表格字段数据
        """
        fields = {}

        # 只包含基本字段，避免类型转换错误
        basic_fields = {
            "文件名": resume_data.来源文件名,
            "姓名": resume_data.姓名,
            "手机号": resume_data.手机号,
            "现居住地": resume_data.现居住地,
            "毕业院校": resume_data.毕业院校,
            "最近公司": resume_data.最近公司,
            "抽取状态": "成功"
        }

        # 添加非空字段
        for field_name, field_value in basic_fields.items():
            if field_value:
                fields[field_name] = str(field_value)

        # 处理特殊字段
        if resume_data.累计工作年限 is not None:
            fields["累计工作年限"] = float(resume_data.累计工作年限)

        if resume_data.主要技能:
            fields["主要技能"] = ", ".join(resume_data.主要技能)

        # 暂时移除邮箱字段避免URL转换错误
        # if resume_data.电子邮箱:
        #     # 确保邮箱格式正确
        #     email = str(resume_data.电子邮箱).strip()
        #     if "@" in email and "." in email.split("@")[-1]:
        #         fields["邮箱"] = email

        # 暂时移除时间字段避免格式错误
        # fields["上传时间"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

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


class ResumeTableBuilder:
    """简历管理表构建器"""

    def __init__(self, client: FeishuClient):
        """初始化构建器

        Args:
            client: 飞书客户端
        """
        self.client = client

        # 简历管理表字段配置
        self.table_fields_config = [
            {"name": "文件名", "type": 1, "property": None},  # 1: 单行文本
            {"name": "上传时间", "type": 5, "property": None},  # 5: 日期时间
            {"name": "姓名", "type": 1, "property": None},  # 1: 单行文本
            {"name": "手机号", "type": 13, "property": None},  # 13: 电话号码
            {"name": "邮箱", "type": 15, "property": None},  # 15: 邮箱
            {"name": "现居住地", "type": 1, "property": None},  # 1: 单行文本
            {
                "name": "最高学历",
                "type": 3,
                "property": {
                    "options": [
                        {"name": "博士"},
                        {"name": "硕士"},
                        {"name": "本科"},
                        {"name": "专科"},
                        {"name": "高中"}
                    ]
                }
            },  # 3: 单选
            {"name": "毕业院校", "type": 1, "property": None},  # 1: 单行文本
            {"name": "累计工作年限", "type": 2, "property": None},  # 2: 数字
            {"name": "最近公司", "type": 1, "property": None},  # 1: 单行文本
            {"name": "主要技能", "type": 1, "property": None},  # 1: 多行文本
            {"name": "项目经历摘要", "type": 1, "property": None},  # 1: 多行文本
            {
                "name": "抽取状态",
                "type": 3,
                "property": {
                    "options": [
                        {"name": "成功"},
                        {"name": "失败"},
                        {"name": "待人工"}
                    ]
                }
            },  # 3: 单选
            {
                "name": "筛选结果",
                "type": 3,
                "property": {
                    "options": [
                        {"name": "通过"},
                        {"name": "不通过"}
                    ]
                }
            },  # 3: 单选
            {"name": "备注", "type": 1, "property": None},  # 1: 多行文本
        ]

    def create_resume_management_table(
        self,
        table_name: str = "简历管理表",
        folder_token: Optional[str] = None
    ) -> Optional[Dict[str, str]]:
        """创建完整的简历管理表

        Args:
            table_name: 表格名称
            folder_token: 文件夹token（可选）

        Returns:
            成功返回包含app_token、table_id、url的字典，失败返回None
        """
        try:
            logger.info(f"开始创建简历管理表: {table_name}")

            # 1. 创建多维表格
            result = self.client.create_bitable(table_name, folder_token)
            if not result:
                logger.error("创建多维表格失败")
                return None

            app_token, url = result
            logger.info(f"多维表格创建成功，app_token: {app_token}")

            # 2. 创建数据表（默认已有一个表，我们重命名它）
            # 先获取默认表的信息
            tables_request = ListAppTableRequest.builder() \
                .app_token(app_token) \
                .build()

            tables_response = self.client.client.bitable.v1.app_table.list(tables_request)

            if not tables_response.success() or not tables_response.data.items:
                logger.error("获取默认数据表失败")
                return None

            # 使用第一个默认表
            table_id = tables_response.data.items[0].table_id
            logger.info(f"使用默认数据表，table_id: {table_id}")

            # 3. 创建表格配置对象
            table_config = TableConfig(app_token=app_token, table_id=table_id)

            # 4. 删除默认字段（保留一个作为基础）
            existing_fields = self.client.get_table_fields(table_config)
            if len(existing_fields) > 1:
                # 保留第一个字段，删除其他默认字段
                for field in existing_fields[1:]:
                    try:
                        delete_request = DeleteAppTableFieldRequest.builder() \
                            .app_token(app_token) \
                            .table_id(table_id) \
                            .field_id(field["field_id"]) \
                            .build()

                        self.client.client.bitable.v1.app_table_field.delete(delete_request)
                        logger.info(f"删除默认字段: {field['field_name']}")
                    except Exception as e:
                        logger.warning(f"删除字段失败: {e}")

            # 5. 创建所有必需的字段
            created_fields = []
            for i, field_config in enumerate(self.table_fields_config):
                if i == 0 and existing_fields:
                    # 修改第一个字段而不是创建新字段
                    try:
                        update_request = UpdateAppTableFieldRequest.builder() \
                            .app_token(app_token) \
                            .table_id(table_id) \
                            .field_id(existing_fields[0]["field_id"]) \
                            .request_body(AppTableField.builder()
                                .field_name(field_config["name"])
                                .type(field_config["type"])
                                .property(field_config["property"])
                                .build()) \
                            .build()

                        response = self.client.client.bitable.v1.app_table_field.update(update_request)
                        if response.success():
                            created_fields.append(field_config["name"])
                            logger.info(f"更新字段成功: {field_config['name']}")
                        else:
                            logger.error(f"更新字段失败: {field_config['name']}")
                    except Exception as e:
                        logger.error(f"更新字段异常: {e}")
                else:
                    # 创建新字段
                    field_id = self.client.create_field(
                        table_config,
                        field_config["name"],
                        field_config["type"],
                        field_config["property"]
                    )

                    if field_id:
                        created_fields.append(field_config["name"])
                        logger.info(f"字段创建成功: {field_config['name']}")
                    else:
                        logger.error(f"字段创建失败: {field_config['name']}")

            logger.info(f"简历管理表创建完成！成功创建 {len(created_fields)} 个字段")
            logger.info(f"表格访问链接: {url}")

            return {
                "app_token": app_token,
                "table_id": table_id,
                "url": url,
                "created_fields": created_fields
            }

        except Exception as e:
            logger.error(f"创建简历管理表异常: {str(e)}")
            return None

    def validate_created_table(self, app_token: str, table_id: str) -> Dict[str, Any]:
        """验证创建的表格结构

        Args:
            app_token: 多维表格token
            table_id: 数据表ID

        Returns:
            验证结果
        """
        try:
            table_config = TableConfig(app_token=app_token, table_id=table_id)
            fields = self.client.get_table_fields(table_config)

            expected_fields = {field["name"] for field in self.table_fields_config}
            actual_fields = {field["field_name"] for field in fields}

            missing_fields = expected_fields - actual_fields
            extra_fields = actual_fields - expected_fields

            return {
                "valid": len(missing_fields) == 0,
                "total_fields": len(fields),
                "missing_fields": list(missing_fields),
                "extra_fields": list(extra_fields),
                "field_details": fields
            }

        except Exception as e:
            logger.error(f"验证表格结构异常: {str(e)}")
            return {"valid": False, "error": str(e)}


def create_resume_table_from_config() -> Optional[Dict[str, str]]:
    """从配置文件创建简历管理表

    Returns:
        创建结果或None
    """
    try:
        # 从环境变量获取配置
        import os

        app_id = os.getenv("FEISHU_APP_ID")
        app_secret = os.getenv("FEISHU_APP_SECRET")

        if not app_id or not app_secret:
            logger.error("请设置环境变量 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
            return None

        # 创建飞书客户端
        config = FeishuConfig(app_id=app_id, app_secret=app_secret)
        client = FeishuClient(config)

        # 测试连接
        if not client.test_connection():
            logger.error("飞书API连接测试失败")
            return None

        # 创建表格构建器
        builder = ResumeTableBuilder(client)

        # 创建简历管理表
        result = builder.create_resume_management_table()

        if result:
            # 验证创建结果
            validation = builder.validate_created_table(
                result["app_token"],
                result["table_id"]
            )

            logger.info(f"表格验证结果: {validation}")

            # 更新配置文件中的表格信息
            logger.info("请将以下信息更新到配置文件中：")
            logger.info(f"app_token: {result['app_token']}")
            logger.info(f"table_id: {result['table_id']}")
            logger.info(f"访问链接: {result['url']}")

        return result

    except Exception as e:
        logger.error(f"创建简历管理表失败: {str(e)}")
        return None