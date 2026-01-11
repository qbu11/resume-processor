# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.
不要自研算法，直接用 mineru -p <input_path> -o <output_path>提取简历内容，详细用法参考E:\Resume\resume-processor\MinerU-master\README_zh-CN.md

## 飞书操作规则

**重要**: 在执行任何飞书相关操作时，优先使用用户在 `.env` 文件中配置的 APP_ID 和 APP_SECRET:
- 默认使用: `FEISHU_APP_ID=cli_a870d0b51439100d` 和对应的 `FEISHU_APP_SECRET`
- 如果用户选中了特定的 APP_ID/APP_SECRET，优先使用选中的凭证
- 仅在上述凭证无法工作时，才尝试其他可用的飞书工具或凭证

### 飞书 MCP 优先级规则

**关键规则**: 当遇到任何包含 `feishu`、`lark`、`飞书` 关键词的链接或操作时，必须优先尝试使用飞书 MCP 工具进行处理:

1. **链接识别**: 检测以下模式的链接
   - `https://open.feishu.cn/*` (飞书开放平台)
   - `https://*.feishu.cn/*` (飞书域名)
   - `https://*.larksuite.com/*` (Lark国际版)
   - 包含 `feishu`、`lark`、`飞书` 关键词的URL

2. **操作优先级**:
   - **第一优先级**: 使用飞书 MCP 工具(如果已配置)
   - **第二优先级**: 使用 WebFetch 工具(仅当 MCP 不可用时)
   - **第三优先级**: 使用传统的 HTTP 请求方法

3. **MCP 工具能力**:
   - 创建和管理多维表格 (bitable)
   - 发送消息和创建群聊 (im)
   - 搜索和操作知识库 (wiki)
   - 导入导出文档 (docx)
   - 获取用户信息 (contact)

4. **使用示例**:
   ```
   用户: "访问这个飞书表格: https://example.feishu.cn/base/xxx"
   处理: 首先尝试使用 MCP 的 bitable API 读取表格内容

   用户: "创建飞书多维表格并导入简历数据"
   处理: 使用 MCP 的 bitable.v1.app.create 等 API
   ```

5. **错误处理**: 如果 MCP 调用失败，应提示用户检查:
   - MCP 配置是否正确
   - 飞书应用权限是否充足
   - 用户身份授权是否有效
## Project Overview

This is a **Chinese Resume Processing Pipeline** built on MinerU 2.5.4, a sophisticated document understanding platform. The system automatically extracts structured data from PDF, DOCX, and scanned image resumes for integration with Feishu (飞书) multi-dimensional tables.

### Key Technologies
- **Python 3.10-3.13** with MinerU 2.5.4 document parsing engine
- **Dual backends**: Traditional ML pipeline or VLM (Vision Language Model)
- **Production-ready**: FastAPI, Gradio WebUI, Docker support
- **AI Models**: YOLO layout detection, OCR, table recognition, formula parsing
- **Output formats**: Markdown, structured JSON, visualization PDFs

## Development Commands

### Environment Setup
```bash
# Install core dependencies (recommended for most users)
uv pip install -e ".[core]"

# Install all features including vLLM acceleration
uv pip install -e ".[all]"
uv pip install -e ".[all]"

# Install specific feature sets
uv pip install -e ".[vlm,pipeline,api,gradio]"
```

### Model Management
```bash
# Download required AI models
mineru-models-download

# Check available models and versions
mineru-models-download --help
```

### Running the Application

#### Command Line Interface
```bash
# Basic usage - process single resume
mineru -p Source_Resume/resume.pdf -o Output/

# Specify backend (pipeline vs vlm)
mineru -p Source_Resume/ -o Output/ --backend pipeline
mineru -p Source_Resume/ -o Output/ --backend vlm

# Batch processing with specific method
mineru -p Source_Resume/ -o Output/ --method auto  # auto/txt/ocr/vlm
```

#### Web Interfaces
```bash
# Start FastAPI server for REST API
mineru-api

# Start Gradio web UI for interactive processing
mineru-gradio

# Start vLLM server for accelerated inference
mineru-vllm-server
```

### Development & Testing
```bash
# Run unit tests with coverage
pytest tests/unittest/test_e2e.py --cov=mineru --cov-report html

# Run all tests
pytest -s --cov=mineru --cov-report html

# View coverage report
open htmlcov/index.html
```

### Docker Deployment
```bash
# Build and run with Docker Compose
cd MinerU-master
docker-compose up

# For China-optimized version
docker build -f docker/china/Dockerfile .
```

## Architecture Overview

### Directory Structure
```
resume-processor/
├── MinerU-master/           # Main PDF processing engine
├── Output/                  # Processed resume outputs
├── Source_Resume/           # Input resume files
└── 需求文档.md              # Chinese requirements doc
```

### Core Processing Pipeline
```
Input (PDF/DOCX/Images)
    ↓
File Reading & Format Detection
    ↓
Backend Selection (pipeline vs vlm)
    ↓
Document Analysis (OCR/Layout/Table/Formula)
    ↓
Intermediate JSON Generation (middle.json)
    ↓
Content Assembly & Markdown Generation
    ↓
Structured Output (JSON + Markdown + Visualizations)
    ↓
Resume Field Extraction (for Feishu integration)
```

### Key Components

#### 1. Entry Points (`mineru/cli/`)
- **`client.py`**: Main CLI with `@click` commands
- **`fast_api.py`**: REST API server with file upload endpoints
- **`gradio_app.py`**: Interactive web UI
- **`vlm_vllm_server.py`**: Accelerated inference server

