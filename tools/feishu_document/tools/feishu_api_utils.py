import json
from typing import Any, Optional, cast

import httpx

from dify_plugin.errors.tool import ToolProviderCredentialValidationError


def auth(credentials):
    pass


def convert_add_records(json_str):
    try:
        data = json.loads(json_str)
        if not isinstance(data, list):
            raise ValueError("Parsed data must be a list")
        converted_data = [{"fields": json.dumps(item, ensure_ascii=False)} for item in data]
        return converted_data
    except json.JSONDecodeError:
        raise ValueError("The input string is not valid JSON")
    except Exception as e:
        raise ValueError(f"An error occurred while processing the data: {e}")


def convert_update_records(json_str):
    try:
        data = json.loads(json_str)
        if not isinstance(data, list):
            raise ValueError("Parsed data must be a list")

        converted_data = [
            {"fields": json.dumps(record["fields"], ensure_ascii=False), "record_id": record["record_id"]}
            for record in data
            if "fields" in record and "record_id" in record
        ]

        if len(converted_data) != len(data):
            raise ValueError("Each record must contain 'fields' and 'record_id'")

        return converted_data
    except json.JSONDecodeError:
        raise ValueError("The input string is not valid JSON")
    except Exception as e:
        raise ValueError(f"An error occurred while processing the data: {e}")


