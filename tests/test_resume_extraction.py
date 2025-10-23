"""
简历提取功能测试

测试各个组件的功能，包括字段提取、数据验证、飞书集成等。
"""

import unittest
import json
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import sys

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.models.resume_schema import (
    ResumeData, ProjectExperience, WorkExperience,
    EducationBackground, ProcessingResult
)
from src.extractors.resume_extractor import ResumeExtractor
from src.extractors.field_parsers.personal_info_parser import PersonalInfoParser
from src.integrations.feishu_client import FeishuClient, FeishuConfig, TableConfig


class TestResumeDataModel(unittest.TestCase):
    """测试简历数据模型"""

    def setUp(self):
        """测试初始化"""
        self.sample_resume_data = {
            "姓名": "张三",
            "手机号": "13812345678",
            "电子邮箱": "zhangsan@gmail.com",
            "现居住地": "上海市",
            "最高学历": "硕士",
            "毕业院校": "清华大学",
            "累计工作年限": 5.2,
            "最近公司": "某某科技有限公司",
            "主要技能": ["Python", "产品运营", "数据分析"],
            "来源文件名": "test_resume.pdf"
        }

    def test_resume_data_creation(self):
        """测试简历数据创建"""
        resume_data = ResumeData(**self.sample_resume_data)

        self.assertEqual(resume_data.姓名, "张三")
        self.assertEqual(resume_data.手机号, "13812345678")
        self.assertEqual(resume_data.电子邮箱, "zhangsan@gmail.com")
        self.assertEqual(len(resume_data.主要技能), 3)

    def test_phone_validation(self):
        """测试手机号验证"""
        # 有效手机号
        valid_data = self.sample_resume_data.copy()
        valid_data["手机号"] = "13812345678"
        resume_data = ResumeData(**valid_data)
        self.assertEqual(resume_data.手机号, "13812345678")

        # 无效手机号
        invalid_data = self.sample_resume_data.copy()
        invalid_data["手机号"] = "12345"
        resume_data = ResumeData(**invalid_data)
        self.assertIsNone(resume_data.手机号)

        # 带格式的手机号
        formatted_data = self.sample_resume_data.copy()
        formatted_data["手机号"] = "138-1234-5678"
        resume_data = ResumeData(**formatted_data)
        self.assertEqual(resume_data.手机号, "13812345678")

    def test_email_validation(self):
        """测试邮箱验证"""
        # 有效邮箱
        valid_data = self.sample_resume_data.copy()
        valid_data["电子邮箱"] = "test@gmail.com"
        resume_data = ResumeData(**valid_data)
        self.assertEqual(resume_data.电子邮箱, "test@gmail.com")

        # 无效邮箱
        invalid_data = self.sample_resume_data.copy()
        invalid_data["电子邮箱"] = "invalid_email"
        resume_data = ResumeData(**invalid_data)
        self.assertIsNone(resume_data.电子邮箱)

    def test_education_normalization(self):
        """测试学历标准化"""
        test_cases = [
            ("研究生", "硕士"),
            ("博士研究生", "博士"),
            ("大学本科", "本科"),
            ("大专", "专科"),
            ("中专", "高中")
        ]

        for input_education, expected_output in test_cases:
            data = self.sample_resume_data.copy()
            data["最高学历"] = input_education
            resume_data = ResumeData(**data)
            self.assertEqual(resume_data.最高学历, expected_output)

    def test_completion_score(self):
        """测试完整性评分"""
        # 完整数据
        complete_data = self.sample_resume_data.copy()
        resume_data = ResumeData(**complete_data)
        score = resume_data.get_completion_score()
        self.assertGreater(score, 0.7)

        # 不完整数据
        incomplete_data = {"来源文件名": "test.pdf"}
        resume_data = ResumeData(**incomplete_data)
        score = resume_data.get_completion_score()
        self.assertLess(score, 0.3)

    def test_feishu_record_conversion(self):
        """测试飞书记录转换"""
        resume_data = ResumeData(**self.sample_resume_data)
        feishu_record = resume_data.to_feishu_record()

        self.assertIn("文件名", feishu_record)
        self.assertIn("姓名", feishu_record)
        self.assertIn("手机号", feishu_record)
        self.assertEqual(feishu_record["姓名"], "张三")


