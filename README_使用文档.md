# 简历自动化处理系统使用文档

## 目录
1. [系统概述](#系统概述)
2. [快速开始](#快速开始)
3. [环境配置](#环境配置)
4. [功能使用](#功能使用)
5. [常见问题](#常见问题)
6. [技术架构](#技术架构)

---

## 系统概述

这是一个基于 **MinerU 2.5.4** 和飞书API的智能简历处理系统，可以自动：
- 从PDF/DOCX格式简历中提取结构化信息
- 将提取的信息自动同步到飞书多维表格
- 支持批量处理和多种输出格式

### 主要功能
✅ 支持PDF、DOCX、图片等多种简历格式
✅ 自动提取姓名、手机、邮箱、学历、工作经历等关键信息
✅ 一键同步到飞书表格，方便团队协作
✅ 完整的处理报告和数据验证
✅ 多种处理模式（自动/文本/OCR/VLM）

---

## 快速开始

### 1. 环境要求
- Python 3.10-3.13
- Windows/Linux/macOS
- 16GB+ RAM（推荐）
- 网络连接（用于MinerU和飞书API）

### 2. 安装依赖

```bash
# 安装核心依赖
pip install -r requirements.txt

# 或使用uv（推荐）
uv pip install -e ".[core]"
```

### 3. 下载AI模型

```bash
# 下载MinerU所需的AI模型
mineru-models-download
```

### 4. 配置飞书应用

按照 `docs/feishu_setup_guide.md` 完成飞书应用配置，获取：
- App ID
- App Secret

### 5. 配置环境变量

编辑 `.env` 文件：
```bash
# 飞书API配置
FEISHU_APP_ID=your_app_id_here
FEISHU_APP_SECRET=your_app_secret_here

# Claude API配置（用于AI增强）
CLAUDE_API_KEY=your_claude_api_key
```

### 6. 创建飞书表格

```bash
# 自动创建简历管理表（需要已申请飞书权限）
python scripts/create_feishu_table.py --auto
```

执行成功后会自动更新 `resume_config.yaml` 中的表格配置。

---

## 环境配置

### 配置文件：`resume_config.yaml`

```yaml
# 飞书开放平台配置
feishu:
  app_id: "your_app_id"
  app_secret: "your_app_secret"
  log_level: "DEBUG"

# 多维表格配置（运行create_feishu_table.py后自动填充）
table:
  app_token: "your_app_token"
  table_id: "your_table_id"
  view_id: ""

# 处理配置
processing:
  mineru_method: "auto"  # auto/txt/ocr/vlm
  batch_size: 100
  output_formats:
    - "json"
    - "feishu"
```

### 飞书权限要求

在飞书开放平台申请以下权限：
- `bitable:app` - 管理多维表格
- `bitable:app:readonly` - 查看多维表格
- `base:app:read` - 读取应用信息

---

## 功能使用

### 1. 处理单个简历

```bash
python -m src.cli.resume_commands process \
  -i "Source_Resume/张三-产品经理.pdf" \
  --format json \
  --method auto
```

**参数说明：**
- `-i` / `--input`: 输入简历文件路径
- `-o` / `--output`: 输出文件路径（可选）
- `--method`: 处理方法
  - `auto`: 自动选择（推荐）
  - `txt`: 文本模式（适合文本型PDF）
  - `ocr`: OCR模式（适合扫描件）
  - `vlm`: 视觉语言模型（最高精度）
- `--format`: 输出格式（json/feishu/csv）

**输出结果：**
```
处理成功!
   文件: 张三-产品经理.pdf
   姓名: 张三
   手机: 138****5678
   邮箱: zhangsan@example.com
   学历: 本科
   完整性: 85.0%
   耗时: 22.18秒
   输出: Source_Resume/张三-产品经理_extracted.json
```

### 2. 批量处理简历

```bash
python -m src.cli.resume_commands batch \
  -i "Source_Resume" \
  -o "Output" \
  --format json --format feishu
```

**参数说明：**
- `-i` / `--input-dir`: 输入目录
- `-o` / `--output-dir`: 输出目录
- `--format`: 可以指定多个输出格式

**输出文件：**
```
Output/
├── batch_report.json          # 详细处理报告
├── batch_summary.csv          # CSV格式摘要
├── 张三-产品经理_extracted.json
├── 张三-产品经理_feishu.json
├── 李四-设计师_extracted.json
└── 李四-设计师_feishu.json
```

### 3. 上传到飞书表格

```bash
# 上传单个简历数据
python scripts/upload_to_feishu.py "Output/张三-产品经理_extracted.json"

# 批量上传Output目录下所有简历
python scripts/upload_to_feishu.py --batch Output
```

**执行结果：**
```
上传结果:
   总计: 1 条
   创建: 1 条
   更新: 0 条
   失败: 0 条

数据已成功同步到飞书表格!
访问链接: https://u6lb91ymjl.feishu.cn/base/HelybKMeoaQB3csDXk4cfQAAnSb
```

### 4. 验证提取数据

```bash
python -m src.cli.resume_commands validate \
  -f "Output/张三-产品经理_extracted.json"
```

**输出示例：**
```
数据验证通过!
   文件: 张三-产品经理.pdf
   完整性评分: 85.0%
   抽取状态: 成功

字段完整情况:
   ✓ 姓名: 张三
   ✓ 手机号: 138****5678
   ✓ 邮箱: zhangsan@example.com
   ✓ 居住地: 北京
   ✓ 学历: 本科
   ✓ 院校: 清华大学
   ✓ 工作年限: 5.0
   ✓ 最近公司: 字节跳动

   技能数量: 8
   项目数量: 3
```

---

## 常见问题

### Q1: MinerU处理失败怎么办？
**A:** 尝试以下方法：
1. 检查文件格式是否支持（PDF/DOCX/图片）
2. 尝试不同的处理方法（`--method ocr` 或 `--method vlm`）
3. 确保文件大小不超过50MB
4. 检查文件是否损坏或加密

### Q2: 提取的信息不准确怎么办？
**A:**
1. 对于扫描件，使用 `--method ocr`
2. 对于复杂布局，使用 `--method vlm`（需要GPU）
3. 检查简历格式是否规范
4. 手动修正后可重新上传到飞书

### Q3: 飞书上传失败怎么办？
**A:**
1. 检查 `.env` 文件中的飞书配置
2. 确认已申请所需权限
3. 验证 `resume_config.yaml` 中的表格配置
4. 查看错误日志了解具体原因

### Q4: 如何处理特殊字段？
**A:**
当前系统暂不支持邮箱和上传时间字段的自动同步（因字段类型问题）。可以：
1. 手动在飞书表格中补充
2. 或等待后续版本修复

### Q5: 如何提高处理速度？
**A:**
1. 使用 `--method txt` 处理纯文本PDF
2. 启用GPU加速（VLM模式）
3. 批量处理小文件（<10页）
4. 使用SSD存储

---

## 技术架构

### 处理流程

```
简历文件 (PDF/DOCX/图片)
    ↓
MinerU文档解析引擎
    ↓
中间JSON数据
    ↓
字段提取器 (resume_extractor.py)
    ↓
结构化简历数据 (ResumeData)
    ↓
飞书集成模块 (feishu_client.py)
    ↓
飞书多维表格
```

### 核心组件

#### 1. MinerU文档处理引擎
- **位置**: `MinerU-master/`
- **功能**: PDF/DOCX解析、OCR、表格识别
- **模式**:
  - Pipeline（传统ML）
  - VLM（视觉语言模型）

#### 2. 简历提取器
- **位置**: `src/extractors/resume_extractor.py`
- **功能**: 从MinerU输出中提取简历字段
- **支持字段**: 15+核心字段

#### 3. 飞书集成模块
- **位置**: `src/integrations/feishu_client.py`
- **功能**:
  - 创建/管理飞书表格
  - 上传简历数据
  - 查重和更新记录

#### 4. 命令行工具
- **位置**: `src/cli/resume_commands.py`
- **命令**:
  - `process` - 处理单个简历
  - `batch` - 批量处理
  - `validate` - 验证数据

### 输出格式

#### JSON格式 (*_extracted.json)
完整的简历数据，包含所有提取字段和元数据。

#### 飞书格式 (*_feishu.json)
专门为飞书表格优化的格式，字段映射如下：

| 简历字段 | 飞书字段 | 类型 |
|---------|---------|------|
| 来源文件名 | 文件名 | 文本 |
| 姓名 | 姓名 | 文本 |
| 手机号 | 手机号 | 电话 |
| 现居住地 | 现居住地 | 文本 |
| 最高学历 | 最高学历 | 单选 |
| 毕业院校 | 毕业院校 | 文本 |
| 累计工作年限 | 累计工作年限 | 数字 |
| 最近公司 | 最近公司 | 文本 |
| 主要技能 | 主要技能 | 多行文本 |
| 项目经历 | 项目经历摘要 | 多行文本 |
| 抽取状态 | 抽取状态 | 单选 |

---

## 脚本参考

### 完整工作流程

```bash
# 1. 创建飞书表格（首次使用）
python scripts/create_feishu_table.py --auto

# 2. 批量处理简历
python -m src.cli.resume_commands batch \
  -i "Source_Resume" \
  -o "Output" \
  --format json --format feishu

# 3. 上传到飞书
python scripts/upload_to_feishu.py --batch Output

# 4. 访问飞书表格查看结果
# https://u6lb91ymjl.feishu.cn/base/HelybKMeoaQB3csDXk4cfQAAnSb
```

### 定时任务示例（Linux/macOS）

```bash
# 编辑crontab
crontab -e

# 每天凌晨2点处理新简历
0 2 * * * cd /path/to/resume-processor && python scripts/process_and_upload.sh
```

### Windows任务计划程序

1. 打开"任务计划程序"
2. 创建基本任务
3. 设置触发器（例如：每天2:00）
4. 操作：启动程序
   - 程序: `python.exe`
   - 参数: `scripts/process_and_upload.py`
   - 起始于: `E:\Resume\resume-processor`

---

## 性能参考

### 处理速度
- 单个简历（5页PDF）: ~20-25秒
- 批量处理（10个简历）: ~3-4分钟
- VLM模式（GPU）: 速度提升2-3倍

### 准确率
- 基本信息（姓名/手机/邮箱）: 90%+
- 教育/工作经历: 80%+
- 技能/项目: 70%+
- 总体完整性评分: 75-85%

---

## 许可证

- **MinerU**: AGPL-3.0
- **项目代码**: MIT
- **飞书API**: 遵循飞书开放平台服务协议

---

## 技术支持

- **项目仓库**: [GitHub链接]
- **问题反馈**: [Issues]
- **飞书文档**: https://open.feishu.cn/document
- **MinerU文档**: `MinerU-master/README_zh-CN.md`

---

## 更新日志

### v1.0.0 (2025-10-24)
- ✅ 基于MinerU 2.5.4的文档处理
- ✅ 飞书多维表格集成
- ✅ 批量处理和自动上传
- ✅ 完整的命令行工具
- ✅ 数据验证和报告功能

---

**最后更新**: 2025年10月24日
**文档版本**: 1.0.0
