"""测试第541行简历提取"""
import os
import sys
import json
from dotenv import load_dotenv

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

from claude_extractor import ClaudeExtractor

load_dotenv()

# 初始化提取器
api_key = os.getenv("CLAUDE_API_KEY")
base_url = os.getenv("CLAUDE_BASE_URL")
model = os.getenv("CLAUDE_MODEL", "claude-4-5-sonnet-20250912")

extractor = ClaudeExtractor(api_key, base_url, model)

# 读取第541行的markdown文件
markdown_file = r"Output\feishu_batch\row541_简历__1_\简历 (1)\auto\简历 (1).md"

with open(markdown_file, 'r', encoding='utf-8') as f:
    markdown_text = f.read()

print(f"Markdown文件大小: {len(markdown_text)} 字符")
print("=" * 80)

# 执行提取
result = extractor.extract_from_markdown(markdown_text, timeout=60)

# 输出结果
print("\n提取结果:")
print(json.dumps(result, ensure_ascii=False, indent=2))

print("\n" + "=" * 80)
print("提取的字段:")
if "fields" in result:
    for field, value in result["fields"].items():
        conf = result.get("confidence", {}).get(field, 0)
        print(f"  {field}: {value} (置信度: {conf:.2f})")
