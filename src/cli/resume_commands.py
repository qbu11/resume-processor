"""
简历处理命令行工具

封装MinerU调用和后续的字段提取处理，提供简单易用的命令行接口。
"""

import os
import sys
import json
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional
import click
import time
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.models.resume_schema import ResumeData, ProcessingResult
from src.extractors.resume_extractor import ResumeExtractor


class ResumeProcessor:
    """简历处理器主类"""

    def __init__(self, temp_output_dir: Optional[str] = None):
        self.extractor = ResumeExtractor()
        self.temp_output_dir = temp_output_dir or tempfile.mkdtemp(prefix="resume_proc_")

    def process_resume(self, input_file: str, method: str = "auto") -> ProcessingResult:
        """处理单个简历文件

        Args:
            input_file: 输入简历文件路径
            method: MinerU处理方法 (auto/txt/ocr/vlm)

        Returns:
            ProcessingResult: 处理结果
        """
        start_time = time.time()
        input_path = Path(input_file)

        if not input_path.exists():
            return ProcessingResult(
                success=False,
                error_message=f"文件不存在: {input_file}",
                processing_time=time.time() - start_time
            )

        try:
            # 调用MinerU处理文件
            click.echo(f"正在使用MinerU处理: {input_path.name}")
            mineru_output_dir = self._call_mineru(input_file, method)

            if not mineru_output_dir:
                return ProcessingResult(
                    success=False,
                    error_message="MinerU处理失败",
                    processing_time=time.time() - start_time
                )

            click.echo(f"MinerU处理完成，输出目录: {mineru_output_dir}")

            # 提取简历字段
            click.echo("正在提取简历字段...")
            result = self.extractor.extract_from_mineru_output(
                mineru_output_dir, input_path.name
            )

            result.processing_time = time.time() - start_time
            return result

        except Exception as e:
            return ProcessingResult(
                success=False,
                error_message=f"处理过程中出错: {str(e)}",
                processing_time=time.time() - start_time
            )

    def process_batch(
        self,
        input_dir: str,
        output_dir: str,
        method: str = "auto",
        formats: List[str] = ["json"]
    ) -> Dict[str, Any]:
        """批量处理简历文件"""
        input_path = Path(input_dir)
        output_path = Path(output_dir)

        if not input_path.exists():
            raise ValueError(f"输入目录不存在: {input_dir}")

        output_path.mkdir(parents=True, exist_ok=True)

        # 查找简历文件
        resume_files = self._find_resume_files(input_path)
        if not resume_files:
            raise ValueError(f"在 {input_dir} 中未找到简历文件")

        click.echo(f"找到 {len(resume_files)} 个简历文件")

        # 处理统计
        results = {
            "total": len(resume_files),
            "success": 0,
            "failed": 0,
            "partial": 0,
            "files": []
        }

        # 逐个处理文件
        for i, resume_file in enumerate(resume_files, 1):
            click.echo(f"\n[{i}/{len(resume_files)}] 处理: {resume_file.name}")

            result = self.process_resume(str(resume_file), method)

            # 记录结果
            file_result = {
                "filename": resume_file.name,
                "success": result.success,
                "error": result.error_message,
                "processing_time": result.processing_time
            }

            if result.success and result.resume_data:
                # 根据完整性评分分类
                completion_score = result.resume_data.get_completion_score()
                if completion_score >= 0.7:
                    results["success"] += 1
                    file_result["status"] = "success"
                else:
                    results["partial"] += 1
                    file_result["status"] = "partial"

                file_result["completion_score"] = completion_score

                # 保存输出文件
                self._save_resume_data(
                    result.resume_data, output_path, resume_file.stem, formats
                )
            else:
                results["failed"] += 1
                file_result["status"] = "failed"

            results["files"].append(file_result)

        # 保存批处理报告
        self._save_batch_report(results, output_path)

        return results

    def _call_mineru(self, input_file: str, method: str = "auto") -> Optional[str]:
        """调用MinerU处理文件"""
        try:
            # 创建输出目录
            output_dir = os.path.join(self.temp_output_dir, f"mineru_{int(time.time())}")
            os.makedirs(output_dir, exist_ok=True)

            # 构建MinerU命令
            cmd = ["mineru", "-p", input_file, "-o", output_dir]

            # 添加方法参数
            if method != "auto":
                cmd.extend(["--method", method])

            # 执行命令
            click.echo(f"执行命令: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5分钟超时
            )

            if result.returncode != 0:
                click.echo(f"MinerU执行失败: {result.stderr}", err=True)
                return None

            # 查找输出目录
            return self._find_mineru_output_dir(output_dir)

        except subprocess.TimeoutExpired:
            click.echo("MinerU处理超时", err=True)
            return None
        except Exception as e:
            click.echo(f"调用MinerU时出错: {str(e)}", err=True)
            return None

    def _find_mineru_output_dir(self, base_output_dir: str) -> Optional[str]:
        """查找MinerU的实际输出目录"""
        base_path = Path(base_output_dir)

        # MinerU通常会创建嵌套的目录结构
        for path in base_path.rglob("*"):
            if path.is_dir():
                # 查找包含JSON文件的目录
                json_files = list(path.glob("*.json"))
                if any(f.name.endswith("_content_list.json") for f in json_files):
                    return str(path)

        # 如果没有找到，返回第一个子目录
        subdirs = [p for p in base_path.iterdir() if p.is_dir()]
        if subdirs:
            return str(subdirs[0])

        return str(base_path)

    def _find_resume_files(self, input_dir: Path) -> List[Path]:
        """查找简历文件"""
        resume_extensions = ['.pdf', '.docx', '.doc', '.jpg', '.jpeg', '.png', '.bmp']
        resume_files = []

        for ext in resume_extensions:
            resume_files.extend(input_dir.glob(f"*{ext}"))
            resume_files.extend(input_dir.glob(f"*{ext.upper()}"))

        return sorted(resume_files)

    def _save_resume_data(
        self,
        resume_data: ResumeData,
        output_dir: Path,
        filename_stem: str,
        formats: List[str]
    ):
        """保存简历数据到文件"""
        for format_type in formats:
            if format_type == "json":
                output_file = output_dir / f"{filename_stem}_extracted.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(resume_data.to_dict(), f, ensure_ascii=False, indent=2, default=str)

            elif format_type == "feishu":
                output_file = output_dir / f"{filename_stem}_feishu.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(resume_data.to_feishu_record(), f, ensure_ascii=False, indent=2, default=str)

            elif format_type == "csv":
                import csv
                output_file = output_dir / f"{filename_stem}_extracted.csv"
                feishu_data = resume_data.to_feishu_record()

                with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
                    writer = csv.DictWriter(f, fieldnames=feishu_data.keys())
                    writer.writeheader()
                    writer.writerow(feishu_data)

    def _save_batch_report(self, results: Dict[str, Any], output_dir: Path):
        """保存批处理报告"""
        report_file = output_dir / "batch_report.json"
        results["generated_at"] = datetime.now().isoformat()

        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)

        # 同时保存简化的CSV报告
        csv_file = output_dir / "batch_summary.csv"
        import csv

        with open(csv_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'filename', 'status', 'completion_score', 'processing_time', 'error'
            ])
            writer.writeheader()
            for file_info in results["files"]:
                writer.writerow({
                    'filename': file_info.get('filename'),
                    'status': file_info.get('status'),
                    'completion_score': file_info.get('completion_score', ''),
                    'processing_time': f"{file_info.get('processing_time', 0):.2f}s",
                    'error': file_info.get('error', '')
                })

    def cleanup(self):
        """清理临时文件"""
        try:
            if os.path.exists(self.temp_output_dir):
                shutil.rmtree(self.temp_output_dir)
        except Exception as e:
            click.echo(f"清理临时文件时出错: {str(e)}", err=True)


