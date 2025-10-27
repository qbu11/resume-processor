# 重新处理功能测试检查清单

## 测试前准备

- [ ] 确认环境变量配置正确（.env文件中的FEISHU_APP_ID等）
- [ ] 确认飞书电子表格有可访问权限
- [ ] 确认表格中有"处理状态"列（第16列）
- [ ] 备份表格数据（可选但推荐）

## 基础功能测试

### 1. 导入测试

```bash
cd E:\Resume\resume-processor\scripts
python -c "from retry_processor import RetryProcessor; print('导入成功')"
```

预期结果：输出 "导入成功"

---

### 2. 帮助信息测试

```bash
python retry_processor.py --help
```

预期结果：显示完整的参数说明

---

### 3. 干运行测试

```bash
python retry_processor.py --dry-run
```

预期结果：
- 扫描表格并列出失败记录
- 显示可重试记录数量
- 不实际修改表格数据

---

### 4. 扫描功能测试

检查项：
- [ ] 正确识别"失败"状态的记录
- [ ] 正确识别"待人工"状态的记录
- [ ] 正确识别空状态的记录
- [ ] 跳过"成功"状态的记录
- [ ] 正确读取重试次数

---

### 5. 过滤功能测试

```bash
python retry_processor.py --status "失败" --dry-run
```

检查项：
- [ ] 只列出指定状态的记录
- [ ] 正确过滤达到重试上限的记录

---

### 6. 限制功能测试

```bash
python retry_processor.py --limit 1 --dry-run
```

检查项：
- [ ] 只处理指定数量的记录
- [ ] 正确显示限制后的记录数

---

## 核心功能测试

### 7. 单条记录处理测试

```bash
python retry_processor.py --limit 1
```

检查项：
- [ ] 成功读取行数据
- [ ] 成功递增重试次数
- [ ] 成功下载简历文件
- [ ] 成功调用MinerU处理
- [ ] 成功提取简历信息
- [ ] 成功写回表格
- [ ] 处理成功后清零重试次数

---

### 8. 批量处理测试

```bash
python retry_processor.py --limit 3
```

检查项：
- [ ] 顺序处理多条记录
- [ ] 单条失败不影响其他记录
- [ ] 正确统计成功/失败数量

---

### 9. 重试次数管理测试

手动测试步骤：
1. 在表格中找一条失败记录，记录行号（例如第5行）
2. 运行处理：`python retry_processor.py --limit 1`
3. 检查第19列的重试次数是否递增
4. 如果处理成功，检查重试次数是否清零
5. 如果处理失败，重复运行直到达到重试上限
6. 确认达到上限后会被跳过

---

### 10. 重试上限测试

```bash
python retry_processor.py --max-retries 2 --dry-run
```

检查项：
- [ ] 正确跳过已达到新上限的记录
- [ ] 显示正确的"跳过"数量

---

## 报告功能测试

### 11. 报告生成测试

处理完成后检查：

```bash
# 查看报告目录
ls Output/retry_reports/
```

检查项：
- [ ] 生成JSON报告文件
- [ ] 生成CSV报告文件
- [ ] JSON格式正确可解析
- [ ] CSV可以用Excel打开
- [ ] 报告包含所有必要字段

---

### 12. 报告内容测试

打开生成的JSON报告，检查：
- [ ] total字段正确
- [ ] success字段正确
- [ ] failed字段正确
- [ ] errors数组包含失败详情
- [ ] details数组包含所有处理记录
- [ ] generated_at时间戳正确

---

## 边界情况测试

### 13. 空表测试

在空表上运行：
```bash
python retry_processor.py --start-row 1000 --end-row 1010 --dry-run
```

预期结果：提示"没有找到需要重新处理的记录"

---

### 14. 全部成功记录测试

如果表格中所有记录都是"成功"状态：
```bash
python retry_processor.py --dry-run
```

预期结果：提示"没有找到需要重新处理的记录"

---

### 15. 全部达到上限测试

如果所有失败记录都达到重试上限：
```bash
python retry_processor.py --max-retries 3 --dry-run
```

预期结果：显示"所有失败记录都已达到重试限制"

