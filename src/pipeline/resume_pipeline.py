"""
端到端简历处理管道

整合MinerU调用、字段提取、飞书集成等所有组件，提供完整的简历处理流程。
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import tempfile
import shutil

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.models.resume_schema import ResumeData, ProcessingResult
from src.extractors.resume_extractor import ResumeExtractor
from src.integrations.feishu_client import FeishuClient, FeishuConfig, TableConfig, ResumeFeishuIntegration
from config.config_manager import ConfigManager, SystemConfig

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('resume_processor.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class ResumePipelineError(Exception):
    """简历处理管道异常"""
    pass


class ResumeProcessingPipeline:
    """简历处理管道

    端到端的简历处理流程：
    1. 输入验证
    2. MinerU文档解析
    3. 字段提取
    4. 数据验证
    5. 飞书集成
    6. 结果报告
    """

    def __init__(self, config_file: Optional[str] = None):
        """初始化处理管道

        Args:
            config_file: 配置文件路径（可选）
        """
        # 加载配置
        self.config_manager = ConfigManager(config_file)
        self.config = self.config_manager.load_config()

        # 验证配置
        is_valid, errors = self.config_manager.validate_config(self.config)
        if not is_valid:
            logger.warning(f"配置验证失败: {', '.join(errors)}")

        # 初始化组件
        self.extractor = ResumeExtractor()
        self.feishu_client = None
        self.feishu_integration = None

        # 初始化飞书客户端（如果配置完整）
        if self.config.feishu.app_id and self.config.feishu.app_secret:
            self._init_feishu_client()

        # 临时目录
        self.temp_dir = self.config.processing.temp_dir or tempfile.mkdtemp(prefix="resume_pipeline_")

        logger.info("简历处理管道初始化完成")

    def _init_feishu_client(self):
        """初始化飞书客户端"""
        try:
            import lark_oapi as lark

            # 转换日志级别字符串到lark.LogLevel枚举
            log_level_map = {
                "DEBUG": lark.LogLevel.DEBUG,
                "INFO": lark.LogLevel.INFO,
                "WARN": lark.LogLevel.WARNING,
                "WARNING": lark.LogLevel.WARNING,
                "ERROR": lark.LogLevel.ERROR,
                "CRITICAL": lark.LogLevel.CRITICAL
            }
            log_level = log_level_map.get(self.config.feishu.log_level.upper(), lark.LogLevel.WARNING)

            feishu_config = FeishuConfig(
                app_id=self.config.feishu.app_id,
                app_secret=self.config.feishu.app_secret,
                log_level=log_level
            )

            table_config = TableConfig(
                app_token=self.config.table.app_token,
                table_id=self.config.table.table_id,
                view_id=self.config.table.view_id
            )

            self.feishu_client = FeishuClient(feishu_config)
            self.feishu_integration = ResumeFeishuIntegration(self.feishu_client, table_config)

            logger.info("飞书客户端初始化成功")

        except Exception as e:
            logger.error(f"飞书客户端初始化失败: {str(e)}")
            self.feishu_client = None
            self.feishu_integration = None

    def process_single_resume(
        self,
        input_file: str,
        upload_to_feishu: bool = True
    ) -> Dict[str, Any]:
        """处理单个简历文件

        Args:
            input_file: 输入简历文件路径
            upload_to_feishu: 是否上传到飞书

        Returns:
            处理结果详情
        """
        start_time = datetime.now()
        input_path = Path(input_file)

        result = {
            "filename": input_path.name,
            "success": False,
            "processing_time": 0.0,
            "extracted_data": None,
            "feishu_upload": None,
            "error": None,
            "warnings": []
        }

        try:
            logger.info(f"开始处理简历: {input_path.name}")

            # 1. 输入验证
            if not self._validate_input_file(input_path):
                raise ResumePipelineError(f"输入文件验证失败: {input_file}")

            # 2. 调用MinerU处理
            logger.info("调用MinerU进行文档解析...")
            mineru_output_dir = self._call_mineru(input_file)

            if not mineru_output_dir:
                raise ResumePipelineError("MinerU处理失败")

            # 3. 字段提取
            logger.info("提取简历字段...")
            extraction_result = self.extractor.extract_from_mineru_output(
                mineru_output_dir, input_path.name
            )

            if not extraction_result.success:
                raise ResumePipelineError(f"字段提取失败: {extraction_result.error_message}")

            result["extracted_data"] = extraction_result.resume_data
            result["success"] = True

            # 4. 数据质量检查
            quality_warnings = self._check_data_quality(extraction_result.resume_data)
            result["warnings"].extend(quality_warnings)

            # 5. 飞书集成（如果需要且配置完整）
            if upload_to_feishu and self.feishu_integration:
                logger.info("上传数据到飞书...")
                feishu_result = self._upload_to_feishu(extraction_result.resume_data)
                result["feishu_upload"] = feishu_result
            elif upload_to_feishu:
                result["warnings"].append("飞书未配置，跳过上传")

            processing_time = (datetime.now() - start_time).total_seconds()
            result["processing_time"] = processing_time

            logger.info(f"简历处理完成: {input_path.name} (耗时: {processing_time:.2f}秒)")

        except Exception as e:
            processing_time = (datetime.now() - start_time).total_seconds()
            result["processing_time"] = processing_time
            result["error"] = str(e)
            logger.error(f"处理简历失败: {input_path.name} - {str(e)}")

        return result

    def process_batch_resumes(
        self,
        input_dir: str,
        output_dir: str,
        upload_to_feishu: bool = True,
        continue_on_error: bool = True
    ) -> Dict[str, Any]:
        """批量处理简历文件

        Args:
            input_dir: 输入目录
            output_dir: 输出目录
            upload_to_feishu: 是否上传到飞书
            continue_on_error: 是否在出错时继续处理

        Returns:
            批量处理结果
        """
        start_time = datetime.now()
        input_path = Path(input_dir)
        output_path = Path(output_dir)

        # 创建输出目录
        output_path.mkdir(parents=True, exist_ok=True)

        # 查找简历文件
        resume_files = self._find_resume_files(input_path)
        if not resume_files:
            raise ResumePipelineError(f"在 {input_dir} 中未找到简历文件")

        logger.info(f"找到 {len(resume_files)} 个简历文件")

        batch_result = {
            "input_dir": str(input_path),
            "output_dir": str(output_path),
            "total_files": len(resume_files),
            "success_count": 0,
            "failed_count": 0,
            "warning_count": 0,
            "processing_time": 0.0,
            "files": [],
            "feishu_summary": None,
            "summary": {}
        }

        # 处理每个文件
        successful_resumes = []

        for i, resume_file in enumerate(resume_files, 1):
            logger.info(f"[{i}/{len(resume_files)}] 处理: {resume_file.name}")

            file_result = self.process_single_resume(
                str(resume_file),
                upload_to_feishu=False  # 批量处理时单独上传
            )

            batch_result["files"].append(file_result)

            if file_result["success"]:
                batch_result["success_count"] += 1
                if file_result["extracted_data"]:
                    successful_resumes.append(file_result["extracted_data"])

                # 保存单个文件结果
                self._save_individual_result(file_result, output_path)

            else:
                batch_result["failed_count"] += 1
                if not continue_on_error:
                    logger.error("遇到错误，停止批量处理")
                    break

            if file_result["warnings"]:
                batch_result["warning_count"] += 1

        # 批量上传到飞书
        if upload_to_feishu and successful_resumes and self.feishu_integration:
            logger.info(f"批量上传 {len(successful_resumes)} 条记录到飞书...")
            feishu_results = self._batch_upload_to_feishu(successful_resumes)
            batch_result["feishu_summary"] = feishu_results

        # 生成汇总报告
        batch_result["processing_time"] = (datetime.now() - start_time).total_seconds()
        batch_result["summary"] = self._generate_batch_summary(batch_result)

        # 保存批量报告
        self._save_batch_report(batch_result, output_path)

        logger.info(f"批量处理完成: 成功 {batch_result['success_count']}, 失败 {batch_result['failed_count']}")

        return batch_result

    def _validate_input_file(self, file_path: Path) -> bool:
        """验证输入文件"""
        if not file_path.exists():
            logger.error(f"文件不存在: {file_path}")
            return False

        if not file_path.is_file():
            logger.error(f"不是文件: {file_path}")
            return False

        # 检查文件扩展名
        valid_extensions = ['.pdf', '.docx', '.doc', '.jpg', '.jpeg', '.png', '.bmp']
        if file_path.suffix.lower() not in valid_extensions:
            logger.error(f"不支持的文件格式: {file_path.suffix}")
            return False

        # 检查文件大小（限制在50MB以内）
        file_size = file_path.stat().st_size
        if file_size > 50 * 1024 * 1024:  # 50MB
            logger.error(f"文件过大: {file_size / 1024 / 1024:.1f}MB")
            return False

        return True

    def _call_mineru(self, input_file: str) -> Optional[str]:
        """调用MinerU处理文件"""
        from src.cli.resume_commands import ResumeProcessor

        # 使用已有的ResumeProcessor
        processor = ResumeProcessor(self.temp_dir)
        try:
            result = processor._call_mineru(input_file, self.config.processing.mineru_method)
            return result
        except Exception as e:
            logger.error(f"MinerU调用失败: {str(e)}")
            return None

    def _find_resume_files(self, input_dir: Path) -> List[Path]:
        """查找简历文件"""
        extensions = ['.pdf', '.docx', '.doc', '.jpg', '.jpeg', '.png', '.bmp']
        files = []

        for ext in extensions:
            files.extend(input_dir.glob(f"*{ext}"))
            files.extend(input_dir.glob(f"*{ext.upper()}"))

        return sorted(files)

    def _check_data_quality(self, resume_data: ResumeData) -> List[str]:
        """检查数据质量"""
        warnings = []

        # 检查关键字段
        if not resume_data.姓名:
            warnings.append("未提取到姓名")
        if not resume_data.手机号:
            warnings.append("未提取到手机号")
        if not resume_data.电子邮箱:
            warnings.append("未提取到邮箱")

        # 检查数据完整性
        completion_score = resume_data.get_completion_score()
        if completion_score < 0.4:
            warnings.append(f"数据完整性较低: {completion_score:.1%}")
        elif completion_score < 0.7:
            warnings.append(f"数据完整性中等: {completion_score:.1%}")

        return warnings

    def _upload_to_feishu(self, resume_data: ResumeData) -> Dict[str, Any]:
        """上传单个简历到飞书"""
        try:
            feishu_data = resume_data.to_feishu_record()
            result = self.feishu_integration.upload_resume_data([feishu_data])
            return {
                "success": result["created"] + result["updated"] > 0,
                "created": result["created"],
                "updated": result["updated"],
                "error": result["errors"][0] if result["errors"] else None
            }
        except Exception as e:
            return {
                "success": False,
                "created": 0,
                "updated": 0,
                "error": str(e)
            }

    def _batch_upload_to_feishu(self, resume_list: List[ResumeData]) -> Dict[str, Any]:
        """批量上传到飞书"""
        try:
            feishu_data_list = [resume.to_feishu_record() for resume in resume_list]
            result = self.feishu_integration.upload_resume_data(feishu_data_list)
            return result
        except Exception as e:
            logger.error(f"批量上传飞书失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "total": len(resume_list),
                "created": 0,
                "updated": 0,
                "failed": len(resume_list)
            }

    def _save_individual_result(self, file_result: Dict[str, Any], output_dir: Path):
        """保存单个文件处理结果"""
        if not file_result["extracted_data"]:
            return

        filename_stem = Path(file_result["filename"]).stem

        # 保存JSON格式
        json_file = output_dir / f"{filename_stem}_extracted.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(
                file_result["extracted_data"].to_dict(),
                f, ensure_ascii=False, indent=2, default=str
            )

        # 保存飞书格式
        feishu_file = output_dir / f"{filename_stem}_feishu.json"
        with open(feishu_file, 'w', encoding='utf-8') as f:
            json.dump(
                file_result["extracted_data"].to_feishu_record(),
                f, ensure_ascii=False, indent=2, default=str
            )

    def _save_batch_report(self, batch_result: Dict[str, Any], output_dir: Path):
        """保存批量处理报告"""
        # JSON报告
        report_file = output_dir / "batch_processing_report.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(batch_result, f, ensure_ascii=False, indent=2, default=str)

        # CSV汇总
        csv_file = output_dir / "batch_summary.csv"
        import csv

        with open(csv_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'filename', 'success', 'completion_score', 'name', 'phone',
                'email', 'education', 'company', 'processing_time', 'warnings', 'error'
            ])
            writer.writeheader()

            for file_info in batch_result["files"]:
                extracted_data = file_info.get("extracted_data")
                row = {
                    'filename': file_info['filename'],
                    'success': '是' if file_info['success'] else '否',
                    'completion_score': f"{extracted_data.get_completion_score():.1%}" if extracted_data else "",
                    'name': extracted_data.姓名 if extracted_data else "",
                    'phone': extracted_data.手机号 if extracted_data else "",
                    'email': extracted_data.电子邮箱 if extracted_data else "",
                    'education': extracted_data.最高学历 if extracted_data else "",
                    'company': extracted_data.最近公司 if extracted_data else "",
                    'processing_time': f"{file_info['processing_time']:.2f}s",
                    'warnings': '; '.join(file_info.get('warnings', [])),
                    'error': file_info.get('error', '')
                }
                writer.writerow(row)

    def _generate_batch_summary(self, batch_result: Dict[str, Any]) -> Dict[str, Any]:
        """生成批量处理汇总"""
        return {
            "success_rate": batch_result["success_count"] / batch_result["total_files"] if batch_result["total_files"] > 0 else 0,
            "avg_processing_time": batch_result["processing_time"] / batch_result["total_files"] if batch_result["total_files"] > 0 else 0,
            "completion_scores": self._analyze_completion_scores(batch_result["files"]),
            "common_warnings": self._analyze_common_warnings(batch_result["files"]),
            "field_extraction_stats": self._analyze_field_extraction(batch_result["files"])
        }

    def _analyze_completion_scores(self, files: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析完整性评分"""
        scores = []
        for file_info in files:
            if file_info["success"] and file_info["extracted_data"]:
                scores.append(file_info["extracted_data"].get_completion_score())

        if not scores:
            return {"count": 0, "average": 0, "distribution": {}}

        return {
            "count": len(scores),
            "average": sum(scores) / len(scores),
            "distribution": {
                "high (>=70%)": len([s for s in scores if s >= 0.7]),
                "medium (40-70%)": len([s for s in scores if 0.4 <= s < 0.7]),
                "low (<40%)": len([s for s in scores if s < 0.4])
            }
        }

    def _analyze_common_warnings(self, files: List[Dict[str, Any]]) -> Dict[str, int]:
        """分析常见警告"""
        warning_counts = {}
        for file_info in files:
            for warning in file_info.get("warnings", []):
                warning_counts[warning] = warning_counts.get(warning, 0) + 1
        return warning_counts

    def _analyze_field_extraction(self, files: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
        """分析字段提取统计"""
        field_stats = {
            "姓名": {"extracted": 0, "total": 0},
            "手机号": {"extracted": 0, "total": 0},
            "电子邮箱": {"extracted": 0, "total": 0},
            "最高学历": {"extracted": 0, "total": 0},
            "最近公司": {"extracted": 0, "total": 0},
        }

        for file_info in files:
            if file_info["success"] and file_info["extracted_data"]:
                resume_data = file_info["extracted_data"]
                for field_name in field_stats.keys():
                    field_stats[field_name]["total"] += 1
                    value = getattr(resume_data, field_name, None)
                    if value:
                        field_stats[field_name]["extracted"] += 1

        return field_stats

    def cleanup(self):
        """清理临时文件"""
        try:
            if os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir)
                logger.info(f"清理临时目录: {self.temp_dir}")
        except Exception as e:
            logger.error(f"清理临时文件失败: {str(e)}")

    def test_configuration(self) -> Dict[str, Any]:
        """测试配置和连接"""
        test_results = {
            "config_valid": False,
            "feishu_connection": False,
            "table_access": False,
            "mineru_available": False,
            "errors": []
        }

        try:
            # 测试配置
            is_valid, errors = self.config_manager.validate_config(self.config)
            test_results["config_valid"] = is_valid
            if errors:
                test_results["errors"].extend(errors)

            # 测试飞书连接
            if self.feishu_client:
                try:
                    test_results["feishu_connection"] = self.feishu_client.test_connection()
                except Exception as e:
                    test_results["errors"].append(f"飞书连接失败: {str(e)}")

            # 测试表格访问
            if self.feishu_integration:
                try:
                    is_valid, missing_fields = self.feishu_integration.validate_table_structure()
                    test_results["table_access"] = is_valid
                    if missing_fields:
                        test_results["errors"].append(f"表格字段缺失: {', '.join(missing_fields)}")
                except Exception as e:
                    test_results["errors"].append(f"表格访问失败: {str(e)}")

            # 测试MinerU
            try:
                import subprocess
                result = subprocess.run(["mineru", "--help"], capture_output=True, timeout=10)
                test_results["mineru_available"] = result.returncode == 0
            except Exception as e:
                test_results["errors"].append(f"MinerU不可用: {str(e)}")

        except Exception as e:
            test_results["errors"].append(f"配置测试失败: {str(e)}")

        return test_results


def create_pipeline(config_file: Optional[str] = None) -> ResumeProcessingPipeline:
    """创建简历处理管道实例

    Args:
        config_file: 配置文件路径

    Returns:
        处理管道实例
    """
    return ResumeProcessingPipeline(config_file)