# CLI命令定义
@click.group()
def cli():
    """简历处理工具 - 基于MinerU的中文简历字段提取"""
    pass


@cli.command()
@click.option('-i', '--input', 'input_file', required=True, help='输入简历文件路径')
@click.option('-o', '--output', 'output_file', help='输出JSON文件路径（可选）')
@click.option('--method', default='auto', type=click.Choice(['auto', 'txt', 'ocr', 'vlm']),
              help='MinerU处理方法')
@click.option('--format', 'output_format', default='json',
              type=click.Choice(['json', 'feishu', 'csv']), help='输出格式')
def process(input_file: str, output_file: str, method: str, output_format: str):
    """处理单个简历文件"""
    processor = ResumeProcessor()

    try:
        result = processor.process_resume(input_file, method)

        if result.success and result.resume_data:
            click.echo(f"\n✅ 处理成功!")
            click.echo(f"   文件: {result.resume_data.来源文件名}")
            click.echo(f"   姓名: {result.resume_data.姓名 or '未识别'}")
            click.echo(f"   手机: {result.resume_data.手机号 or '未识别'}")
            click.echo(f"   邮箱: {result.resume_data.电子邮箱 or '未识别'}")
            click.echo(f"   学历: {result.resume_data.最高学历 or '未识别'}")
            click.echo(f"   公司: {result.resume_data.最近公司 or '未识别'}")
            click.echo(f"   完整性: {result.resume_data.get_completion_score():.1%}")
            click.echo(f"   耗时: {result.processing_time:.2f}秒")

            # 保存输出文件
            if output_file:
                output_path = Path(output_file)
            else:
                input_path = Path(input_file)
                output_path = input_path.parent / f"{input_path.stem}_extracted.{output_format}"

            if output_format == "json":
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(result.resume_data.to_dict(), f, ensure_ascii=False, indent=2, default=str)
            elif output_format == "feishu":
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(result.resume_data.to_feishu_record(), f, ensure_ascii=False, indent=2, default=str)
            elif output_format == "csv":
                import csv
                feishu_data = result.resume_data.to_feishu_record()
                with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
                    writer = csv.DictWriter(f, fieldnames=feishu_data.keys())
                    writer.writeheader()
                    writer.writerow(feishu_data)

            click.echo(f"   输出: {output_path}")

        else:
            click.echo(f"\n❌ 处理失败: {result.error_message}")
            click.echo(f"   耗时: {result.processing_time:.2f}秒")
            sys.exit(1)

    finally:
        processor.cleanup()


