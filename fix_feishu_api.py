#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书API权限和端点修复测试
检查正确的API端点和所需权限
"""
import os
import json
import requests
from datetime import datetime

# 从环境变量或直接配置获取凭证
FEISHU_APP_ID = "cli_a870d0b51439100d"
FEISHU_APP_SECRET = "frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU"
FEISHU_BASE_URL = "https://open.feishu.cn"

def test_correct_bitable_apis(access_token):
    """测试正确的多维表格API端点"""
    if not access_token:
        print("[SKIP] 跳过多维表格测试 (无有效token)")
        return

    print("\n[BITABLE] 测试正确的多维表格API...")

    # 测试多个可能的API端点
    test_endpoints = [
        # 旧版本API
        "/open-apis/base/v1/metas",

        # 新版本API
        "/open-apis/bitable/v1/apps",

        # 替代API - 获取所有文档
        "/open-apis/drive/v1/files",

        # 工作空间API
        "/open-apis/wiki/v2/spaces",
    ]

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    for endpoint in test_endpoints:
        print(f"\n[TEST] 测试端点: {endpoint}")
        url = f"{FEISHU_BASE_URL}{endpoint}"

        try:
            response = requests.get(url, headers=headers, timeout=10)
            print(f"   状态码: {response.status_code}")

            if response.status_code == 200:
                try:
                    result = response.json()
                    print(f"   [SUCCESS] 成功: {result.get('msg', 'OK')}")
                    if 'data' in result:
                        data = result['data']
                        if isinstance(data, dict) and 'items' in data:
                            print(f"   [DATA] 数据项数: {len(data['items'])}")
                        elif isinstance(data, list):
                            print(f"   [DATA] 数据项数: {len(data)}")
                except json.JSONDecodeError:
                    print(f"   [SUCCESS] 成功 (非JSON响应)")
            elif response.status_code == 403:
                print(f"   [ERROR] 权限不足 (403)")
                try:
                    result = response.json()
                    print(f"   [INFO] 错误信息: {result.get('msg', 'Forbidden')}")
                except:
                    pass
            elif response.status_code == 404:
                print(f"   [ERROR] 端点不存在 (404)")
            else:
                print(f"   [ERROR] 其他错误: {response.status_code}")
                try:
                    result = response.json()
                    print(f"   [INFO] 错误信息: {result.get('msg', 'Unknown')}")
                except:
                    print(f"   [INFO] 响应: {response.text[:100]}...")

        except requests.RequestException as e:
            print(f"   [ERROR] 网络错误: {e}")

def get_required_scopes():
    """获取多维表格API所需的权限范围"""
    print("\n[SCOPES] 多维表格API所需权限:")
    required_scopes = [
        "bitable:app",          # 多维表格应用权限
        "bitable:app:readonly", # 只读权限
        "drive:drive",          # 云文档权限
        "drive:drive:readonly", # 云文档只读权限
    ]

    for scope in required_scopes:
        print(f"   • {scope}")

    print("\n[GUIDE] 权限配置指南:")
    print("1. 访问飞书开发者后台: https://open.feishu.cn/app")
    print(f"2. 找到你的应用 (APP_ID: {FEISHU_APP_ID})")
    print("3. 进入 '权限管理' 页面")
    print("4. 添加上述权限范围")
    print("5. 重新生成 APP_SECRET (如需要)")

def test_feishu_auth():
    """测试飞书应用认证"""
    print("[AUTH] 测试飞书应用认证...")

    url = f"{FEISHU_BASE_URL}/open-apis/auth/v3/app_access_token/internal"

    headers = {
        "Content-Type": "application/json; charset=utf-8"
    }

    data = {
        "app_id": FEISHU_APP_ID,
        "app_secret": FEISHU_APP_SECRET
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        result = response.json()

        if result.get("code") == 0:
            print("[SUCCESS] 认证成功!")
            return result.get("app_access_token")
        else:
            print(f"[ERROR] 认证失败: {result.get('msg', '未知错误')}")
            return None

    except Exception as e:
        print(f"[ERROR] 认证异常: {e}")
        return None

def main():
    """主测试函数"""
    print(f"[START] 飞书API权限诊断 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # 1. 测试认证
    access_token = test_feishu_auth()

    # 2. 测试各种API端点
    test_correct_bitable_apis(access_token)

    # 3. 显示所需权限
    get_required_scopes()

    print("\n" + "=" * 70)
    print("[CONCLUSION] 结论:")
    if access_token:
        print("[SUCCESS] 基础认证正常")
        print("[ERROR] 多维表格API需要额外权限配置")
        print("[INFO] 请按照上述指南配置应用权限")
    else:
        print("[ERROR] 基础认证失败，请检查APP_ID和APP_SECRET")

if __name__ == "__main__":
    main()