from typing import Any
from collections.abc import Generator
from dify_plugin.entities.tool import ToolInvokeMessage
from dify_plugin import Tool
from tools.feishu_api_utils import FeishuRequest


class WriteDocumentTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        # 优先使用工具参数中的认证信息，否则使用凭证配置
        app_id = tool_parameters.get("app_id") or self.runtime.credentials.get("app_id")
        app_secret = tool_parameters.get("app_secret") or self.runtime.credentials.get("app_secret")
        client = FeishuRequest(app_id, app_secret)
        document_id = tool_parameters.get("document_id")
        content = tool_parameters.get("content")
        position = tool_parameters.get("position", "end")
        res = client.write_document(document_id, content, position)
        yield self.create_json_message(res)
