# 飞书电子表格简历批量处理方案

## 概述

该方案实现了从飞书电子表格中批量读取简历文件，使用MinerU进行解析，并将结果写回同一行的完整流程。

## 发现的问题与解决方案

### 1. 数据源确认

**问题**: 最初以为数据在多维表格（bitable）中，但API返回记录数为0。

**解决**: 通过分析发现：
- 您的wiki链接: `https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f`
- 实际是一个包含**电子表格(spreadsheet)**的wiki页面
- 电子表格token: `ZvYissq5khBkkStwMzrcBrj3nde`
- 工作表ID: `ppyDFs`
- 包含632行数据，20列

### 2. 表格结构

**表头结构**（第1行）:
1. 微信号
2. 是否发送回馈信息
3. **简历** ← 第3列包含简历文件附件
4. 意向岗位
5. 意向城市
6-20. 可用于写入解析结果

**简历列数据格式**:
```json
[
  {
    "fileToken": "OljIbqieYorg2uxIcHTcm5Ixnsc",
    "mimeType": "application/pdf",
    "size": 209353,
    "text": "文件名.pdf",
    "type": "attachment"
  }
]
```

## 实现方案

### 核心处理流程

```
1. 读取电子表格行数据
   ↓
2. 从第3列提取简历文件附件信息
   ↓
3. 使用fileToken下载简历文件到本地
   ↓
4. 调用MinerU解析简历
   ↓
5. 从MinerU输出提取结构化信息
   ↓
6. 将解析结果写回同一行（第6-18列）
```

### 解析结果字段映射

写入到表格的列（从第6列开始）:
- 列6: 姓名
- 列7: 手机号
- 列8: 电子邮箱
- 列9: 现居住地
- 列10: 最高学历
- 列11: 毕业院校
- 列12: 累计工作年限
- 列13: 最近公司
- 列14: 主要技能
- 列15: 项目经历
- 列16: 处理状态
- 列17: 处理时间
- 列18: 错误信息

## 使用方式

### 1. 安装依赖

```bash
pip install requests python-dotenv
```

### 2. 运行批量处理

```bash
cd E:/Resume/resume-processor
python scripts/spreadsheet_batch_processor.py
```

### 3. 自定义处理参数

编辑 `spreadsheet_batch_processor.py` 的 `main()` 函数:

```python
# 从第2行开始处理10条记录
stats = processor.process_batch(start_row=2, limit=10)

# 从第50行开始处理20条记录
stats = processor.process_batch(start_row=50, limit=20)

# 处理所有记录（请谨慎使用，建议分批处理）
stats = processor.process_batch(start_row=2, limit=600)
```

## 文件结构

```
E:/Resume/resume-processor/
├── scripts/
│   ├── spreadsheet_batch_processor.py  # 主处理程序
│   ├── extract_wiki_spreadsheet.py     # wiki表格信息提取
│   ├── view_spreadsheet_data.py        # 查看表格数据
│   └── analyze_feishu_table.py         # 表格结构分析
├── Output/
│   ├── feishu_batch/                   # MinerU输出目录
│   ├── spreadsheet_process_report_*.json  # 处理报告
│   └── wiki_spreadsheet_info.json      # 表格信息
└── README_飞书表格处理.md              # 本文档
```

## API配置

当前使用的飞书应用凭证（已在代码中配置）:
- APP_ID: `cli_a870d0b51439100d`
- APP_SECRET: `frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU`

## 注意事项

### 1. 权限要求

确保飞书应用具有以下权限:
- 查看、评论、编辑和管理电子表格（spreadsheet）
- 读取和下载云文档中的文件（drive）
- 获取租户access_token

### 2. 性能考虑

- 每次处理会下载简历文件到本地临时目录
- MinerU处理单个简历需要10-30秒
- 建议分批处理，每批10-20条记录
- 处理完成后会自动清理临时文件

### 3. 错误处理

- 如果文件下载失败，会在"处理状态"列写入"下载失败"
- 如果MinerU处理失败，会在"错误信息"列写入详细错误
- 所有错误都会记录在处理报告JSON文件中

### 4. 后续优化

当前代码的TODO项：

1. **完善MinerU结果提取** (`extract_resume_info`方法)
   - 需要从MinerU输出的JSON/Markdown中解析结构化字段
   - 建议使用Claude API进行智能提取

2. **并发处理**
   - 可以使用`concurrent.futures`实现多线程下载和处理
   - 注意飞书API的速率限制

3. **断点续传**
   - 记录已处理的行号
   - 支持从中断处继续处理

4. **增量处理**
   - 只处理"处理状态"列为空的行
   - 避免重复处理

## 调试工具

项目包含多个调试脚本：

```bash
# 查看电子表格元信息
python scripts/extract_wiki_spreadsheet.py

# 查看表格数据样本
python scripts/view_spreadsheet_data.py

# 测试API连接
python scripts/debug_feishu_api.py
```

## 处理报告

每次批量处理完成后，会在`Output/`目录生成处理报告：

```json
{
  "total": 10,
  "success": 8,
  "failed": 2,
  "errors": [
    {
      "row": 3,
      "error": "文件下载失败"
    },
    {
      "row": 7,
      "error": "MinerU处理超时"
    }
  ]
}
```

## 快速测试

测试单行处理（不执行实际的MinerU，只测试API交互）：

```bash
python -c "
from scripts.spreadsheet_batch_processor import FeishuSpreadsheetProcessor
processor = FeishuSpreadsheetProcessor()
# 获取第2行数据
rows = processor.get_rows(2, 2)
print('第2行数据:', rows)
# 测试更新（写入测试数据）
test_values = ['测试姓名', '13800138000', 'test@example.com', '北京', '硕士', '清华大学', '3', '测试公司', 'Python,Java', '', '测试中', '2025-10-26 16:00:00', '']
processor.update_row(2, test_values)
print('测试完成')
"
```

## 联系与支持

如有问题，请检查：
1. 飞书应用权限配置
2. 网络连接状态
3. MinerU是否正确安装 (`mineru --version`)
4. 日志文件中的详细错误信息
