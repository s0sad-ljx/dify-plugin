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

        # 关键修改：直接返回对象，不转字符串
        converted_data = [{"fields": item} for item in data]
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
            {"fields": record["fields"], "record_id": record["record_id"]}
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
        url = f"{self.API_BASE_URL}/docx/v1/documents"
        payload = {"title": title, "folder_token": folder_token}
        res = self._send_request(url, payload=payload)

        document_id = res["data"]["document"]["document_id"]
        document_url = res["data"]["document"]["url"]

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

    def _build_blocks(self, content: str) -> list:
        blocks = []
        lines = content.strip().split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if line.startswith("# "):
                blocks.append({"block_type": 3, "text": {"elements": [{"type": "textRun", "textRun": {"text": line[2:]}}]}})
            elif line.startswith("## "):
                blocks.append({"block_type": 4, "text": {"elements": [{"type": "textRun", "textRun": {"text": line[3:]}}]}})
            elif line.startswith("### "):
                blocks.append({"block_type": 5, "text": {"elements": [{"type": "textRun", "textRun": {"text": line[4:]}}]}})
            elif "|" in line and not line.startswith("|--"):
                cells = [c.strip() for c in line.split("|") if c.strip()]
                if cells:
                    blocks.append({
                        "block_type": 12,
                        "table": {
                            "rows": 1,
                            "columns": len(cells),
                            "cells": [[{"text": {"elements": [{"type": "textRun", "textRun": {"text": c}}]}} for c in cells]]
                        }
                    })
            else:
                blocks.append({"block_type": 1, "text": {"elements": [{"type": "textRun", "textRun": {"text": line}}]}})
        return blocks

    def write_document(self, document_id: str, content: str, position: str = "end") -> dict:
        url = f"{self.API_BASE_URL}/docx/v1/documents/{document_id}/blocks/{document_id}/children"
        index = -1 if position == "end" else 0
        children = self._build_blocks(content)
        return self._send_request(url, payload={"index": index, "children": children})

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
        print(f"payload:{payload}")
        return self._send_request(url, payload=payload).get("data", {})

    def delete_records(
        self, app_token: str, table_id: str, table_name: str, record_ids: str
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_delete"
        payload = {"records": json.loads(record_ids)}
        return self._send_request(url, payload=payload).get("data", {})

    def search_record(
        self,
        app_token: str,
        table_id: str,
        table_name: str,
        view_id: str,
        field_names: str,
        sort: str,
        filters: str,
        page_token: str,
        automatic_fields: bool = False,
        user_id_type: str = "open_id",
        page_size: int = 20,
    ) -> dict:
        # 查询记录，单次最多查询 500 行记录。
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/search"
        params = {
            "app_token": app_token,
            "table_id": table_id,
            "table_name": table_name,
            "user_id_type": user_id_type,
            "page_token": page_token,
            "page_size": page_size,
        }

        if not field_names:
            field_name_list = []
        else:
            try:
                field_name_list = json.loads(field_names)
            except json.JSONDecodeError:
                raise ValueError("The input string is not valid JSON")

        if not sort:
            sort_list = []
        else:
            try:
                sort_list = json.loads(sort)
            except json.JSONDecodeError:
                raise ValueError("The input string is not valid JSON")

        if not filters:
            filter_dict = {}
        else:
            try:
                filter_dict = json.loads(filters)
            except json.JSONDecodeError:
                raise ValueError("The input string is not valid JSON")

        payload: dict[str, Any] = {}
        if view_id:
            payload["view_id"] = view_id
        if field_names:
            payload["field_names"] = field_name_list
        if sort:
            payload["sort"] = sort_list
        if filters:
            payload["filter"] = filter_dict
        if automatic_fields:
            payload["automatic_fields"] = automatic_fields
        res: dict = self._send_request(url, params=params, payload=payload)

        if "data" in res:
            data: dict = res.get("data", {})
            return data
        return res

    def get_base_info(self, app_token: str) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}"
        res = self._send_request(url, method="GET")
        return res.get("data", {})

    def create_table(
        self, app_token: str, table_name: str, default_view_name: str, fields: str
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables"
        payload = {
            "table": {
                "name": table_name,
                "fields": json.loads(fields) if fields else []
            }
        }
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
        self,
        app_token: str,
        table_id: str,
        table_name: str,
        record_ids: str,
        user_id_type: str = "open_id",
    ) -> dict:
        url = f"{self.API_BASE_URL}/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_get"
        if not record_ids:
            record_id_list = []
        else:
            try:
                record_id_list = json.loads(record_ids)
            except json.JSONDecodeError:
                raise ValueError("The input string is not valid JSON")
        payload = {
            "record_ids": record_id_list,
            "user_id_type": user_id_type,
        }
        res: dict = self._send_request(url, method="POST", payload=payload)
        if "data" in res:
            data: dict = res.get("data", {})
            return data
        return res