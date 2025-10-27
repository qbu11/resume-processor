"""
飞书表格简历批量处理器

从飞书多维表格中读取简历文件，使用MinerU解析，并将结果写回同一行
"""
import os
import sys
import json
import logging
import tempfile
import requests
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

# 添加项目路径
sys.path.insert(0, 'src')

try:
    import lark_oapi as lark
    from lark_oapi.api.bitable.v1 import *
    from lark_oapi.api.drive.v1 import *
except ImportError:
    print("请安装官方飞书SDK: pip install lark-oapi")
    sys.exit(1)

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class FeishuResumeProcessor:
    """飞书表格简历处理器"""

    def __init__(self, app_id: str, app_secret: str, app_token: str, table_id: str):
        """初始化处理器

        Args:
            app_id: 飞书应用ID
            app_secret: 飞书应用密钥
            app_token: 多维表格token
            table_id: 数据表ID
        """
        self.app_id = app_id
        self.app_secret = app_secret
        self.app_token = app_token
        self.table_id = table_id

        # 初始化飞书客户端
        self.client = self._init_client()

        # 简历字段映射到"未命名"列
        self.field_mapping = {
            "姓名": "未命名_1",
            "手机号": "未命名_2",
            "电子邮箱": "未命名_3",
            "现居住地": "未命名_4",
            "最高学历": "未命名_5",
            "毕业院校": "未命名_6",
            "累计工作年限": "未命名_7",
            "最近公司": "未命名_8",
            "主要技能": "未命名_9",
            "项目经历": "未命名_10",
            "处理状态": "未命名_11",
            "处理时间": "未命名_12",
            "错误信息": "未命名_13",
        }

    def _init_client(self) -> lark.Client:
        """初始化飞书客户端"""
        client = lark.Client.builder() \
            .app_id(self.app_id) \
            .app_secret(self.app_secret) \
            .log_level(lark.LogLevel.WARNING) \
            .build()
        logger.info("飞书客户端初始化成功")
        return client

    def get_records_with_resume(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取包含简历文件的记录

        Args:
            limit: 最多获取的记录数

        Returns:
            记录列表
        """
        logger.info(f"正在获取前 {limit} 条记录...")

        request = ListAppTableRecordRequest.builder() \
            .app_token(self.app_token) \
            .table_id(self.table_id) \
            .page_size(min(limit, 500)) \
            .build()

        response = self.client.bitable.v1.app_table_record.list(request)

        if not response.success():
            logger.error(f"获取记录失败: {response.msg}")
            return []

        records = []
        if response.data and response.data.items:
            for item in response.data.items:
                if item.fields and "简历文件" in item.fields:
                    resume_files = item.fields.get("简历文件")
                    if resume_files:  # 有简历文件
                        records.append({
                            "record_id": item.record_id,
                            "fields": item.fields
                        })

        logger.info(f"找到 {len(records)} 条包含简历文件的记录")
        return records

    def download_resume_file(self, file_token: str, file_name: str) -> Optional[str]:
        """下载简历文件到临时目录

        Args:
            file_token: 文件token
            file_name: 文件名

        Returns:
            下载的文件路径，失败返回None
        """
        try:
            # 使用飞书API下载文件
            request = DownloadMediaRequest.builder() \
                .file_key(file_token) \
                .build()

            response = self.client.drive.v1.media.download(request)

            if not response.success():
                logger.error(f"下载文件失败: {response.msg}")
                return None

            # 保存到临时目录
            temp_dir = tempfile.gettempdir()
            file_path = os.path.join(temp_dir, file_name)

            with open(file_path, 'wb') as f:
                f.write(response.file.read())

            logger.info(f"文件下载成功: {file_path}")
            return file_path

        except Exception as e:
            logger.error(f"下载文件异常: {str(e)}")
            return None

    def process_resume_with_mineru(self, file_path: str) -> Dict[str, Any]:
        """使用MinerU处理简历

        Args:
            file_path: 简历文件路径

        Returns:
            解析结果字典
        """
        try:
            import subprocess

            # 创建输出目录
            output_dir = os.path.join("Output", "feishu_batch")
            os.makedirs(output_dir, exist_ok=True)

            # 调用MinerU
            cmd = f'mineru -p "{file_path}" -o "{output_dir}"'
            logger.info(f"执行MinerU命令: {cmd}")

            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

            if result.returncode != 0:
                logger.error(f"MinerU处理失败: {result.stderr}")
                return {
                    "success": False,
                    "error": result.stderr
                }

            # 查找生成的JSON文件
            # MinerU输出格式: Output/uuid/filename/method/filename.json
            # 我们需要找到最新的输出

            # 简化版本：假设成功，从Markdown提取信息
            return {
                "success": True,
                "output_dir": output_dir
            }

        except Exception as e:
            logger.error(f"MinerU处理异常: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }

    def extract_resume_info(self, mineru_result: Dict[str, Any]) -> Dict[str, Any]:
        """从MinerU结果中提取简历信息

        Args:
            mineru_result: MinerU处理结果

        Returns:
            提取的简历信息
        """
        # TODO: 实现从MinerU输出中提取结构化信息
        # 这里暂时返回示例数据
        return {
            "姓名": "待提取",
            "手机号": "",
            "电子邮箱": "",
            "现居住地": "",
            "最高学历": "",
            "毕业院校": "",
            "累计工作年限": 0,
            "最近公司": "",
            "主要技能": "",
            "项目经历": "",
            "处理状态": "已处理",
            "处理时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def update_record(self, record_id: str, resume_info: Dict[str, Any]) -> bool:
        """更新记录，写入解析结果

        Args:
            record_id: 记录ID
            resume_info: 简历信息

        Returns:
            是否成功
        """
        try:
            # 映射字段名到表格列名
            fields = {}
            for key, value in resume_info.items():
                if key in self.field_mapping:
                    field_name = self.field_mapping[key]
                    # 转换为字符串，避免类型错误
                    if value is not None:
                        fields[field_name] = str(value)

            # 更新记录
            request = UpdateAppTableRecordRequest.builder() \
                .app_token(self.app_token) \
                .table_id(self.table_id) \
                .record_id(record_id) \
                .request_body(AppTableRecord.builder()
                    .fields(fields)
                    .build()) \
                .build()

            response = self.client.bitable.v1.app_table_record.update(request)

            if not response.success():
                logger.error(f"更新记录失败: {response.msg}")
                return False

            logger.info(f"成功更新记录: {record_id}")
            return True

        except Exception as e:
            logger.error(f"更新记录异常: {str(e)}")
            return False

    def process_single_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """处理单条记录

        Args:
            record: 记录数据

        Returns:
            处理结果
        """
        record_id = record["record_id"]
        fields = record["fields"]

        logger.info(f"正在处理记录: {record_id}")

        result = {
            "record_id": record_id,
            "success": False,
            "error": None
        }

        try:
            # 获取简历文件信息
            resume_files = fields.get("简历文件", [])
            if not resume_files:
                result["error"] = "没有简历文件"
                return result

            # 获取第一个文件
            file_info = resume_files[0]
            file_token = file_info.get("file_token")
            file_name = file_info.get("name", "resume.pdf")

            if not file_token:
                result["error"] = "无法获取文件token"
                return result

            logger.info(f"简历文件: {file_name}, token: {file_token}")

            # 下载文件
            file_path = self.download_resume_file(file_token, file_name)
            if not file_path:
                result["error"] = "文件下载失败"
                return result

            # 使用MinerU处理
            mineru_result = self.process_resume_with_mineru(file_path)
            if not mineru_result.get("success"):
                result["error"] = f"MinerU处理失败: {mineru_result.get('error')}"
                # 仍然更新处理状态
                self.update_record(record_id, {
                    "处理状态": "失败",
                    "错误信息": result["error"],
                    "处理时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
                return result

            # 提取简历信息
            resume_info = self.extract_resume_info(mineru_result)

            # 写回表格
            if self.update_record(record_id, resume_info):
                result["success"] = True
                logger.info(f"记录 {record_id} 处理完成")
            else:
                result["error"] = "更新记录失败"

            # 清理临时文件
            try:
                os.remove(file_path)
            except:
                pass

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"处理记录异常: {str(e)}")

        return result

    def process_batch(self, limit: int = 10) -> Dict[str, Any]:
        """批量处理记录

        Args:
            limit: 处理记录数量限制

        Returns:
            处理统计结果
        """
        logger.info(f"开始批量处理，限制 {limit} 条")

        # 获取记录
        records = self.get_records_with_resume(limit)

        stats = {
            "total": len(records),
            "success": 0,
            "failed": 0,
            "errors": []
        }

        # 逐条处理
        for i, record in enumerate(records, 1):
            logger.info(f"处理进度: {i}/{len(records)}")

            result = self.process_single_record(record)

            if result["success"]:
                stats["success"] += 1
            else:
                stats["failed"] += 1
                stats["errors"].append({
                    "record_id": result["record_id"],
                    "error": result["error"]
                })

        logger.info(f"批量处理完成: 成功 {stats['success']}, 失败 {stats['failed']}")

        # 保存处理报告
        report_path = os.path.join("Output", f"batch_process_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)

        logger.info(f"处理报告已保存: {report_path}")

        return stats


def main():
    """主函数"""
    # 配置信息
    app_id = 'cli_a870d0b51439100d'
    app_secret = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
    app_token = 'UxY8byQnGaufHusM87pcgmZ2nmb'
    table_id = 'tbl1peqv1uGZyayI'

    # 创建处理器
    processor = FeishuResumeProcessor(app_id, app_secret, app_token, table_id)

    # 测试：处理前3条记录
    stats = processor.process_batch(limit=3)

    print("\n" + "=" * 80)
    print("批量处理完成！")
    print(f"总计: {stats['total']}")
    print(f"成功: {stats['success']}")
    print(f"失败: {stats['failed']}")

    if stats['errors']:
        print("\n错误详情:")
        for error in stats['errors']:
            print(f"  - {error['record_id']}: {error['error']}")
    print("=" * 80)


if __name__ == "__main__":
    main()