class TestPersonalInfoParser(unittest.TestCase):
    """测试个人信息解析器"""

    def setUp(self):
        """测试初始化"""
        self.parser = PersonalInfoParser()

    def test_name_extraction(self):
        """测试姓名提取"""
        test_cases = [
            ("姓名：张三", "张三"),
            ("Name: 李四", "李四"),
            ("王五\n电话：13812345678", "王五"),
            ("简历\n\n赵六\n\n联系方式", "赵六")
        ]

        for text, expected_name in test_cases:
            extracted_name = self.parser.extract_name(text)
            self.assertEqual(extracted_name, expected_name)

    def test_phone_extraction(self):
        """测试手机号提取"""
        test_cases = [
            ("手机：13812345678", "13812345678"),
            ("Tel: 138-1234-5678", "13812345678"),
            ("联系电话 13812345678", "13812345678"),
            ("mobile: 138 1234 5678", "13812345678")
        ]

        for text, expected_phone in test_cases:
            extracted_phone = self.parser.extract_phone(text)
            self.assertEqual(extracted_phone, expected_phone)

    def test_email_extraction(self):
        """测试邮箱提取"""
        test_cases = [
            ("邮箱：test@gmail.com", "test@gmail.com"),
            ("Email: user@company.cn", "user@company.cn"),
            ("联系邮箱 someone@qq.com", "someone@qq.com")
        ]

        for text, expected_email in test_cases:
            extracted_email = self.parser.extract_email(text)
            self.assertEqual(extracted_email, expected_email)

    def test_invalid_inputs(self):
        """测试无效输入"""
        # 空文本
        self.assertIsNone(self.parser.extract_name(""))
        self.assertIsNone(self.parser.extract_phone(""))
        self.assertIsNone(self.parser.extract_email(""))

        # 无关文本
        irrelevant_text = "这是一段无关的文本，没有任何联系信息。"
        self.assertIsNone(self.parser.extract_name(irrelevant_text))
        self.assertIsNone(self.parser.extract_phone(irrelevant_text))
        self.assertIsNone(self.parser.extract_email(irrelevant_text))


class TestResumeExtractor(unittest.TestCase):
    """测试简历提取器"""

    def setUp(self):
        """测试初始化"""
        self.extractor = ResumeExtractor()
        self.test_dir = tempfile.mkdtemp()

        # 创建模拟的MinerU输出文件
        self.create_mock_mineru_output()

    def tearDown(self):
        """测试清理"""
        shutil.rmtree(self.test_dir)

    def create_mock_mineru_output(self):
        """创建模拟的MinerU输出"""
        # 模拟content_list.json
        content_list = [
            {
                "type": "text",
                "content": "张三\n\n手机：13812345678\n邮箱：zhangsan@gmail.com\n现居住地：上海市",
                "bbox": [100, 100, 400, 200],
                "page": 0
            },
            {
                "type": "text",
                "content": "教育背景\n清华大学 计算机科学与技术 硕士 2018.09-2021.06",
                "bbox": [100, 250, 400, 350],
                "page": 0
            },
            {
                "type": "text",
                "content": "工作经历\n某某科技有限公司 高级产品经理 2021.07-至今",
                "bbox": [100, 400, 400, 500],
                "page": 0
            },
            {
                "type": "text",
                "content": "项目经历\n用户增长平台 2023.01-2024.06 负责增长策略制定与数据监测",
                "bbox": [100, 550, 400, 650],
                "page": 0
            }
        ]

        content_list_file = Path(self.test_dir) / "resume_content_list.json"
        with open(content_list_file, 'w', encoding='utf-8') as f:
            json.dump(content_list, f, ensure_ascii=False, indent=2)

        # 模拟middle.json
        middle_json = {
            "pdf_info": {
                "page_no": 0,
                "height": 841,
                "width": 595,
                "preproc_blocks": [
                    {
                        "category_id": 0,
                        "poly": [[100, 100], [400, 100], [400, 200], [100, 200]],
                        "text": "张三",
                        "confidence": 0.95
                    }
                ]
            }
        }

        middle_file = Path(self.test_dir) / "resume_middle.json"
        with open(middle_file, 'w', encoding='utf-8') as f:
            json.dump(middle_json, f, ensure_ascii=False, indent=2)

    def test_extract_from_mineru_output(self):
        """测试从MinerU输出提取"""
        result = self.extractor.extract_from_mineru_output(self.test_dir, "test_resume.pdf")

        self.assertTrue(result.success)
        self.assertIsNotNone(result.resume_data)

        resume_data = result.resume_data
        self.assertEqual(resume_data.姓名, "张三")
        self.assertEqual(resume_data.手机号, "13812345678")
        self.assertEqual(resume_data.电子邮箱, "zhangsan@gmail.com")
        self.assertEqual(resume_data.现居住地, "上海市")

    def test_missing_files(self):
        """测试缺失文件的情况"""
        empty_dir = tempfile.mkdtemp()
        try:
            result = self.extractor.extract_from_mineru_output(empty_dir, "test.pdf")
            self.assertFalse(result.success)
            self.assertIn("未找到MinerU输出文件", result.error_message)
        finally:
            shutil.rmtree(empty_dir)


