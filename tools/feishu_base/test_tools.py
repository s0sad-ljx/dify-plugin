#!/usr/bin/env python3
"""
飞书多维表格(bitable)工具测试脚本
用法: python test_tools.py [method] [args...]

示例:
    python test_tools.py create_base <name> [folder_token]
    python test_tools.py get_base_info <app_token>
    python test_tools.py create_table <app_token> <table_name>
    python test_tools.py list_tables <app_token>
    python test_tools.py add_records <app_token> <table_id> <records_json>
    python test_tools.py read_records <app_token> <table_id> <record_ids_json>
    python test_tools.py update_records <app_token> <table_id> <records_json>
    python test_tools.py delete_records <app_token> <table_id> <record_ids_json>
    python test_tools.py search_records <app_token> <table_id> [field_names] [filters]
    python test_tools.py delete_tables <app_token> <table_ids_json>
"""
import os
import sys

# 确保可以导入 tools 模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tools.feishu_api_utils import FeishuRequest


def get_credentials():
    """获取飞书凭证"""
    # 优先使用环境变量
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    if not app_id or not app_secret:
        # 尝试从 .env 文件读取
        env_file = os.path.join(os.path.dirname(__file__), ".env")
        if os.path.exists(env_file):
            with open(env_file, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        if "=" in line:
                            key, value = line.split("=", 1)
                            if key == "FEISHU_APP_ID":
                                app_id = value.strip()
                            elif key == "FEISHU_APP_SECRET":
                                app_secret = value.strip()

    if not app_id or not app_secret:
        raise ValueError("请设置 FEISHU_APP_ID 和 FEISHU_APP_SECRET 环境变量")

    return app_id, app_secret


def test_get_tenant_access_token():
    """测试获取 tenant_access_token"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)
    token = client.tenant_access_token
    print(f"✓ 获取 Token 成功: {token[:30]}...")
    return client


def test_create_base(name: str, folder_token: str = ""):
    """测试创建多维表格"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"创建多维表格 (name={name}, folder_token={folder_token})...")
    result = client.create_base(name, folder_token)

    print(f"✓ 创建成功!")
    print(f"  App Token: {result.get('app_token', '')}")
    return result


def test_get_base_info(app_token: str):
    """测试获取多维表格信息"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"获取多维表格信息 (app_token={app_token})...")
    result = client.get_base_info(app_token)

    print(f"✓ 成功!")
    print(f"  App Name: {result.get('name', '')}")
    print(f"  App Token: {result.get('app_token', '')}")
    return result


def test_create_table(app_token: str, table_name: str, fields: str):
    """测试创建表"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"创建表 (app_token={app_token}, table_name={table_name})...")
    result = client.create_table(app_token, table_name, "", fields)

    print(f"✓ 创建成功!")
    print(f"  Table ID: {result.get('table_id', '')}")
    print(f"  Table Name: {result.get('name', '')}")
    return result


def test_list_tables(app_token: str):
    """测试列出所有表"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"列出所有表 (app_token={app_token})...")
    result = client.list_tables(app_token, "")

    print(f"✓ 成功!")
    print(f"  Page Token: {result.get('page_token', '')}")
    print(f"  Has More: {result.get('has_more', False)}")

    tables = result.get("items", [])
    print(f"  表数量: {len(tables)}")
    for i, table in enumerate(tables[:5]):
        print(f"    [{i+1}] {table.get('table_id')}: {table.get('name')}")

    return result


def test_add_records(app_token: str, table_id: str, records: str):
    """测试添加记录"""
    import json

    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"添加记录 (app_token={app_token}, table_id={table_id})...")
    print(f"  Records: {records[:100]}...")

    result = client.add_records(app_token, table_id, "", records)

    print(f"✓ 添加成功!")
    print(f"  添加数量: {len(result.get('records', []))}")
    return result


def test_read_records(app_token: str, table_id: str, record_ids: str):
    """测试读取记录"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"读取记录 (app_token={app_token}, table_id={table_id})...")
    print(f"  Record IDs: {record_ids}")

    result = client.read_records(app_token, table_id, "", record_ids)

    print(f"✓ 成功!")
    print(f"  记录数量: {len(result.get('items', []))}")
    for i, item in enumerate(result.get('items', [])[:3]):
        print(f"    [{i+1}] record_id: {item.get('record_id', '')}")
    return result


def test_update_records(app_token: str, table_id: str, records: str):
    """测试更新记录"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"更新记录 (app_token={app_token}, table_id={table_id})...")
    print(f"  Records: {records[:100]}...")

    result = client.update_records(app_token, table_id, "", records, "open_id")

    print(f"✓ 更新成功!")
    print(f"  更新数量: {len(result.get('records', []))}")
    return result


def test_delete_records(app_token: str, table_id: str, record_ids: str):
    """测试删除记录"""
    import json

    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"删除记录 (app_token={app_token}, table_id={table_id})...")
    print(f"  Record IDs: {record_ids}")

    result = client.delete_records(app_token, table_id, "", record_ids)

    print(f"✓ 删除成功!")
    return result


def test_search_records(app_token: str, table_id: str, field_names: str = "[]", filters: str = "{}"):
    """测试搜索记录"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"搜索记录 (app_token={app_token}, table_id={table_id})...")
    print(f"  Field Names: {field_names}")
    print(f"  Filters: {filters}")

    result = client.search_record(app_token, table_id, "", "", field_names, "", "", "", False, "open_id", 20)

    print(f"✓ 成功!")
    print(f"  Page Token: {result.get('page_token', '')}")
    print(f"  Has More: {result.get('has_more', False)}")

    records = result.get("items", [])
    print(f"  记录数量: {len(records)}")
    return result


def test_delete_tables(app_token: str, table_ids: str):
    """测试删除表"""
    import json

    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"删除表 (app_token={app_token}, table_ids={table_ids})...")

    result = client.delete_tables(app_token, table_ids, "")

    print(f"✓ 删除成功!")
    return result


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n可用方法:")
        print("  create_base <name> [folder_token]")
        print("  get_base_info <app_token>")
        print("  create_table <app_token> <table_name>")
        print("  list_tables <app_token>")
        print("  add_records <app_token> <table_id> <records_json>")
        print("  read_records <app_token> <table_id> <record_ids_json>")
        print("  update_records <app_token> <table_id> <records_json>")
        print("  delete_records <app_token> <table_id> <record_ids_json>")
        print("  search_records <app_token> <table_id> [field_names] [filters]")
        print("  delete_tables <app_token> <table_ids_json>")
        print("\n先设置环境变量:")
        print("  export FEISHU_APP_ID=your_app_id")
        print("  export FEISHU_APP_SECRET=your_app_secret")
        sys.exit(1)

    method = sys.argv[1]
    args = sys.argv[2:]

    try:
        if method == "get_token":
            test_get_tenant_access_token()

        elif method == "create_base":
            name = args[0] if len(args) > 0 else input("输入多维表格名称: ")
            folder_token = args[1] if len(args) > 1 else ""
            test_create_base(name, folder_token)

        elif method == "get_base_info":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            test_get_base_info(app_token)

        elif method == "create_table":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            table_name = args[1] if len(args) > 1 else input("输入表名称: ")
            fields = args[2] if len(args) > 1 else input("输入列名: ")
            test_create_table(app_token, table_name,fields)

        elif method == "list_tables":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            test_list_tables(app_token)

        elif method == "add_records":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            table_id = args[1] if len(args) > 1 else input("输入 table_id: ")
            records = args[2] if len(args) > 2 else input("输入 records JSON: ")
            test_add_records(app_token, table_id, records)

        elif method == "read_records":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            table_id = args[1] if len(args) > 1 else input("输入 table_id: ")
            record_ids = args[2] if len(args) > 2 else input("输入 record_ids JSON: ")
            test_read_records(app_token, table_id, record_ids)

        elif method == "update_records":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            table_id = args[1] if len(args) > 1 else input("输入 table_id: ")
            records = args[2] if len(args) > 2 else input("输入 records JSON: ")
            test_update_records(app_token, table_id, records)

        elif method == "delete_records":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            table_id = args[1] if len(args) > 1 else input("输入 table_id: ")
            record_ids = args[2] if len(args) > 2 else input("输入 record_ids JSON: ")
            test_delete_records(app_token, table_id, record_ids)

        elif method == "search_records":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            table_id = args[1] if len(args) > 1 else input("输入 table_id: ")
            field_names = args[2] if len(args) > 2 else "[]"
            filters = args[3] if len(args) > 3 else "{}"
            test_search_records(app_token, table_id, field_names, filters)

        elif method == "delete_tables":
            app_token = args[0] if len(args) > 0 else input("输入 app_token: ")
            table_ids = args[1] if len(args) > 1 else input("输入 table_ids JSON: ")
            test_delete_tables(app_token, table_ids)

        else:
            print(f"未知方法: {method}")
            sys.exit(1)

    except Exception as e:
        print(f"✗ 错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()