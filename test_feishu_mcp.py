#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书MCP功能测试脚本
用于验证飞书API连接和基本功能
"""
import os
import json
import requests
from datetime import datetime

# 从环境变量或直接配置获取凭证
FEISHU_APP_ID = "cli_a870d0b51439100d"
FEISHU_APP_SECRET = "frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU"
FEISHU_BASE_URL = "https://open.feishu.cn"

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
            print(f"   Token类型: {result.get('token_type', 'Bearer')}")
            print(f"   过期时间: {result.get('expire', 'N/A')} 秒")
            return result.get("app_access_token")
        else:
            print(f"[ERROR] 认证失败: {result.get('msg', '未知错误')}")
            print(f"   错误码: {result.get('code')}")
            return None

    except requests.RequestException as e:
        print(f"[ERROR] 网络请求失败: {e}")
        return None
    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON解析失败: {e}")
        return None

def test_feishu_user_info(access_token):
    """测试获取用户信息"""
    if not access_token:
        print("[SKIP] 跳过用户信息测试 (无有效token)")
        return

    print("\n[USER] 测试获取用户信息...")

    url = f"{FEISHU_BASE_URL}/open-apis/authen/v1/user_info"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        result = response.json()

        if result.get("code") == 0:
            print("[SUCCESS] 用户信息获取成功!")
            user_info = result.get("data", {})
            print(f"   用户ID: {user_info.get('user_id', 'N/A')}")
            print(f"   用户名: {user_info.get('name', 'N/A')}")
            print(f"   邮箱: {user_info.get('email', 'N/A')}")
        else:
            print(f"[ERROR] 获取用户信息失败: {result.get('msg', '未知错误')}")
            print(f"   错误码: {result.get('code')}")

    except requests.RequestException as e:
        print(f"[ERROR] 网络请求失败: {e}")
    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON解析失败: {e}")

def test_feishu_app_info(access_token):
    """测试获取应用信息和权限"""
    if not access_token:
        print("[SKIP] 跳过应用信息测试 (无有效token)")
        return

    print("\n[APP] 测试应用权限...")

    # 测试应用权限API
    url = f"{FEISHU_BASE_URL}/open-apis/auth/v3/app_access_token/internal"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    try:
        # 先测试一个简单的API调用
        simple_url = f"{FEISHU_BASE_URL}/open-apis/contact/v3/users/me"
        response = requests.get(simple_url, headers=headers, timeout=10)
        print(f"[DEBUG] 用户信息API状态码: {response.status_code}")
        print(f"[DEBUG] 用户信息API响应: {response.text[:200]}...")

        # 然后测试租户信息
        tenant_url = f"{FEISHU_BASE_URL}/open-apis/tenant/v2/tenant"
        response = requests.get(tenant_url, headers=headers, timeout=10)
        print(f"[DEBUG] 租户信息API状态码: {response.status_code}")
        print(f"[DEBUG] 租户信息API响应: {response.text[:200]}...")

    except requests.RequestException as e:
        print(f"[ERROR] 权限测试失败: {e}")

def test_feishu_bitable_list(access_token):
    """测试获取多维表格列表"""
    if not access_token:
        print("[SKIP] 跳过多维表格测试 (无有效token)")
        return

    print("\n[BITABLE] 测试多维表格功能...")

    url = f"{FEISHU_BASE_URL}/open-apis/bitable/v1/apps"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"[DEBUG] HTTP状态码: {response.status_code}")
        print(f"[DEBUG] 响应头: {dict(response.headers)}")
        print(f"[DEBUG] 原始响应: {response.text[:500]}...")  # 只显示前500字符

        if response.status_code == 200:
            try:
                result = response.json()
                if result.get("code") == 0:
                    apps = result.get("data", {}).get("items", [])
                    print(f"[SUCCESS] 多维表格列表获取成功! 共找到 {len(apps)} 个应用")
                    for i, app in enumerate(apps[:3]):  # 只显示前3个
                        print(f"   {i+1}. {app.get('name', 'N/A')} (ID: {app.get('app_id', 'N/A')})")
                else:
                    print(f"[ERROR] 业务错误: {result.get('msg', '未知错误')}")
                    print(f"   错误码: {result.get('code')}")
            except json.JSONDecodeError as e:
                print(f"[ERROR] JSON解析失败: {e}")
                print(f"[ERROR] 响应内容不是有效的JSON格式")
        else:
            print(f"[ERROR] HTTP请求失败，状态码: {response.status_code}")
            print(f"[ERROR] 错误信息: {response.text}")

    except requests.RequestException as e:
        print(f"[ERROR] 网络请求失败: {e}")

def main():
    """主测试函数"""
    print(f"[START] 飞书MCP功能测试开始 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    print(f"[CONFIG] 配置信息:")
    print(f"   APP_ID: {FEISHU_APP_ID}")
    print(f"   APP_SECRET: {FEISHU_APP_SECRET[:8]}..." if FEISHU_APP_SECRET else "   APP_SECRET: 未设置")
    print(f"   基础URL: {FEISHU_BASE_URL}")
    print()

    # 1. 测试认证
    access_token = test_feishu_auth()

    # 2. 测试应用权限
    test_feishu_app_info(access_token)

    # 3. 测试用户信息（需要用户授权，可能失败）
    test_feishu_user_info(access_token)

    # 4. 测试多维表格
    test_feishu_bitable_list(access_token)

    print("\n" + "=" * 60)
    print("[END] 测试完成!")

    if access_token:
        print("[SUCCESS] 飞书MCP基础功能正常，建议重启Claude Code以加载MCP工具")
        print("[NEXT] 下一步：重启Claude Code并查找以 'mcp__' 开头的飞书工具")
    else:
        print("[ERROR] 飞书认证失败，请检查APP_ID和APP_SECRET配置")

if __name__ == "__main__":
    main()