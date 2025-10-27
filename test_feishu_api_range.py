#!/usr/bin/env python3
"""测试飞书API的range参数"""
import requests
import json

APP_ID = 'cli_a870d0b51439100d'
APP_SECRET = 'frOadVPp6RA5rfx7Rmd5VeSoUYggUTFU'
BASE_URL = "https://open.feishu.cn/open-apis"
SPREADSHEET_TOKEN = "ZvYissq5khBkkStwMzrcBrj3nde"
SHEET_ID = "ppyDFs"

# 获取token
token_url = f"{BASE_URL}/auth/v3/tenant_access_token/internal"
token_resp = requests.post(token_url, json={"app_id": APP_ID, "app_secret": APP_SECRET})
token = token_resp.json()["tenant_access_token"]

print("=" * 80)
print("测试不同的range格式")
print("=" * 80)

# 方法1：当前使用的方法
print("\n方法1: /values/{sheet_id} + params range")
url1 = f"{BASE_URL}/sheets/v2/spreadsheets/{SPREADSHEET_TOKEN}/values/{SHEET_ID}"
headers = {"Authorization": f"Bearer {token}"}
params1 = {"range": f"{SHEET_ID}!A2:Z4"}
resp1 = requests.get(url1, headers=headers, params=params1)
result1 = resp1.json()
if result1.get("code") == 0:
    count1 = len(result1.get("data", {}).get("valueRange", {}).get("values", []))
    print(f"   返回行数: {count1}")
else:
    print(f"   错误: {result1}")

# 方法2：在URL中指定range
print("\n方法2: /values_batch_get")
url2 = f"{BASE_URL}/sheets/v2/spreadsheets/{SPREADSHEET_TOKEN}/values_batch_get"
params2 = {"ranges": [f"{SHEET_ID}!A2:Z4"]}
resp2 = requests.get(url2, headers=headers, params=params2)
result2 = resp2.json()
if result2.get("code") == 0:
    value_ranges = result2.get("data", {}).get("valueRanges", [])
    if value_ranges:
        count2 = len(value_ranges[0].get("values", []))
        print(f"   返回行数: {count2}")
else:
    print(f"   错误: {result2}")

# 方法3：直接在URL路径中指定range（需要URL编码）
import urllib.parse
print("\n方法3: /values/{range} (URL编码)")
range_encoded = urllib.parse.quote(f"{SHEET_ID}!A2:Z4")
url3 = f"{BASE_URL}/sheets/v2/spreadsheets/{SPREADSHEET_TOKEN}/values/{range_encoded}"
resp3 = requests.get(url3, headers=headers)
result3 = resp3.json()
if result3.get("code") == 0:
    count3 = len(result3.get("data", {}).get("valueRange", {}).get("values", []))
    print(f"   返回行数: {count3}")
else:
    print(f"   错误: {result3}")

print("\n" + "=" * 80)