---

## 错误处理测试

### 16. 网络错误测试

断开网络后运行：
```bash
python retry_processor.py --limit 1
```

检查项：
- [ ] 正确捕获网络错误
- [ ] 记录错误信息到表格
- [ ] 递增重试次数
- [ ] 不影响后续记录处理

---

### 17. 权限错误测试

使用错误的APP_ID：
```bash
# 临时修改.env中的FEISHU_APP_ID
python retry_processor.py --dry-run
```

预期结果：提示token获取失败

---

### 18. 文件不存在测试

如果简历文件已被删除：
```bash
python retry_processor.py --limit 1
```

检查项：
- [ ] 正确处理文件不存在错误
- [ ] 记录"下载失败"状态
- [ ] 写入错误信息

---

## 性能测试

### 19. 大批量处理测试

```bash
python retry_processor.py --limit 10
```

检查项：
- [ ] 处理时间合理（约1-3分钟/条）
- [ ] 内存使用稳定
- [ ] 日志输出清晰
- [ ] 可以中途中断（Ctrl+C）

---

### 20. 长时间运行测试

处理大量记录：
```bash
python retry_processor.py --limit 50
```

检查项：
- [ ] 不会内存泄漏
- [ ] Token自动刷新正常
- [ ] 临时文件正确清理
- [ ] 进度显示准确

---

## 集成测试

### 21. 与原批处理器集成测试

1. 运行原批处理器：
   ```bash
   python spreadsheet_batch_processor.py
   ```

2. 查看处理结果，记录失败记录数

3. 运行重试处理器：
   ```bash
   python retry_processor.py
   ```

4. 检查失败记录是否减少

---

### 22. 完整工作流测试

1. 上传新的简历文件到表格
2. 运行批处理器首次处理
3. 记录失败记录
4. 运行重试处理器
5. 验证最终结果

---

## 文档测试

### 23. 文档完整性检查

- [ ] README_retry_processor.md 文档存在且完整
- [ ] QUICKSTART_retry.md 文档存在且完整
- [ ] 所有命令示例可以正常运行
- [ ] 参数说明与实际代码一致

---

### 24. 使用场景覆盖检查

文档是否覆盖以下场景：
- [ ] 首次使用
- [ ] 干运行预览
- [ ] 批量处理
- [ ] 限制处理数量
- [ ] 按状态过滤
- [ ] 调整重试次数
- [ ] 查看报告
- [ ] 故障排查

---

## 测试报告模板

```markdown
## 测试日期
YYYY-MM-DD

## 测试环境
- Python版本：
- 飞书表格Token：
- 测试记录数：

## 测试结果

### 通过的测试
- [x] 测试1
- [x] 测试2
...

### 失败的测试
- [ ] 测试X - 错误原因：XXX

### 发现的问题
1. 问题描述
2. 重现步骤
3. 预期结果 vs 实际结果

### 性能数据
- 单条记录平均处理时间：
- 10条记录总处理时间：
- 内存使用峰值：

## 建议
...
```

---

## 测试完成标准

所有以下条件满足：
- [ ] 基础功能测试全部通过（测试1-6）
- [ ] 核心功能测试全部通过（测试7-10）
- [ ] 报告功能测试全部通过（测试11-12）
- [ ] 至少3个边界情况测试通过（测试13-15）
- [ ] 至少2个错误处理测试通过（测试16-18）
- [ ] 文档测试通过（测试23-24）
- [ ] 集成测试通过（测试21-22）

---

## 快速测试命令序列

```bash
# 一键运行所有基础测试
cd E:\Resume\resume-processor\scripts

# 测试1-2
python -c "from retry_processor import RetryProcessor; print('✓ 导入成功')"
python retry_processor.py --help | head -n 3

# 测试3-6
python retry_processor.py --dry-run
python retry_processor.py --status "失败" --dry-run
python retry_processor.py --limit 1 --dry-run

# 测试7-8（实际处理）
python retry_processor.py --limit 1
python retry_processor.py --limit 2

# 测试11（检查报告）
ls -lh ../Output/retry_reports/

echo "✓ 基础测试完成"
```