class FeishuRequest:
    # 飞书官方域名
    API_BASE_URL = "https://open.feishu.cn/open-apis"

    def __init__(
        self,
        app_id: Optional[str] = None,
        app_secret: Optional[str] = None,
    ):
        self.app_id = app_id
        self.app_secret = app_secret
        self._tenant_access_token: Optional[str] = None

    @property
    def tenant_access_token(self) -> str:
        if not self._tenant_access_token:
            if not self.app_id or not self.app_secret:
                raise ValueError("app_id and app_secret is required")
            res = self.get_tenant_access_token(self.app_id, self.app_secret)
            self._tenant_access_token = res.get("tenant_access_token", "")
        return self._tenant_access_token

    def _send_request(
        self,
        url: str,
        method: str = "POST",
        require_token: bool = True,
        payload: Optional[dict] = None,
        params: Optional[dict] = None,
    ):
        headers = {
            "Content-Type": "application/json",
            "user-agent": "Dify",
        }
        if require_token:
            headers["Authorization"] = f"Bearer {self.tenant_access_token}"

        response = httpx.request(
            method=method.upper(),
            url=url,
            headers=headers,
            json=payload,
            params=params,
            timeout=60
        )

        try:
            res = response.json()
        except Exception:
            raise Exception(f"飞书接口返回非JSON: {response.text}")

        if res.get("code") != 0:
            raise Exception(f"飞书API错误: {res}")
        return res

    def get_tenant_access_token(self, app_id: str, app_secret: str) -> dict:
        url = f"{self.API_BASE_URL}/auth/v3/tenant_access_token/internal"
        payload = {"app_id": app_id, "app_secret": app_secret}
        return self._send_request(url, require_token=False, payload=payload)

    # ==================== 云文档（新版 docx）====================
    def create_document(self, title: str, content: str, folder_token: str = "") -> dict:
        # 1. 创建空文档
        url = f"{self.API_BASE_URL}/docx/v1/documents"
        payload = {"title": title, "folder_token": folder_token}
        res = self._send_request(url, payload=payload)

        document_id = res["data"]["document"]["document_id"]
        document_url = f"https://my.feishu.cn/docx/{document_id}"

        # 2. 写入内容（修复版）
        if content:
            self.write_document(document_id, content)

        return {
            "data": {
                "title": title,
                "url": document_url,
                "type": "docx",
                "token": document_id
            },
            "log_id": res.get("log_id", ""),
            "code": 0,
            "msg": "创建飞书文档成功，请查看"
        }

    def _detect_content_type(self, content: str) -> str:
        """自动检测内容类型是 text 还是 markdown"""
        # 将字面量 \n 转换为真实换行符，确保兼容不同格式的换行符
        content_normalized = content.replace(r'\n', '\n').replace('\\n', '\n')

        # Markdown 特征检测
        markdown_patterns = [
            r'^#\s+',           # # 标题
            r'^##\s+',          # ## 标题
            r'^###\s+',         # ### 标题
            r'^####\s+',        # #### 标题
            r'^#####\s+',       # ##### 标题
            r'^######\s+',      # ###### 标题
            r'^```',            # 代码块
            r'^\|',             # 表格
            r'^-{3,}',          # 分割线
            r'^\*\s+',          # 无序列表
            r'^-\s+',           # 无序列表
            r'^\d+\.\s+',       # 有序列表
            r'^>\s+',           # 引用
        ]
        import re
        # 逐行检查
        for line in content_normalized.split('\n'):
            for pattern in markdown_patterns:
                if re.search(pattern, line):
                    return "markdown"
        return "text"

    def _build_blocks(self, content: str, content_type: str = "text") -> list:
        """将文本转换为飞书文档块

        Args:
            content: 要转换的内容
            content_type: 内容类型，"text" 或 "markdown"
        """
        blocks = []
        lines = content.strip().split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 所有内容都作为纯文本 Block (block_type 2)
            blocks.append({"block_type": 2,
                           "text": {"elements": [{"text_run": {"content": line, "text_element_style": {}}}],
                                    "style": {}}})
        return blocks

    def convert_to_document_blocks(self, content: str, content_format: str = "markdown") -> dict:
        """将 Markdown/HTML 格式的内容转换为文档块

        Args:
            content: 要转换的内容
            content_format: 内容格式，"markdown" 或 "html"
        """
        url = f"{self.API_BASE_URL}/docx/v1/documents/blocks/convert"
        payload = {
            "content": content,
            "content_type": content_format
        }
        return self._send_request(url, payload=payload)

    def batch_insert_blocks(self, document_id: str, block_id: str, blocks: list, first_level_block_ids: list, index: int = -1, ) -> dict:
        """批量插入嵌套块到文档

        Args:
            document_id: 文档ID
            block_id: 块ID（通常使用文档ID作为根节点）
            blocks: 块列表
            index: 插入位置，-1表示末尾
        """
        url = f"{self.API_BASE_URL}/docx/v1/documents/{document_id}/blocks/{block_id}/descendant?document_revision_id=-1"
        payload = {
            "index": index,
            "children_id": first_level_block_ids,
            "descendants": blocks
        }
        return self._send_request(url, payload=payload)

    def _clean_table_merge_info(self, blocks: list) -> list:
        """去除表格块中的 merge_info 字段

        Args:
            blocks: 块列表
        """
        cleaned_blocks = []
        for block in blocks:
            if block.get("block_type") == 31 and "table" in block:  # 表格 block_type = 31
                table = block.get("table", {})
                # 删除 table 层的 merge_info
                if "merge_info" in table:
                    del table["merge_info"]
                # 删除 table.property 层的 merge_info
                if "property" in table and "merge_info" in table.get("property", {}):
                    del table["property"]["merge_info"]
            cleaned_blocks.append(block)
        return cleaned_blocks

    def write_document(self, document_id: str, content: str, position: str = "end") -> list[Any] | dict | dict[
        str, int | str] | Any:
        """写入文档内容

        支持将 Markdown/HTML 格式的内容转换为文档块并插入到文档中。

        Args:
            document_id: 文档ID
            content: 要写入的内容
            position: 插入位置，"end" 或 "start"
        """
        # 自动检测内容类型

        content_type = self._detect_content_type(content)

        if content_type == "markdown":
            # 1. 将 Markdown 转换为文档块
            convert_res = self.convert_to_document_blocks(content, "markdown")
            blocks = convert_res.get("data", {}).get("blocks", [])
            first_level_block_ids = convert_res.get("data", {}).get("first_level_block_ids", [])

            if not blocks:
                return {
                    "code": -1,
                    "msg": "内容转换失败或为空"
                }

            # 2. 去除表格块中的 merge_info 字段
            blocks = self._clean_table_merge_info(blocks)

            # 3. 批量插入块（每批最多1000个）
            index = -1 if position == "end" else 0
            batch_size = 1000

            if len(blocks) <= batch_size:
                return self.batch_insert_blocks(document_id, document_id, blocks, first_level_block_ids, index)
            else:
                # 分批插入
                results = []
                for i in range(0, len(blocks), batch_size):
                    batch = blocks[i:i + batch_size]
                    res = self.batch_insert_blocks(document_id, document_id, batch, first_level_block_ids, index if i == 0 else -1)
                    results.append(res)
                return results
        else:
            # 非 Markdown 内容使用原有逻辑
            url = f"{self.API_BASE_URL}/docx/v1/documents/{document_id}/blocks/{document_id}/children"
            index = -1 if position == "end" else 0
            children = self._build_blocks(content, content_type)
            # 过滤掉无效块，避免飞书报错 1770029
            valid_children = [block for block in children if block.get("block_type")]

            payload = {
                "index": index,
                "children": valid_children
            }
            return self._send_request(url, payload=payload)


    def get_document_content(self, document_id: str, mode: str = "markdown", lang: str = "0") -> str:
        if mode == "text":
            url = f"{self.API_BASE_URL}/docx/v1/documents/{document_id}/raw_content"
            res = self._send_request(url, method="GET")
            return res.get("data", {}).get("content", "")
        else:
            url = f"{self.API_BASE_URL}/docs/v1/content"
            params = {
                "doc_token": document_id,
                "doc_type": "docx",
                "content_type": "markdown",
                "lang": "en" if lang == "1" else "zh"
            }
            res = self._send_request(url, method="GET", params=params)
            return res.get("data", {}).get("content", "")

    def list_document_blocks(
        self, document_id: str, page_token: str, user_id_type: str = "open_id", page_size: int = 500
    ) -> dict:
        url = f"{self.API_BASE_URL}/docx/v1/documents/{document_id}/blocks"
        params = {"user_id_type": user_id_type, "page_size": page_size, "page_token": page_token}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    # ==================== 消息 ====================
    def send_bot_message(self, receive_id_type: str, receive_id: str, msg_type: str, content: str) -> dict:
        url = f"{self.API_BASE_URL}/im/v1/messages"
        params = {"receive_id_type": receive_id_type}
        payload = {"receive_id": receive_id, "msg_type": msg_type, "content": content}
        return self._send_request(url, params=params, payload=payload).get("data", {})

    def send_webhook_message(self, webhook: str, msg_type: str, content: str) -> dict:
        res = httpx.post(webhook, json={"msg_type": msg_type, "content": content}, timeout=30)
        return res.json()

    def get_chat_messages(
        self, container_id: str, start_time: str, end_time: str, page_token: str, sort_type: str = "ByCreateTimeAsc", page_size: int = 20
    ) -> dict:
        url = f"{self.API_BASE_URL}/im/v1/messages"
        params = {
            "container_id": container_id,
            "start_time": start_time,
            "end_time": end_time,
            "sort_type": sort_type,
            "page_token": page_token,
            "page_size": page_size
        }
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def get_thread_messages(self, container_id: str, page_token: str, sort_type: str = "ByCreateTimeAsc", page_size: int = 20) -> dict:
        return self.get_chat_messages(container_id, "", "", page_token, sort_type, page_size)

    # ==================== 任务 ====================
    def create_task(self, summary: str, start_time: str, end_time: str, completed_time: str, description: str) -> dict:
        url = f"{self.API_BASE_URL}/task/v1/tasks"
        payload = {
            "summary": summary,
            "description": description,
            "start_time": start_time,
            "end_time": end_time
        }
        return self._send_request(url, payload=payload).get("data", {})

    def update_task(
        self, task_guid: str, summary: str, start_time: str, end_time: str, completed_time: str, description: str
    ) -> dict:
        url = f"{self.API_BASE_URL}/task/v1/tasks/{task_guid}"
        payload = {"summary": summary, "description": description, "start_time": start_time, "end_time": end_time}
        return self._send_request(url, method="PATCH", payload=payload).get("data", {})

    def delete_task(self, task_guid: str) -> dict:
        url = f"{self.API_BASE_URL}/task/v1/tasks/{task_guid}"
        return self._send_request(url, method="DELETE")

    def add_members(self, task_guid: str, member_phone_or_email: str, member_role: str) -> dict:
        url = f"{self.API_BASE_URL}/task/v1/tasks/{task_guid}/members"
        payload = {"members": [{"email": member_phone_or_email, "role": member_role}]}
        return self._send_request(url, payload=payload)

    # ==================== 知识库 ====================
    def get_wiki_nodes(self, space_id: str, parent_node_token: str, page_token: str, page_size: int = 20) -> dict:
        url = f"{self.API_BASE_URL}/wiki/v2/spaces/{space_id}/nodes"
        params = {"parent_node_token": parent_node_token, "page_token": page_token, "page_size": page_size}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    # ==================== 日历 ====================
    def get_primary_calendar(self, user_id_type: str = "open_id") -> dict:
        url = f"{self.API_BASE_URL}/calendar/v4/users/me/calendars/primary"
        params = {"user_id_type": user_id_type}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def create_event(
        self, summary: str, description: str, start_time: str, end_time: str, attendee_ability: str,
        need_notification: bool = True, auto_record: bool = False
    ) -> dict:
        url = f"{self.API_BASE_URL}/calendar/v4/events"
        payload = {
            "summary": summary, "description": description,
            "start": {"timestamp": start_time}, "end": {"timestamp": end_time},
            "need_notification": need_notification
        }
        return self._send_request(url, payload=payload).get("data", {})

    def update_event(
        self, event_id: str, summary: str, description: str, need_notification: bool,
        start_time: str, end_time: str, auto_record: bool
    ) -> dict:
        url = f"{self.API_BASE_URL}/calendar/v4/events/{event_id}"
        payload = {}
        if summary: payload["summary"] = summary
        if description: payload["description"] = description
        if start_time: payload["start"] = {"timestamp": start_time}
        if end_time: payload["end"] = {"timestamp": end_time}
        return self._send_request(url, method="PATCH", payload=payload)

    def delete_event(self, event_id: str, need_notification: bool = True) -> dict:
        url = f"{self.API_BASE_URL}/calendar/v4/events/{event_id}"
        params = {"need_notification": need_notification}
        return self._send_request(url, method="DELETE", params=params)

    def list_events(self, start_time: str, end_time: str, page_token: str, page_size: int = 50) -> dict:
        url = f"{self.API_BASE_URL}/calendar/v4/events"
        params = {"start_time": start_time, "end_time": end_time, "page_token": page_token, "page_size": page_size}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def search_events(
        self, query: str, start_time: str, end_time: str, page_token: str, user_id_type: str = "open_id", page_size: int = 20
    ) -> dict:
        url = f"{self.API_BASE_URL}/calendar/v4/events/search"
        payload = {"query": query, "start_time": start_time, "end_time": end_time, "page_token": page_token, "page_size": page_size}
        res = self._send_request(url, payload=payload)
        return res.get("data", {})

    def add_event_attendees(self, event_id: str, attendee_phone_or_email: str, need_notification: bool = True) -> dict:
        url = f"{self.API_BASE_URL}/calendar/v4/events/{event_id}/attendees"
        payload = {"attendees": [{"email": attendee_phone_or_email}], "need_notification": need_notification}
        return self._send_request(url, payload=payload).get("data", {})

    # ==================== 表格 ====================
    def create_spreadsheet(self, title: str, folder_token: str) -> dict:
        url = f"{self.API_BASE_URL}/drive/v1/files"
        payload = {"title": title, "folder_token": folder_token, "type": "sheet"}
        return self._send_request(url, payload=payload).get("data", {})

    def get_spreadsheet(self, spreadsheet_token: str, user_id_type: str = "open_id") -> dict:
        url = f"{self.API_BASE_URL}/drive/v1/files/{spreadsheet_token}"
        params = {"user_id_type": user_id_type}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def list_spreadsheet_sheets(self, spreadsheet_token: str) -> dict:
        url = f"{self.API_BASE_URL}/sheets/v3/spreadsheets/{spreadsheet_token}/sheets"
        res = self._send_request(url, method="GET")
        return res.get("data", {})

    def add_rows(self, spreadsheet_token: str, sheet_id: str, sheet_name: str, length: int, values: str) -> dict:
        url = f"{self.API_BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values_append"
        payload = {"range": f"{sheet_name}!A1:Z1000", "values": json.loads(values)}
        return self._send_request(url, payload=payload).get("data", {})

    def add_cols(self, spreadsheet_token: str, sheet_id: str, sheet_name: str, length: int, values: str) -> dict:
        return self.add_rows(spreadsheet_token, sheet_id, sheet_name, length, values)

    def read_rows(
        self, spreadsheet_token: str, sheet_id: str, sheet_name: str, start_row: int, num_rows: int, user_id_type: str = "open_id"
    ) -> dict:
        url = f"{self.API_BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values"
        params = {"range": f"{sheet_name}!{start_row}:{start_row+num_rows-1}"}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def read_cols(
        self, spreadsheet_token: str, sheet_id: str, sheet_name: str, start_col: int, num_cols: int, user_id_type: str = "open_id"
    ) -> dict:
        col_str = chr(ord('A') + start_col - 1)
        url = f"{self.API_BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values"
        params = {"range": f"{sheet_name}!{col_str}:{col_str}{num_cols-1}"}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def read_table(
        self, spreadsheet_token: str, sheet_id: str, sheet_name: str, num_range: str, query: str, user_id_type: str = "open_id"
    ) -> dict:
        url = f"{self.API_BASE_URL}/sheets/v2/spreadsheets/{spreadsheet_token}/values"
        params = {"range": f"{sheet_name}!{num_range}"}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    # ==================== 多维表格 ====================
    def create_base(self, name: str, folder_token: str) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps"
        payload = {"name": name, "folder_token": folder_token}
        return self._send_request(url, payload=payload).get("data", {})

    def add_records(
        self, app_token: str, table_id: str, table_name: str, records: str, user_id_type: str = "open_id"
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_create"
        payload = {"records": convert_add_records(records)}
        return self._send_request(url, payload=payload).get("data", {})

    def update_records(
        self, app_token: str, table_id: str, table_name: str, records: str, user_id_type: str
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_update"
        payload = {"records": convert_update_records(records)}
        return self._send_request(url, payload=payload).get("data", {})

    def delete_records(
        self, app_token: str, table_id: str, table_name: str, record_ids: str
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_delete"
        payload = {"records": json.loads(record_ids)}
        return self._send_request(url, payload=payload).get("data", {})

    def search_record(
        self, app_token: str, table_id: str, table_name: str, view_id: str, field_names: str, sort: str,
        filters: str, page_token: str, automatic_fields: bool = False, user_id_type: str = "open_id", page_size: int = 20
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/search"
        payload = {
            "page_token": page_token,
            "page_size": page_size,
            "field_names": json.loads(field_names) if field_names else [],
            "sort": json.loads(sort) if sort else [],
            "filter": json.loads(filters) if filters else {}
        }
        res = self._send_request(url, payload=payload)
        return res.get("data", {})

    def get_base_info(self, app_token: str) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}"
        res = self._send_request(url, method="GET")
        return res.get("data", {})

    def create_table(
        self, app_token: str, table_name: str, default_view_name: str, fields: str
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables"
        payload = {"name": table_name, "fields": json.loads(fields) if fields else []}
        return self._send_request(url, payload=payload).get("data", {})

    def delete_tables(
        self, app_token: str, table_ids: str, table_names: str
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/batch_delete"
        payload = {"table_ids": json.loads(table_ids) if table_ids else []}
        return self._send_request(url, payload=payload).get("data", {})

    def list_tables(
        self, app_token: str, page_token: str, page_size: int = 20
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables"
        params = {"page_token": page_token, "page_size": page_size}
        res = self._send_request(url, method="GET", params=params)
        return res.get("data", {})

    def read_records(
        self, app_token: str, table_id: str, table_name: str, record_ids: str, user_id_type: str = "open_id"
    ) -> dict:
        records = json.loads(record_ids)
        results = []
        for rid in records:
            url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/{rid}"
            res = self._send_request(url, method="GET")
            results.append(res.get("data", {}))
        return {"items": results}