@cli.command()
@click.option('-i', '--input-dir', required=True, help='输入简历目录')
@click.option('-o', '--output-dir', required=True, help='输出目录')
@click.option('--method', default='auto', type=click.Choice(['auto', 'txt', 'ocr', 'vlm']),
              help='MinerU处理方法')
@click.option('--format', 'formats', multiple=True, default=['json'],
              type=click.Choice(['json', 'feishu', 'csv']), help='输出格式（可多选）')
def batch(input_dir: str, output_dir: str, method: str, formats: List[str]):
    """批量处理简历文件"""
    processor = ResumeProcessor()

    try:
        click.echo(f"开始批量处理简历...")
        click.echo(f"输入目录: {input_dir}")
        click.echo(f"输出目录: {output_dir}")
        click.echo(f"处理方法: {method}")
        click.echo(f"输出格式: {', '.join(formats)}")

        results = processor.process_batch(input_dir, output_dir, method, list(formats))

        # 显示处理结果
        click.echo(f"\n📊 批量处理完成!")
        click.echo(f"   总计: {results['total']} 个文件")
        click.echo(f"   成功: {results['success']} 个")
        click.echo(f"   部分: {results['partial']} 个")
        click.echo(f"   失败: {results['failed']} 个")
        click.echo(f"   报告: {output_dir}/batch_report.json")

        if results['failed'] > 0:
            click.echo(f"\n⚠️  {results['failed']} 个文件处理失败:")
            for file_info in results['files']:
                if file_info['status'] == 'failed':
                    click.echo(f"   - {file_info['filename']}: {file_info['error']}")

    except Exception as e:
        click.echo(f"❌ 批量处理失败: {str(e)}", err=True)
        sys.exit(1)
    finally:
        processor.cleanup()


@cli.command()
@click.option('-f', '--file', 'file_path', required=True, help='简历数据JSON文件路径')
def validate(file_path: str):
    """验证提取的简历数据"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        resume_data = ResumeData(**data)

        click.echo(f"✅ 数据验证通过!")
        click.echo(f"   文件: {resume_data.来源文件名}")
        click.echo(f"   完整性评分: {resume_data.get_completion_score():.1%}")
        click.echo(f"   抽取状态: {resume_data.抽取状态}")

        # 显示字段完整情况
        click.echo(f"\n📋 字段完整情况:")
        fields = [
            ('姓名', resume_data.姓名),
            ('手机号', resume_data.手机号),
            ('邮箱', resume_data.电子邮箱),
            ('居住地', resume_data.现居住地),
            ('学历', resume_data.最高学历),
            ('院校', resume_data.毕业院校),
            ('工作年限', resume_data.累计工作年限),
            ('最近公司', resume_data.最近公司),
        ]

        for field_name, field_value in fields:
            status = "✅" if field_value else "❌"
            click.echo(f"   {status} {field_name}: {field_value or '未提取'}")

        click.echo(f"\n   🔧 技能数量: {len(resume_data.主要技能)}")
        click.echo(f"   📁 项目数量: {len(resume_data.项目经历)}")

    except Exception as e:
        click.echo(f"❌ 验证失败: {str(e)}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    cli()