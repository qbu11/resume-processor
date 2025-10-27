"""
验证迁移结果并生成最终报告
"""
import os
import sys
import requests
import json
from pathlib import Path
from dotenv import load_dotenv

# 设置输出编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

load_dotenv()

# 飞书配置
APP_ID = os.getenv('FEISHU_APP_ID', 'cli_a870d0b51439100d')
APP_SECRET = os.getenv('FEISHU_APP_SECRET')
BASE_URL = "https://open.feishu.cn/open-apis"

# 搬家目录
BASE_DIR = Path(r"E:\Resume\resume-processor\搬家")

def get_tenant_access_token():
    """获取tenant_access_token"""
    url = f"{BASE_URL}/auth/v3/tenant_access_token/internal"
    headers = {"Content-Type": "application/json; charset=utf-8"}
    data = {
        "app_id": APP_ID,
        "app_secret": APP_SECRET
    }

    response = requests.post(url, headers=headers, json=data)
    result = response.json()

    if result.get("code") == 0:
        return result.get("tenant_access_token")
    else:
        raise Exception(f"获取token失败: {result}")

def get_bitable_records(token, app_token, table_id, page_size=500, page_token=None):
    """获取多维表格的记录"""
    url = f"{BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }
    params = {
        "page_size": page_size
    }
    if page_token:
        params["page_token"] = page_token

    response = requests.get(url, headers=headers, params=params)
    return response.json()

def get_all_bitable_records(token, app_token, table_id):
    """获取所有多维表格记录"""
    all_records = []
    page_token = None

    while True:
        result = get_bitable_records(token, app_token, table_id, page_token=page_token)

        if result.get("code") != 0:
            print(f"✗ 获取记录失败: {result.get('msg')}")
            break

        data = result.get("data", {})
        records = data.get("items")
        if records:
            all_records.extend(records)

        has_more = data.get("has_more", False)
        page_token = data.get("page_token")

        if not has_more:
            break

    return all_records

def main():
    target_app_token = "UxY8byQnGaufHusM87pcgmZ2nmb"
    target_table_id = "tbl1peqv1uGZyayI"

    print("=" * 70)
    print(" " * 20 + "验证迁移结果")
    print("=" * 70)

    # 1. 获取访问令牌
    print("\n[1] 获取访问令牌...")
    token = get_tenant_access_token()
    print("✓ Token获取成功")

    # 2. 获取目标表格的所有记录
    print(f"\n[2] 获取目标多维表格的所有记录...")
    records = get_all_bitable_records(token, target_app_token, target_table_id)
    total_records = len(records)

    print(f"✓ 共获取到 {total_records} 条记录")

    # 3. 统计字段数据
    print(f"\n[3] 统计字段数据...")

    field_stats = {
        "微信号": 0,
        "简历文件": 0,
        "意向岗位": 0,
        "意向城市": 0
    }

    file_token_count = 0

    for record in records:
        fields = record.get("fields", {})

        if fields.get("微信号"):
            field_stats["微信号"] += 1

        resume_file = fields.get("简历文件")
        if resume_file:
            field_stats["简历文件"] += 1
            if "[token:" in str(resume_file):
                file_token_count += 1

        if fields.get("意向岗位"):
            field_stats["意向岗位"] += 1

        if fields.get("意向城市"):
            field_stats["意向城市"] += 1

    print(f"\n  字段填充情况:")
    for field_name, count in field_stats.items():
        percentage = (count / total_records * 100) if total_records > 0 else 0
        print(f"    {field_name}: {count}/{total_records} ({percentage:.1f}%)")

    print(f"    包含文件token的记录: {file_token_count}/{total_records} ({file_token_count/total_records*100 if total_records else 0:.1f}%)")

    # 4. 显示前几条记录
    print(f"\n[4] 前3条记录预览:")
    for i, record in enumerate(records[:3], 1):
        fields = record.get("fields", {})
        print(f"\n  记录 {i}:")
        print(f"    微信号: {fields.get('微信号', '')}")
        resume_file = fields.get('简历文件', '')
        if len(str(resume_file)) > 100:
            print(f"    简历文件: {str(resume_file)[:100]}...")
        else:
            print(f"    简历文件: {resume_file}")
        print(f"    意向岗位: {fields.get('意向岗位', '')}")
        print(f"    意向城市: {fields.get('意向城市', '')}")

    # 5. 生成验证报告
    print("\n" + "=" * 70)
    print(" " * 25 + "验证结果")
    print("=" * 70)

    print(f"\n【目标表格】")
    print(f"  多维表格Token: {target_app_token}")
    print(f"  数据表ID: {target_table_id}")
    print(f"  URL: https://u6lb91ymjl.feishu.cn/base/{target_app_token}?table={target_table_id}")

    print(f"\n【记录统计】")
    print(f"  总记录数: {total_records}")
    print(f"  预期记录数: 539")

    print(f"\n【字段完整性】")
    for field_name, count in field_stats.items():
        percentage = (count / total_records * 100) if total_records > 0 else 0
        status = "✓" if percentage > 50 else "!"
        print(f"  {status} {field_name}: {count}/{total_records} ({percentage:.1f}%)")

    print(f"  ✓ 文件token信息: {file_token_count}/{total_records} ({file_token_count/total_records*100 if total_records else 0:.1f}%)")

    print(f"\n【验证结论】")
    if total_records == 539:
        print(f"  ✓ 记录数量正确: {total_records} = 539")
    else:
        print(f"  ! 记录数量: {total_records} (预期: 539)")

    if field_stats["微信号"] > 500 and field_stats["简历文件"] > 500:
        print(f"  ✓ 核心字段数据完整")
    else:
        print(f"  ! 部分核心字段数据缺失")

    if file_token_count > 500:
        print(f"  ✓ 文件token信息已保存({file_token_count}条)")
    else:
        print(f"  ! 文件token信息不完整({file_token_count}条)")

    print("\n" + "=" * 70)

    # 保存验证报告
    validation_report = {
        "target": {
            "app_token": target_app_token,
            "table_id": target_table_id,
            "url": f"https://u6lb91ymjl.feishu.cn/base/{target_app_token}?table={target_table_id}"
        },
        "total_records": total_records,
        "expected_records": 539,
        "field_stats": field_stats,
        "file_token_count": file_token_count,
        "validation_passed": total_records == 539 and file_token_count > 500
    }

    report_path = BASE_DIR / f"final_validation_report.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(validation_report, f, ensure_ascii=False, indent=2)

    print(f"\n✓ 验证报告已保存到: {report_path}")

if __name__ == "__main__":
    main()
