"""诊断第541行批处理流程"""
import os
import sys
import json
import logging
from dotenv import load_dotenv

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from claude_extractor import ClaudeExtractor

load_dotenv()

# 初始化提取器
api_key = os.getenv("CLAUDE_API_KEY")
base_url = os.getenv("CLAUDE_BASE_URL")
model = os.getenv("CLAUDE_MODEL", "claude-4-5-sonnet-20250912")

print(f"API配置:")
print(f"  API_KEY: {api_key[:20]}..." if api_key else "  API_KEY: 未配置")
print(f"  BASE_URL: {base_url}")
print(f"  MODEL: {model}")
print("=" * 80)

extractor = ClaudeExtractor(api_key, base_url, model)

# 读取第541行的markdown文件
output_dir = r"Output\feishu_batch\row541_简历__1_"
markdown_file = os.path.join(output_dir, "简历 (1)", "auto", "简历 (1).md")

print(f"\n检查文件路径:")
print(f"  输出目录: {output_dir}")
print(f"  存在: {os.path.exists(output_dir)}")
print(f"  Markdown文件: {markdown_file}")
print(f"  存在: {os.path.exists(markdown_file)}")
print("=" * 80)

# 模拟批处理逻辑
def find_markdown_file(output_dir):
    """查找MinerU生成的Markdown文件"""
    import glob
    pattern = os.path.join(output_dir, "**", "*.md")
    md_files = glob.glob(pattern, recursive=True)
    md_files = [f for f in md_files if not f.endswith('_middle.md')]
    return md_files[0] if md_files else None

found_md = find_markdown_file(output_dir)
print(f"\n使用glob查找MD文件: {found_md}")
print(f"存在: {os.path.exists(found_md) if found_md else False}")
print("=" * 80)

if found_md and os.path.exists(found_md):
    with open(found_md, 'r', encoding='utf-8') as f:
        markdown_text = f.read()

    print(f"\nMarkdown内容长度: {len(markdown_text)} 字符")
    print(f"前200字符: {markdown_text[:200]}")
    print("=" * 80)

    print("\n开始Claude提取...")
    try:
        result = extractor.extract_from_markdown(markdown_text, timeout=60)

        print("\n提取结果:")
        if "error" in result:
            print(f"  错误: {result['error']}")
        else:
            fields = result.get("fields", {})
            confidence = result.get("confidence", {})

            print(f"  提取字段数: {len([f for f in fields.values() if f])}")

            # 模拟批处理逻辑判断
            confidence_threshold = 0.7
            extracted_result = {}

            for field_name in ["姓名", "手机号", "电子邮箱", "现居住地",
                             "最高学历", "毕业院校", "累计工作年限",
                             "最近公司", "主要技能", "项目经历"]:
                value = fields.get(field_name)
                conf = confidence.get(field_name, 0)

                if conf >= confidence_threshold and value:
                    extracted_result[field_name] = str(value) if value else ""
                    print(f"  ✓ {field_name}: {value} (置信度: {conf:.2f})")
                else:
                    extracted_result[field_name] = ""
                    if conf > 0:
                        print(f"  ✗ {field_name}: 置信度不足 ({conf:.2f})")
                    else:
                        print(f"  ✗ {field_name}: 未提取")

            # 判断处理状态
            extracted_fields = ["姓名", "手机号", "电子邮箱", "现居住地",
                               "最高学历", "毕业院校", "累计工作年限",
                               "最近公司", "主要技能", "项目经历"]
            extracted_count = sum(1 for f in extracted_fields if extracted_result[f])

            print(f"\n成功提取字段数: {extracted_count}/10")

            if extracted_count >= 6:
                status = "成功"
            elif extracted_count >= 3:
                status = "待人工"
            else:
                status = "待人工"

            print(f"处理状态: {status}")

    except Exception as e:
        print(f"\n提取异常: {str(e)}")
        import traceback
        traceback.print_exc()
else:
    print("\n错误: 未找到Markdown文件")
