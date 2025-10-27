# extract_resume_info 方法完整说明

## 📘 函数说明

### 函数签名

```python
def extract_resume_info(self, mineru_result: Dict[str, Any]) -> Dict[str, Any]:
```

---

## 📥 输入参数

### `mineru_result: Dict[str, Any]`

这是 `process_resume_with_mineru()` 方法的返回值，字典结构如下：

```python
{
    "success": bool,      # MinerU处理是否成功
    "output_dir": str,    # MinerU输出目录路径
    "error": str          # 错误信息（可选，仅在失败时存在）
}
```

#### 示例
```python
# 成功的情况
mineru_result = {
    "success": True,
    "output_dir": "Output/feishu_batch"
}

# 失败的情况
mineru_result = {
    "success": False,
    "error": "MinerU处理超时"
}
```

---

## 📤 返回值

### `Dict[str, Any]`

返回一个包含13个字段的字典，对应飞书电子表格的第6-18列：

| 字段名 | 类型 | 列号 | 说明 | 示例值 |
|--------|------|------|------|--------|
| `姓名` | str | 6 | 候选人姓名 | "张三" |
| `手机号` | str | 7 | 11位中国手机号 | "13812345678" |
| `电子邮箱` | str | 8 | 邮箱地址 | "zhangsan@example.com" |
| `现居住地` | str | 9 | 当前居住城市 | "上海市" |
| `最高学历` | str | 10 | 学历等级 | "硕士" |
| `毕业院校` | str | 11 | 学校名称 | "复旦大学" |
| `累计工作年限` | str | 12 | 数字字符串 | "3.5" |
| `最近公司` | str | 13 | 最新工作单位 | "某科技公司" |
| `主要技能` | str | 14 | 逗号分隔的技能 | "Python, 数据分析" |
| `项目经历` | str | 15 | 分号分隔的项目 | "电商平台(2022-2024); 推荐系统(2021-2022)" |
| `处理状态` | str | 16 | 状态标记 | "成功" / "待人工" / "失败" |
| `处理时间` | str | 17 | 时间戳 | "2025-10-27 12:00:00" |
| `错误信息` | str | 18 | 错误描述 | "" (成功时为空) |

#### 完整示例
```python
{
    "姓名": "张三",
    "手机号": "13812345678",
    "电子邮箱": "zhangsan@example.com",
    "现居住地": "上海市",
    "最高学历": "硕士",
    "毕业院校": "复旦大学",
    "累计工作年限": "3.5",
    "最近公司": "阿里巴巴",
    "主要技能": "Python, 数据分析, 产品设计",
    "项目经历": "智能推荐引擎(2023-2024); 用户增长系统(2021-2022)",
    "处理状态": "成功",
    "处理时间": "2025-10-27 12:00:00",
    "错误信息": ""
}
```

---

## ⚙️ 处理流程

```mermaid
graph TD
    A[接收mineru_result] --> B{MinerU成功?}
    B -->|否| C[返回失败状态]
    B -->|是| D[查找Markdown文件]
    D --> E{找到.md文件?}
    E -->|否| F[返回失败状态]
    E -->|是| G[读取Markdown内容]
    G --> H{Claude提取器可用?}
    H -->|否| I[返回待人工状态]
    H -->|是| J[调用Claude API提取]
    J --> K{提取成功?}
    K -->|否| L[返回待人工状态]
    K -->|是| M[评估置信度]
    M --> N{置信度≥0.7?}
    N -->|是| O[写入字段]
    N -->|否| P[跳过字段]
    O --> Q[统计提取数量]
    P --> Q
    Q --> R{提取≥6个字段?}
    R -->|是| S[状态=成功]
    R -->|否| T{提取≥3个字段?}
    T -->|是| U[状态=待人工]
    T -->|否| V[状态=待人工]
    S --> W[返回结果]
    U --> W
    V --> W
```

---

## 🎯 处理状态说明

### 1. "成功"
- 条件：提取了≥6个高置信度字段
- 表示：简历信息完整，可以直接使用
- 后续：无需人工审核

### 2. "待人工"
- 条件：
  - 提取了3-5个字段，或
  - 有字段置信度不足（<0.7），或
  - Claude API调用失败
- 表示：信息不完整或不确定
- 后续：需要人工审核和补充

### 3. "失败"
- 条件：
  - MinerU处理失败，或
  - 未找到Markdown文件，或
  - 系统异常
- 表示：处理流程出错
- 后续：需要重新处理

---

## 📊 置信度机制

### 置信度阈值
- 默认阈值：**0.7**
- 可通过 `self.confidence_threshold` 调整

