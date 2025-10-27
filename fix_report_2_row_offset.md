# 2行偏移问题修复报告

## 日期: 2025-10-27 14:00-14:10

## 问题描述
用户反馈："目前你输出的行与正确的行数相差两行"

## 根本原因
**飞书电子表格API的range参数格式错误**

### 问题API调用（旧代码）:
```python
url = f"{BASE_URL}/sheets/v2/spreadsheets/{SPREADSHEET_TOKEN}/values/{SHEET_ID}"
params = {"range": f"A{start_row}:Z{end_row}"}  # 作为查询参数
```

**结果**: 请求读取第2-4行，实际返回540行（所有数据）

### 测试证明:
```
请求: get_rows(2, 4) - 期望返回3行
实际返回: 540行
```

## 修复方案

### 正确的API调用（新代码）:
```python
import urllib.parse

# 构造range: ppyDFs!A2:Z4
range_str = f"{self.sheet_id}!A{start_row}:Z{end_row}"

# URL编码并作为路径参数
range_encoded = urllib.parse.quote(range_str)
url = f"{BASE_URL}/sheets/v2/spreadsheets/{SPREADSHEET_TOKEN}/values/{range_encoded}"
```

**结果**: 请求读取第2-4行，实际返回3行 ✅

## 验证测试

### 测试1: 行号映射测试
```bash
python test_row_mapping.py
```

**结果**:
```
请求: get_rows(2, 4)
返回: 3行
- 数据索引 0 -> 第2行 (董昕琪-产品v4_3.pdf)
- 数据索引 1 -> 第3行 (数据分析-陈旸辉.pdf)
- 数据索引 2 -> 第4行 (徐嘉伟产品简历.pdf)
```
✅ 行号映射完全正确

### 测试2: 端到端验证
```python
# 1. 读取第3行
rows = processor.get_rows(3, 3)  # 返回1行 ✅

# 2. 写入测试数据到第3行
success = processor.update_row(3, test_values)  # 成功 ✅

# 3. 读取第3行验证
verify_rows = processor.get_rows(3, 3)
print(verify_rows[0][5])   # 第6列(姓名): Test Name ✅
print(verify_rows[0][6])   # 第7列(手机号): 13800138000 ✅
print(verify_rows[0][15])  # 第16列(状态): Row Verification Test ✅
```

**结论**: ✅ 读取第N行 → 写入第N行 → 验证成功

## 修改的文件

### 1. `scripts/spreadsheet_batch_processor.py`

#### Line 131-170: `get_rows()` 方法完整重写
```python
def get_rows(self, start_row: int, end_row: int) -> List[List[Any]]:
    """获取指定范围的行数据"""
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
```

**关键修改**:
1. ✅ 添加 `import urllib.parse`
2. ✅ 构造完整的range格式: `ppyDFs!A{start}:Z{end}`
3. ✅ URL编码range并作为路径参数
4. ✅ 添加期望行数日志
5. ✅ 添加行数验证警告

## 测试文件创建

### 1. `test_row_mapping.py`
验证行号映射正确性

### 2. `test_feishu_api_range.py`
测试3种不同的飞书API range格式，发现方法3有效

### 3. `test_end_to_end_row_verification.py`
端到端验证：读取→写入→验证

## 最终验证结果

✅ **行号映射修复成功**

| 测试项 | 状态 | 说明 |
|--------|------|------|
| API range格式 | ✅ | 使用URL编码的路径参数 |
| 读取行数正确性 | ✅ | 请求N行，返回N行 |
| 行号映射正确性 | ✅ | 读取第N行 = 数据对应第N行 |
| 写入行号正确性 | ✅ | 写入到第N行 = Range: ppyDFs!F{N}:R{N} |
| 端到端验证 | ✅ | 读取→写入→验证 完全正确 |

## 剩余问题

1. ⚠️ **Token自动刷新** - 已在上一次修复中实现，待验证
2. ⚠️ **第1行跳过** - 用户要求从第2行开始读取（表头是第1行）- 当前已正确实现

## 建议下一步

1. **小批量测试** (2-5条):
   ```bash
   python start_batch_process.py --start 3 --limit 3 --yes
   ```

2. **检查飞书表格** 手动验证:
   - 访问: https://u6lb91ymjl.feishu.cn/wiki/IrCrwHYkpioSSOkhCvpcVvt6n0f
   - 查看第3-5行的第6-18列
   - 确认数据在正确的行

3. **如果验证通过，扩大批量**:
   ```bash
   python start_batch_process.py --start 2 --limit 50 --yes
   ```

## 技术细节

### 飞书API Range格式测试结果:

| 方法 | API端点 | Range格式 | 结果 |
|------|---------|-----------|------|
| 1 | `/values/{sheet_id}` + params | `{"range": "ppyDFs!A2:Z4"}` | ❌ 返回540行 |
| 2 | `/values_batch_get` | `{"ranges": ["ppyDFs!A2:Z4"]}` | ✅ 返回3行 |
| 3 | `/values/{range_encoded}` | URL编码的range | ✅ 返回3行 |

**选择方法3**: 更简单，无需批量接口

### Range编码示例:
```
原始: ppyDFs!A2:Z4
编码: ppyDFs%21A2%3AZ4  (! → %21, : → %3A)
最终URL: https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{token}/values/ppyDFs%21A2%3AZ4
```

---

**修复完成时间**: 2025-10-27 14:10
**修复工程师**: Claude
**修复状态**: ✅ 完成并验证