class TestFeishuIntegration(unittest.TestCase):
    """测试飞书集成"""

    def setUp(self):
        """测试初始化"""
        self.config = FeishuConfig(
            app_id="test_app_id",
            app_secret="test_app_secret"
        )

        self.table_config = TableConfig(
            app_token="test_app_token",
            table_id="test_table_id"
        )

    @patch('src.integrations.feishu_client.lark.Client')
    def test_feishu_client_init(self, mock_client_class):
        """测试飞书客户端初始化"""
        # 模拟客户端构建器
        mock_builder = Mock()
        mock_client_instance = Mock()
        mock_builder.app_id.return_value = mock_builder
        mock_builder.app_secret.return_value = mock_builder
        mock_builder.log_level.return_value = mock_builder
        mock_builder.build.return_value = mock_client_instance

        mock_client_class.builder.return_value = mock_builder

        from src.integrations.feishu_client import FeishuClient, FeishuConfig

        config = FeishuConfig(
            app_id="test_app_id",
            app_secret="test_app_secret"
        )

        client = FeishuClient(config)
        self.assertEqual(client.config.app_id, "test_app_id")
        self.assertEqual(client.config.app_secret, "test_app_secret")

    @patch('src.integrations.feishu_client.lark.Client')
    def test_get_tenant_access_token(self, mock_client_class):
        """测试获取访问令牌"""
        # 模拟客户端和响应
        mock_client_instance = Mock()
        mock_builder = Mock()
        mock_builder.app_id.return_value = mock_builder
        mock_builder.app_secret.return_value = mock_builder
        mock_builder.log_level.return_value = mock_builder
        mock_builder.build.return_value = mock_client_instance
        mock_client_class.builder.return_value = mock_builder

        # 模拟test_connection方法
        mock_client_instance.test_connection.return_value = True

        from src.integrations.feishu_client import FeishuClient, FeishuConfig

        config = FeishuConfig(
            app_id="test_app_id",
            app_secret="test_app_secret"
        )

        client = FeishuClient(config)
        # 测试连接而不是获取token
        result = client.test_connection()
        self.assertTrue(result)

    def test_resume_data_to_feishu_format(self):
        """测试简历数据转换为飞书格式"""
        from src.integrations.feishu_client import ResumeFeishuIntegration, FeishuClient, TableConfig

        # 模拟飞书客户端
        mock_client = Mock()
        table_config = TableConfig(
            app_token="test_app_token",
            table_id="test_table_id"
        )

        integration = ResumeFeishuIntegration(mock_client, table_config)

        resume_data = ResumeData(
            姓名="张三",
            手机号="13812345678",
            电子邮箱="zhangsan@gmail.com",
            最高学历="硕士",
            毕业院校="清华大学",
            最近公司="某某科技有限公司",
            累计工作年限=5.2,
            主要技能=["Python", "产品运营"],
            来源文件名="test_resume.pdf"
        )

        feishu_record = integration._prepare_record_fields(resume_data)

        self.assertEqual(feishu_record["姓名"], "张三")
        self.assertEqual(feishu_record["手机号"], "13812345678")
        self.assertEqual(feishu_record["邮箱"], "zhangsan@gmail.com")
        self.assertEqual(feishu_record["最高学历"], "硕士")
        self.assertEqual(feishu_record["累计工作年限"], 5.2)
        self.assertIn("Python", feishu_record["主要技能"])


class TestIntegration(unittest.TestCase):
    """集成测试"""

    def setUp(self):
        """测试初始化"""
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        """测试清理"""
        shutil.rmtree(self.test_dir)

    def create_test_config(self):
        """创建测试配置"""
        config_content = {
            "feishu": {
                "app_id": "test_app_id",
                "app_secret": "test_app_secret"
            },
            "table": {
                "app_token": "test_app_token",
                "table_id": "test_table_id"
            },
            "processing": {
                "mineru_method": "auto",
                "batch_size": 100,
                "output_formats": ["json", "feishu"]
            }
        }

        config_file = Path(self.test_dir) / "test_config.yaml"
        import yaml
        with open(config_file, 'w', encoding='utf-8') as f:
            yaml.dump(config_content, f, default_flow_style=False, allow_unicode=True)

        return str(config_file)

    @patch('src.cli.resume_commands.ResumeProcessor')
    def test_end_to_end_processing(self, mock_processor):
        """测试端到端处理"""
        from src.pipeline.resume_pipeline import ResumeProcessingPipeline

        # 创建测试配置
        config_file = self.create_test_config()

        # 模拟处理器
        mock_instance = Mock()
        mock_instance._call_mineru.return_value = self.test_dir
        mock_processor.return_value = mock_instance

        # 创建管道
        pipeline = ResumeProcessingPipeline(config_file)

        # 测试配置测试
        test_results = pipeline.test_configuration()
        self.assertIn("config_valid", test_results)


def create_test_suite():
    """创建测试套件"""
    suite = unittest.TestSuite()

    # 添加所有测试类
    test_classes = [
        TestResumeDataModel,
        TestPersonalInfoParser,
        TestResumeExtractor,
        TestFeishuIntegration,
        TestIntegration
    ]

    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    return suite


def run_tests():
    """运行所有测试"""
    suite = create_test_suite()
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    # 运行测试
    success = run_tests()

    if success:
        print("\n✅ 所有测试通过!")
    else:
        print("\n❌ 部分测试失败!")
        exit(1)