### 置信度评分标准
| 分数 | 说明 | 处理方式 |
|------|------|----------|
| 1.0 | 明确找到，格式正确 | 写入字段 |
| 0.7-0.9 | 推断得到，较可信 | 写入字段 |
| 0.4-0.6 | 可能正确，不确定 | 跳过字段，标记待人工 |
| 0.0-0.3 | 未找到或不确定 | 跳过字段 |

### 示例
```python
{
    "fields": {
        "姓名": "张三",
        "手机号": "13812345678",
        "电子邮箱": "zhangsan@example.com"
    },
    "confidence": {
        "姓名": 0.95,      # 写入 ✓
        "手机号": 1.0,     # 写入 ✓
        "电子邮箱": 1.0    # 写入 ✓
    }
}
```

---

## 🔧 配置要求

### 环境变量（.env）
```bash
# Claude API配置
CLAUDE_API_KEY=your_api_key_here
CLAUDE_BASE_URL=https://openai-proxy.miracleplus.com
CLAUDE_MODEL=claude-4-5-sonnet-20250912
CLAUDE_MAX_TOKENS=4000
CLAUDE_TIMEOUT=30
```

### 依赖包
```bash
pip install requests python-dotenv
```

---

## 📝 使用示例

### 完整流程示例
```python
# 1. 初始化处理器
processor = FeishuSpreadsheetProcessor()

# 2. 下载简历文件
file_path = processor.download_file(file_token, "resume.pdf")

# 3. 调用MinerU处理
mineru_result = processor.process_resume_with_mineru(file_path)
# 返回: {"success": True, "output_dir": "Output/feishu_batch"}

# 4. 提取简历信息
resume_info = processor.extract_resume_info(mineru_result)

# 5. 查看结果
print(f"处理状态: {resume_info['处理状态']}")
print(f"姓名: {resume_info['姓名']}")
print(f"手机号: {resume_info['手机号']}")

# 6. 写回表格
processor.update_row(row_num, [
    resume_info[field] for field in processor.result_fields
])
```

### 单独测试提取
```python
# 模拟MinerU结果
mineru_result = {
    "success": True,
    "output_dir": "Output/feishu_batch"
}

# 调用提取
processor = FeishuSpreadsheetProcessor()
result = processor.extract_resume_info(mineru_result)

# 打印结果
import json
print(json.dumps(result, ensure_ascii=False, indent=2))
```

---

## ⚠️ 注意事项

### 1. MinerU输出结构
函数会在以下路径中查找Markdown文件：
```
Output/feishu_batch/
    └── {uuid}/
        └── {filename}/
            └── auto/  (或 txt/, ocr/, vlm/)
                └── {filename}.md
```

### 2. 文件查找
- 使用递归glob查找所有.md文件
- 如果有多个，选择最新的文件
- 建议定期清理Output目录

### 3. Claude API限制
- Token限制：4000 tokens
- 超时时间：30秒
- 如果简历内容>8000字符，会被截断
- API失败会自动标记为"待人工"

### 4. 字段验证
- 手机号必须是11位数字
- 邮箱必须包含@和域名
- 工作年限必须是数字
- 格式不正确的字段置信度会被设为0

---

## 🐛 常见问题

### Q1: 返回"失败"状态
**原因**: MinerU处理失败或未找到Markdown文件
**解决**:
1. 检查MinerU是否正确安装：`mineru --version`
2. 检查Output目录权限
3. 查看日志中的详细错误信息

### Q2: 所有字段为空
**原因**: Claude API未配置或提取失败
**解决**:
1. 检查.env中的CLAUDE_API_KEY
2. 测试API连接：`python scripts/claude_extractor.py`
3. 查看日志中Claude API的响应

### Q3: 提取字段不准确
**原因**: Markdown质量差或字段缺失
**解决**:
1. 检查Markdown文件内容质量
2. 调整置信度阈值（降低到0.6）
3. 手动审核"待人工"状态的记录

---

## 📈 性能优化

### 建议
1. **批量处理**: 每批10-20条记录
2. **超时设置**: 根据简历大小调整
3. **缓存**: 可以缓存已处理的Markdown文件
4. **并发**: 可以使用线程池并发处理多个简历

### 处理时间参考
- 下载文件: 2-5秒
- MinerU处理: 10-30秒
- Claude提取: 3-10秒
- **总计**: 约15-45秒/份简历

---

## 📚 相关文档

- [飞书电子表格处理系统](README_飞书表格处理.md)
- [Claude API文档](https://docs.anthropic.com/claude/reference)
- [MinerU使用指南](MinerU-master/README_zh-CN.md)

---

**最后更新**: 2025-10-27
**版本**: 1.0.0
