"""
飞书电子表格简历批量处理器

从飞书电子表格中读取简历文件，使用MinerU解析，并将结果写回同一行
"""
import os
import sys
import json
import logging
import tempfile
import requests
import subprocess
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import glob

# 加载环境变量
load_dotenv()

# 导入Claude提取器
try:
    from claude_extractor import ClaudeExtractor
except ImportError:
    # 如果直接导入失败，尝试从当前目录导入
    sys.path.insert(0, os.path.dirname(__file__))
    from claude_extractor import ClaudeExtractor

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 飞书配置
APP_ID = 'cli_a870d0b51439100d'
APP_SECRET = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
BASE_URL = "https://open.feishu.cn/open-apis"

# 电子表格配置
SPREADSHEET_TOKEN = "ZvYissq5khBkkStwMzrcBrj3nde"
SHEET_ID = "ppyDFs"


class FeishuSpreadsheetProcessor:
    """飞书电子表格简历处理器"""

    def __init__(self):
        """初始化处理器"""
        self.app_id = APP_ID
        self.app_secret = APP_SECRET
        self.spreadsheet_token = SPREADSHEET_TOKEN
        self.sheet_id = SHEET_ID
        self.access_token = None
        self.token_expire_time = 0  # Token过期时间戳

        # 表头列索引（从0开始）
        self.RESUME_COL = 2  # 第3列：简历
        self.POSITION_COL = 3  # 第4列：意向岗位
        self.CITY_COL = 4  # 第5列：意向城市

        # 结果写入的列（从第6列开始，索引5）
        self.RESULT_START_COL = 5

        # 字段映射到列索引
        self.result_fields = [
            "姓名",           # 列6 (索引5)
            "手机号",         # 列7
            "电子邮箱",       # 列8
            "现居住地",       # 列9
            "最高学历",       # 列10
            "毕业院校",       # 列11
            "累计工作年限",    # 列12
            "最近公司",       # 列13
            "主要技能",       # 列14
            "项目经历",       # 列15
            "处理状态",       # 列16
            "处理时间",       # 列17
            "错误信息"        # 列18
        ]

        # 初始化Claude提取器
        self.claude_extractor = None
        try:
            api_key = os.getenv("CLAUDE_API_KEY")
            base_url = os.getenv("CLAUDE_BASE_URL")
            model = os.getenv("CLAUDE_MODEL", "claude-4-5-sonnet-20250912")

            if api_key and base_url:
                self.claude_extractor = ClaudeExtractor(api_key, base_url, model)
                logger.info("Claude提取器初始化成功")
            else:
                logger.warning("Claude API未配置，将使用基础提取模式")
        except Exception as e:
            logger.warning(f"Claude提取器初始化失败: {e}")

        # 置信度阈值
        self.confidence_threshold = 0.7

    def get_access_token(self) -> str:
        """获取访问token，自动刷新过期token"""
        import time

        # 如果token存在且未过期（提前5分钟刷新）
        if self.access_token and time.time() < (self.token_expire_time - 300):
            return self.access_token

        # 获取新token
        url = f"{BASE_URL}/auth/v3/tenant_access_token/internal"
        headers = {"Content-Type": "application/json; charset=utf-8"}
        data = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }

        response = requests.post(url, headers=headers, json=data)
        result = response.json()

        if result.get("code") == 0:
            self.access_token = result.get("tenant_access_token")
            # Token有效期为2小时（7200秒）
            expire_seconds = result.get("expire", 7200)
            self.token_expire_time = time.time() + expire_seconds
            logger.info(f"成功获取访问token，有效期至 {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.token_expire_time))}")
            return self.access_token
        else:
            raise Exception(f"获取token失败: {result}")

    def get_rows(self, start_row: int, end_row: int) -> List[List[Any]]:
        """获取指定范围的行数据

        Args:
            start_row: 起始行号（从1开始）
            end_row: 结束行号（包含）

        Returns:
            行数据列表
        """
        import urllib.parse

        token = self.get_access_token()

        # 构造正确的range格式：sheet_id!A{start}:Z{end}
        range_str = f"{self.sheet_id}!A{start_row}:Z{end_row}"

        # URL编码range并作为路径参数
        range_encoded = urllib.parse.quote(range_str)
        url = f"{BASE_URL}/sheets/v2/spreadsheets/{self.spreadsheet_token}/values/{range_encoded}"
        headers = {"Authorization": f"Bearer {token}"}

        logger.info(f"读取API - Range: {range_str} (期望返回 {end_row - start_row + 1} 行)")

        response = requests.get(url, headers=headers)
        result = response.json()

        if result.get("code") == 0:
            values = result.get("data", {}).get("valueRange", {}).get("values", [])
            logger.info(f"读取成功 - 实际返回 {len(values)} 行数据")

            # 验证返回的行数是否正确
            expected_rows = end_row - start_row + 1
            if len(values) != expected_rows:
                logger.warning(f"⚠️ 行数不匹配！期望 {expected_rows} 行，实际返回 {len(values)} 行")

            return values
        else:
            logger.error(f"获取行数据失败: {result}")
            return []

    def update_row(self, row_num: int, values: List[Any]) -> bool:
        """更新指定行的数据

        Args:
            row_num: 行号（从1开始）
            values: 要更新的值列表（从结果列开始）

        Returns:
            是否成功
        """
        token = self.get_access_token()

        # 构造range：从结果开始列到结束
        start_col = chr(ord('A') + self.RESULT_START_COL)  # 'F'
        end_col = chr(ord('A') + self.RESULT_START_COL + len(values) - 1)
        range_str = f"{self.sheet_id}!{start_col}{row_num}:{end_col}{row_num}"

        logger.info(f"更新API - 行号: {row_num}, Range: {range_str}")

        url = f"{BASE_URL}/sheets/v2/spreadsheets/{self.spreadsheet_token}/values"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8"
        }

        data = {
            "valueRange": {
                "range": range_str,
                "values": [values]  # 必须是二维数组
            }
        }

        response = requests.put(url, headers=headers, json=data)
        result = response.json()

        if result.get("code") == 0:
            logger.info(f"✓ 成功更新第 {row_num} 行 (Range: {range_str})")
            return True
        else:
            logger.error(f"✗ 更新第 {row_num} 行失败: {result}")
            return False

    def download_file(self, file_token: str, file_name: str) -> Optional[str]:
        """下载简历文件

        Args:
            file_token: 文件token
            file_name: 文件名

        Returns:
            下载的文件路径，失败返回None
        """
        try:
            token = self.get_access_token()

            # 使用drive API下载文件
            url = f"{BASE_URL}/drive/v1/medias/{file_token}/download"
            headers = {"Authorization": f"Bearer {token}"}

            response = requests.get(url, headers=headers, stream=True)

            if response.status_code == 200:
                # 保存到临时目录
                temp_dir = tempfile.gettempdir()
                file_path = os.path.join(temp_dir, file_name)

                with open(file_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)

                logger.info(f"文件下载成功: {file_path}")
                return file_path
            else:
                logger.error(f"文件下载失败: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"下载文件异常: {str(e)}")
            return None

    def process_resume_with_mineru(self, file_path: str, resume_identifier: str = None) -> Dict[str, Any]:
        """使用MinerU处理简历

        Args:
            file_path: 简历文件路径
            resume_identifier: 简历唯一标识符（如行号或文件名）

        Returns:
            处理结果
        """
        try:
            # 为每个简历创建独立的输出目录
            import uuid
            if resume_identifier:
                # 使用提供的标识符
                unique_id = str(resume_identifier).replace(" ", "_").replace("/", "_")
            else:
                # 使用UUID确保唯一性
                unique_id = str(uuid.uuid4())[:8]

            # 从文件名提取基础名称
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            safe_base_name = "".join(c if c.isalnum() or c in ('-', '_') else '_' for c in base_name)

            # 创建独立的输出目录：Output/feishu_batch/{identifier}_{filename}
            output_dir = os.path.join("Output", "feishu_batch", f"{unique_id}_{safe_base_name}")
            os.makedirs(output_dir, exist_ok=True)

            logger.info(f"为简历创建独立输出目录: {output_dir}")

            # 调用MinerU - 输出到独立目录
            cmd = f'mineru -p "{file_path}" -o "{output_dir}"'
            logger.info(f"执行MinerU: {cmd}")

            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=300)

            if result.returncode != 0:
                return {"success": False, "error": result.stderr}

            # 返回成功状态和独立输出目录
            return {"success": True, "output_dir": output_dir}

        except subprocess.TimeoutExpired:
            return {"success": False, "error": "MinerU处理超时"}
        except Exception as e:
            logger.error(f"MinerU处理异常: {str(e)}")
            return {"success": False, "error": str(e)}

    def extract_resume_info(self, mineru_result: Dict[str, Any]) -> Dict[str, Any]:
        """从MinerU结果提取简历信息

        Args:
            mineru_result: MinerU处理结果，包含：
                - success: bool - 是否成功
                - output_dir: str - 输出目录
                - error: str - 错误信息（可选）

        Returns:
            简历信息字典，包含13个字段：
            {
                "姓名": str,
                "手机号": str,
                "电子邮箱": str,
                "现居住地": str,
                "最高学历": str,
                "毕业院校": str,
                "累计工作年限": str,
                "最近公司": str,
                "主要技能": str,
                "项目经历": str,
                "处理状态": str,  # "成功"/"待人工"/"失败"
                "处理时间": str,  # YYYY-MM-DD HH:MM:SS
                "错误信息": str
            }
        """
        # 初始化返回结果
        result = {
            "姓名": "",
            "手机号": "",
            "电子邮箱": "",
            "现居住地": "",
            "最高学历": "",
            "毕业院校": "",
            "累计工作年限": "",
            "最近公司": "",
            "主要技能": "",
            "项目经历": "",
            "处理状态": "失败",
            "处理时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "错误信息": ""
        }

        try:
            # 检查MinerU是否成功
            if not mineru_result.get("success"):
                result["错误信息"] = mineru_result.get("error", "MinerU处理失败")
                result["处理状态"] = "失败"
                return result

            output_dir = mineru_result.get("output_dir")
            if not output_dir or not os.path.exists(output_dir):
                result["错误信息"] = "输出目录不存在"
                result["处理状态"] = "失败"
                return result

            # 查找MinerU生成的Markdown文件
            markdown_file = self._find_markdown_file(output_dir)

            if not markdown_file:
                result["错误信息"] = "未找到Markdown文件"
                result["处理状态"] = "失败"
                return result

            # 读取Markdown内容
            with open(markdown_file, 'r', encoding='utf-8') as f:
                markdown_text = f.read()

            logger.info(f"读取Markdown文件: {markdown_file} ({len(markdown_text)} 字符)")

            # 使用Claude提取信息
            if self.claude_extractor:
                extracted_data = self.claude_extractor.extract_from_markdown(markdown_text)

                if "error" in extracted_data:
                    result["错误信息"] = extracted_data["error"]
                    result["处理状态"] = "待人工"
                    logger.warning(f"Claude提取失败: {extracted_data['error']}")
                    return result

                # 提取字段和置信度
                fields = extracted_data.get("fields", {})
                confidence = extracted_data.get("confidence", {})

                # 只写入高置信度字段
                has_low_confidence = False
                for field_name in ["姓名", "手机号", "电子邮箱", "现居住地",
                                   "最高学历", "毕业院校", "累计工作年限",
                                   "最近公司", "主要技能", "项目经历"]:
                    value = fields.get(field_name)
                    conf = confidence.get(field_name, 0)

                    if conf >= self.confidence_threshold and value:
                        result[field_name] = str(value) if value else ""
                    elif conf > 0 and conf < self.confidence_threshold:
                        has_low_confidence = True
                        logger.info(f"{field_name} 置信度不足: {conf:.2f}")

                # 设置处理状态
                extracted_fields = ["姓名", "手机号", "电子邮箱", "现居住地",
                                   "最高学历", "毕业院校", "累计工作年限",
                                   "最近公司", "主要技能", "项目经历"]
                extracted_count = sum(1 for f in extracted_fields if result[f])
                if extracted_count >= 6:  # 至少提取了6个字段
                    result["处理状态"] = "成功"
                elif has_low_confidence or extracted_count >= 3:
                    result["处理状态"] = "待人工"
                    result["错误信息"] = "部分字段置信度不足"
                else:
                    result["处理状态"] = "待人工"
                    result["错误信息"] = "提取字段过少"

                logger.info(f"提取完成: {extracted_count}/10 个字段, 状态: {result['处理状态']}")

            else:
                # Claude提取器未初始化，使用基础模式
                result["处理状态"] = "待人工"
                result["错误信息"] = "Claude API未配置，需人工处理"
                logger.warning("Claude提取器未配置，跳过智能提取")

        except Exception as e:
            logger.error(f"提取简历信息异常: {str(e)}")
            result["处理状态"] = "失败"
            result["错误信息"] = f"提取异常: {str(e)}"

        return result

    def _find_markdown_file(self, output_dir: str) -> Optional[str]:
        """查找MinerU生成的Markdown文件

        MinerU输出结构:
        output_dir/
            {uuid}/
                {filename}/
                    auto/ (或 txt/, ocr/, vlm/)
                        {filename}.md

        Args:
            output_dir: MinerU输出目录

        Returns:
            Markdown文件路径，未找到返回None
        """
        try:
            # 使用glob递归查找所有.md文件
            pattern = os.path.join(output_dir, "**", "*.md")
            md_files = glob.glob(pattern, recursive=True)

            if md_files:
                # 返回最新的文件
                md_files.sort(key=os.path.getmtime, reverse=True)
                logger.info(f"找到 {len(md_files)} 个Markdown文件，使用最新的")
                return md_files[0]

            logger.warning(f"在 {output_dir} 中未找到Markdown文件")
            return None

        except Exception as e:
            logger.error(f"查找Markdown文件异常: {e}")
            return None

    def process_single_row(self, row_num: int, row_data: List[Any]) -> Dict[str, Any]:
        """处理单行数据

        Args:
            row_num: 行号（从1开始，表头是第1行）
            row_data: 行数据

        Returns:
            处理结果
        """
        logger.info(f"=" * 80)
        logger.info(f"开始处理第 {row_num} 行（表头是第1行）")
        logger.info(f"=" * 80)

        result = {"row": row_num, "success": False, "error": None}

        try:
            # 检查是否有简历文件
            if len(row_data) <= self.RESUME_COL:
                result["error"] = "没有简历列"
                logger.warning(f"第 {row_num} 行：没有简历列")
                return result

            resume_cell = row_data[self.RESUME_COL]

            # 简历列是附件数组
            if not resume_cell or not isinstance(resume_cell, list) or len(resume_cell) == 0:
                result["error"] = "没有简历文件"
                logger.warning(f"第 {row_num} 行：没有简历文件")
                return result

            # 获取第一个附件
            attachment = resume_cell[0]
            if not isinstance(attachment, dict):
                result["error"] = "简历格式错误"
                logger.error(f"第 {row_num} 行：简历格式错误")
                return result

            file_token = attachment.get("fileToken")
            file_name = attachment.get("text", "resume.pdf")

            if not file_token:
                result["error"] = "无法获取文件token"
                logger.error(f"第 {row_num} 行：无法获取文件token")
                return result

            logger.info(f"第 {row_num} 行 - 简历文件: {file_name}")
            logger.info(f"第 {row_num} 行 - 文件token: {file_token}")

            # 下载文件
            file_path = self.download_file(file_token, file_name)
            if not file_path:
                result["error"] = "文件下载失败"
                logger.error(f"第 {row_num} 行：文件下载失败")
                # 更新处理状态
                self.update_row(row_num, ["", "", "", "", "", "", "", "", "", "", "下载失败", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "文件下载失败"])
                return result

            logger.info(f"第 {row_num} 行：文件下载成功，开始MinerU处理")

            # 使用MinerU处理 - 传递行号作为唯一标识符
            resume_identifier = f"row{row_num}"
            mineru_result = self.process_resume_with_mineru(file_path, resume_identifier)

            logger.info(f"第 {row_num} 行：MinerU处理完成，开始信息提取")

            # 提取简历信息
            resume_info = self.extract_resume_info(mineru_result)

            # 如果MinerU失败，更新错误信息
            if not mineru_result.get("success"):
                resume_info["处理状态"] = "失败"
                resume_info["错误信息"] = mineru_result.get("error", "处理失败")

            # 准备更新值
            update_values = [resume_info.get(field, "") for field in self.result_fields]

            logger.info(f"第 {row_num} 行：准备写回数据")
            logger.info(f"第 {row_num} 行 - 处理状态: {resume_info.get('处理状态')}")
            logger.info(f"第 {row_num} 行 - 姓名: {resume_info.get('姓名')}")

            # 写回表格 - 关键：确保写入到同一行
            logger.info(f"第 {row_num} 行：正在写入数据到第 {row_num} 行...")
            if self.update_row(row_num, update_values):
                result["success"] = True
                logger.info(f"✓ 第 {row_num} 行处理完成并成功写回第 {row_num} 行")
            else:
                result["error"] = "更新记录失败"
                logger.error(f"✗ 第 {row_num} 行：更新记录失败")

            # 清理临时文件
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except:
                pass

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"第 {row_num} 行异常: {str(e)}")

        return result

    def process_batch(self, start_row: int = 2, limit: int = 10) -> Dict[str, Any]:
        """批量处理

        Args:
            start_row: 起始行号（默认从第2行开始，跳过表头）
            limit: 处理行数限制

        Returns:
            处理统计
        """
        logger.info(f"开始批量处理，从第 {start_row} 行开始，限制 {limit} 行")

        end_row = start_row + limit - 1

        # 获取数据
        rows = self.get_rows(start_row, end_row)

        if not rows:
            logger.warning("没有获取到数据")
            return {"total": 0, "success": 0, "failed": 0, "errors": []}

        stats = {
            "total": len(rows),
            "success": 0,
            "failed": 0,
            "errors": []
        }

        # 逐行处理
        for i, row_data in enumerate(rows):
            actual_row_num = start_row + i
            logger.info(f"处理进度: {i+1}/{len(rows)}")

            result = self.process_single_row(actual_row_num, row_data)

            if result["success"]:
                stats["success"] += 1
            else:
                stats["failed"] += 1
                stats["errors"].append({
                    "row": result["row"],
                    "error": result["error"]
                })

        logger.info(f"批量处理完成: 成功 {stats['success']}, 失败 {stats['failed']}")

        # 保存处理报告
        report_path = os.path.join("Output", f"spreadsheet_process_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)

        logger.info(f"处理报告已保存: {report_path}")

        return stats


def main():
    """主函数"""
    print("="*80)
    print("飞书电子表格简历批量处理器")
    print("="*80)

    # 创建处理器
    processor = FeishuSpreadsheetProcessor()

    # 测试：处理第2-4行（3条记录）
    stats = processor.process_batch(start_row=2, limit=3)

    print("\\n" + "="*80)
    print("批量处理完成！")
    print(f"总计: {stats['total']}")
    print(f"成功: {stats['success']}")
    print(f"失败: {stats['failed']}")

    if stats['errors']:
        print("\\n错误详情:")
        for error in stats['errors']:
            print(f"  - 第{error['row']}行: {error['error']}")
    print("="*80)


if __name__ == "__main__":
    main()
