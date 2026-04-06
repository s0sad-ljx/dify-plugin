#!/usr/bin/env python3
"""
飞书文档工具测试脚本
用法: python test_tools.py [method] [args...]

示例:
    python test_tools.py get_document_content <document_id>
    python test_tools.py create_document <title> <content>
    python test_tools.py write_document <document_id> <content>
    python test_tools.py list_document_blocks <document_id>
"""
import os
import sys
import asyncio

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


def test_get_document_content(document_id: str, mode: str = "markdown", lang: str = "0"):
    """测试获取文档内容"""
    document_id="N8rVdwtv8omLQ5x9FC5cCJBsn2d"
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"获取文档内容 (document_id={document_id}, mode={mode}, lang={lang})...")
    content = client.get_document_content(document_id, mode, lang)

    print(f"✓ 成功获取文档内容，长度: {len(content)} 字符")
    print("\n--- 内容预览 (前500字) ---")
    print(content[:500])
    if len(content) > 500:
        print("...")
    return content


def test_create_document(title: str, content: str = "", folder_token: str = ""):
    """测试创建文档"""

    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"创建文档 (title={title}, folder_token={folder_token})...")
    result = client.create_document(title, content, folder_token)

    print(f"✓ 创建成功!")
    print(f"  文档Token: {result['data']['token']}")
    print(f"  文档URL:  {result['data']['url']}")
    return result


def test_write_document(document_id: str, content: str, position: str = "end"):
    """测试写入文档"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"写入文档 (document_id={document_id}, position={position})...")
    print(f"内容: {content[:100]}...")

    result = client.write_document(document_id, content, position)

    print(f"✓ 写入成功!")
    return result


def test_list_document_blocks(document_id: str, page_token: str = ""):
    """测试获取文档块列表"""
    app_id, app_secret = get_credentials()
    client = FeishuRequest(app_id, app_secret)

    print(f"获取文档块列表 (document_id={document_id})...")
    result = client.list_document_blocks(document_id, page_token)

    print(f"✓ 成功!")
    print(f"  page_token: {result.get('page_token', '')}")
    print(f"  has_more: {result.get('has_more', False)}")

    blocks = result.get("items", [])
    print(f"  块数量: {len(blocks)}")

    for i, block in enumerate(blocks[:5]):
        block_type = block.get("block_type")
        print(f"    [{i+1}] block_type={block_type}")

    return result


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n可用方法:")
        print("  get_document_content <document_id> [mode] [lang]")
        print("  create_document <title> [content] [folder_token]")
        print("  write_document <document_id> <content> [position]")
        print("  list_document_blocks <document_id> [page_token]")
        print("\n先设置环境变量:")
        print("  export FEISHU_APP_ID=your_app_id")
        print("  export FEISHU_APP_SECRET=your_app_secret")
        sys.exit(1)

    method = sys.argv[1]
    args = sys.argv[2:]

    try:
        if method == "get_token":
            test_get_tenant_access_token()

        elif method == "get_document_content":
            document_id = args[0] if len(args) > 0 else input("输入 document_id: ")
            mode = args[1] if len(args) > 1 else "markdown"
            lang = args[2] if len(args) > 2 else "0"
            test_get_document_content(document_id, mode, lang)

        elif method == "create_document":
            title = args[0] if len(args) > 0 else input("输入文档标题: ")
            content = args[1] if len(args) > 1 else input("输入文档内容(可选): ")
            folder_token = args[2] if len(args) > 2 else ""
            test_create_document(title, content, folder_token)

        elif method == "write_document":
            document_id = args[0] if len(args) > 0 else input("输入 document_id: ")
            content = args[1] if len(args) > 1 else input("输入内容: ")
            position = args[2] if len(args) > 2 else "end"
            test_write_document(document_id, content, position)

        elif method == "list_document_blocks":
            document_id = args[0] if len(args) > 0 else input("输入 document_id: ")
            page_token = args[1] if len(args) > 1 else ""
            test_list_document_blocks(document_id, page_token)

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