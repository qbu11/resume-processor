# 飞书 MCP 安装指南

## 当前进度

### ✅ 已完成步骤

1. **Node.js 环境检查**
   - 当前版本：Node.js v22.14.0，npm 10.9.2
   - 满足要求（需要 Node.js >= v20.0.0）

2. **飞书应用凭证配置**
   - APP_ID: `cli_a870d0b51439100d`
   - APP_SECRET: 已在 `.env` 文件中配置
   - 位置: `E:\Resume\resume-processor\.env`

## 接下来需要完成的步骤

### 1. 配置飞书应用重定向URL

访问[飞书开放者后台](https://open.feishu.cn/app/cli_a870d0b51439100d/safe)，在"安全设置 > 重定向 URL"区域：

- 添加重定向URL: `http://localhost:3000/callback`
- 确保开启"刷新 user_access_token"开关（如果存在）

### 2. 配置应用权限

在[飞书应用后台](https://open.feishu.cn/app/cli_a870d0b51439100d)的"权限管理"页面，批量开通以下权限：

```
im:chat:create, im:chat, im:message, wiki:wiki, wiki:wiki:readonly, docx:document, bitable:app, drive:drive, docs:document:import, contact:user.id:readonly
```

分别为**应用身份**和**用户身份**开通这些权限。

### 3. 发布应用

在"版本管理与发布"页面：
1. 创建新版本
2. 填写版本信息
3. 保存并发布
4. 等待企业管理员审核通过

### 4. 用户身份登录（需要在终端执行）

打开终端，执行以下命令：

```bash
npx -y @larksuiteoapi/lark-mcp login -a cli_a870d0b51439100d -s frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU
```

执行后会显示授权URL，需要在60秒内：
1. 复制URL到浏览器打开
2. 确认用户身份
3. 点击"授权"按钮
4. 等待终端显示 "success"

### 5. 在 Claude Code 中配置 MCP

#### 方式一：通过 Claude Code 设置（推荐）

如果你使用的是支持MCP的AI工具（如Claude Code、Trae等），需要在工具的MCP配置中添加：

```json
{
  "mcpServers": {
    "lark-mcp": {
      "command": "npx",
      "args": [
        "-y",
        "@larksuiteoapi/lark-mcp",
        "mcp",
        "-a",
        "cli_a870d0b51439100d",
        "-s",
        "frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU",
        "--oauth"
      ]
    }
  }
}
```

#### 方式二：使用用户身份创建云文档（可选配置）

如果希望MCP始终使用你的用户身份（而非应用身份）操作云文档，可以添加 `--token-mode` 参数：

```json
{
  "mcpServers": {
    "lark-mcp": {
      "command": "npx",
      "args": [
        "-y",
        "@larksuiteoapi/lark-mcp",
        "mcp",
        "-a",
        "cli_a870d0b51439100d",
        "-s",
        "frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU",
        "--token-mode",
        "user_access_token"
      ]
    }
  }
}
```

### 6. 启用特定的 API（可选）

如果只需要使用特定的飞书 API，可以通过 `-t` 参数指定：

```json
{
  "mcpServers": {
    "lark-mcp": {
      "command": "npx",
      "args": [
        "-y",
        "@larksuiteoapi/lark-mcp",
        "mcp",
        "-a",
        "cli_a870d0b51439100d",
        "-s",
        "frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU",
        "--oauth",
        "-t",
        "im.v1.message.create,bitable.v1.app.create,bitable.v1.appTableRecord.create"
      ]
    }
  }
}
```

## 默认启用的 API 列表

MCP工具默认启用以下飞书API：

| API名称 | 功能 | 所需权限 |
|--------|------|---------|
| im.v1.chat.create | 创建群 | im:chat:create |
| im.v1.message.create | 发送消息 | im:message |
| bitable.v1.app.create | 创建多维表格 | bitable:app |
| bitable.v1.appTableRecord.create | 新增记录 | bitable:app |
| contact.v3.user.batchGetId | 获取用户ID | contact:user.id:readonly |

查看完整列表请参考[工具文档](https://github.com/larksuite/lark-openapi-mcp/blob/main/docs/reference/tool-presets/tools-zh.md)

## 使用示例

完成配置后，可以在 AI 工具中使用自然语言调用飞书API：

**示例1：创建多维表格并发送**
```
创建一个飞书多维表格，并将该表格发送给员工李健（员工邮箱为：lijian@example.com）。
注意飞书用户 ID 类型统一使用 open_id。
```

**示例2：批量处理简历数据**
```
将Output目录下的简历数据导入到飞书多维表格中，使用用户身份操作。
```

## 故障排查

### 1. 用户身份过期
如果提示 user_access_token 过期，MCP 会自动刷新。如果自动刷新失败，需要重新执行登录命令。

### 2. 权限不足
如果遇到权限错误：
1. 检查应用是否开通了对应API的权限
2. 为应用开通权限后，需要重新发布应用
3. 如果是用户身份权限，需要先登出MCP再重新登录

### 3. OAuth授权超时
如果登录命令执行后60秒内未完成授权：
- 重新执行登录命令
- 确保重定向URL已正确配置
- 检查浏览器是否拦截了弹出窗口

## 相关链接

- [飞书开放平台](https://open.feishu.cn/app)
- [飞书 MCP 项目地址](https://github.com/larksuite/lark-openapi-mcp)
- [API 工具文档](https://github.com/larksuite/lark-openapi-mcp/blob/main/docs/reference/tool-presets/tools-zh.md)
- [飞书开放平台文档](https://open.feishu.cn/document/)