#### 2. Processing Backends (`mineru/backend/`)
- **`pipeline/`**: Traditional ML approach
  - `pipeline_analyze.py`: Document analysis with YOLO + OCR
  - `model_init.py`: AI model loading and initialization
  - `pipeline_middle_json_mkcontent.py`: Output formatting

- **`vlm/`**: Vision Language Model (MinerU2.5)
  - `vlm_analyze.py`: End-to-end document understanding
  - `vlm_middle_json_mkcontent.py`: VLM output formatting

#### 3. AI Models (`mineru/model/`)
- **`layout/`**: DocLayoutYolo for document structure
- **`ocr/`**: Multi-language text recognition (84 languages)
- **`table/`**: Table structure detection and parsing
- **`mfd/` + `mfr/`**: Math formula detection and recognition
- **`vlm_vllm_model/`**: MinerU2.5 vision-language model

#### 4. Data Layer (`mineru/data/`)
- **`data_reader_writer/`**: Storage backends (local, S3, HTTP)
- **`io/`**: Input/output handlers
- **`utils/schemas.py`**: Pydantic models for data validation

### Output Structure

For each processed resume, the system generates:
```
Output/{uuid}/{filename}/{method}/
├── {filename}.md                    # Main markdown output
├── {filename}_middle.json          # Intermediate processing data
├── {filename}_content_list.json    # Structured content blocks
├── {filename}_model.json           # Raw model inference results
├── {filename}_layout.pdf           # Layout visualization
├── {filename}_spans.pdf            # Text spans visualization
├── {filename}_origin.pdf           # Original PDF copy
└── images/                         # Extracted images
    ├── image_0.png
    └── ...
```

## Resume Processing Requirements

Based on `需求文档.md`, the system extracts these fields for Feishu integration:

### Core Fields
- **姓名** (Name): Chinese name recognition
- **手机号** (Phone): Chinese mobile number format
- **电子邮箱** (Email): Email address validation
- **现居住地** (Location): City/province (e.g., "北京市", "上海市")
- **最高学历** (Education): Degree level ("硕士", "本科")
- **毕业院校** (University): School name
- **累计工作年限** (Work Years): Float calculated from time ranges
- **最近公司** (Latest Company): Most recent employer
- **主要技能** (Skills): List of skills ["Python", "产品运营"]
- **项目经历** (Projects): List of project objects with name, duration, responsibilities

### Processing Workflow
1. **上传模块** (Upload): Receive and store resume files
2. **转换模块** (Convert): PDF/DOCX → JSON using MinerU
3. **抽取模块** (Extract): JSON → structured fields
4. **筛选模块** (Filter): Apply business rules
5. **导入模块** (Import): Write to Feishu Sheets via API
6. **日志模块** (Logging): Track processing status and errors

## Key Configuration Files

### `pyproject.toml` - Main Project Configuration
- **Build system**: setuptools with PEP 517/518
- **Python version**: 3.10-3.13
- **Entry points**: 5 CLI commands (`mineru`, `mineru-api`, etc.)
- **Dependencies**: 40+ core packages
- **Optional features**: `[core]`, `[all]`, `[vlm]`, `[vllm]`, `[pipeline]`

### Model Dependencies
Install requirements by feature:
- **`[core]`**: All features except vLLM (Windows/Linux/macOS)
- **`[vlm]`**: Vision Language Model support
- **`[vllm]`**: Accelerated inference (Linux/WSL2 only)
- **`[pipeline]`**: Traditional ML backend
- **`[api]`**: FastAPI REST server
- **`[gradio]`**: Web UI interface

## Development Patterns

### Adding Custom Resume Field Extraction
1. **Extend schemas** in `mineru/data/utils/schemas.py`
2. **Add extraction logic** to process `content_list.json`
3. **Update Feishu integration** in API endpoints
4. **Add field validation** using Pydantic models

### Integrating New AI Models
1. **Add to `mineru/model/`** following existing structure
2. **Update model loading** in `model_init.py`
3. **Integrate inference** in analysis pipeline
4. **Add download support** in `models_download.py`

### Extending Storage Backends
1. **Inherit from** `data_reader_writer/base.py`
2. **Implement abstract methods** for read/write operations
3. **Register backend** in configuration system
4. **Add connection parameters** to schemas

## Important Notes

- **License**: AGPL-3.0 (some YOLO components have licensing restrictions)
- **Hardware requirements**: 16GB+ RAM, 6GB+ VRAM for GPU acceleration
- **Model storage**: 20GB+ disk space for all AI models
- **Batch processing**: Optimized for multiple small files (<10 pages)
- **Language support**: 84 languages for OCR, optimized for Chinese documents
- **Output formats**: Markdown, JSON, HTML tables, LaTeX formulas

## Troubleshooting

### Common Issues
- **Model download failures**: Use `mineru-models-download` with proper network
- **Memory errors**: Reduce batch size or use CPU-only mode
- **OCR accuracy**: Ensure correct language detection (`lang='auto'`)
- **Table parsing**: Complex tables may need manual verification
- **Formula rendering**: Some LaTeX may not render correctly in all Markdown viewers

### Performance Optimization
- **Use VLM backend** for end-to-end accuracy
- **Enable vLLM acceleration** for high-throughput processing
- **Batch small files** together for efficiency
- **Use SSD storage** for model loading and processing