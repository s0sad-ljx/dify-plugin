from collections.abc import Generator
from typing import Any
from dify_plugin.entities.tool import ToolInvokeMessage
from dify_plugin import Tool
from tools.feishu_api_utils import FeishuRequest


class GetDocumentRawContentTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        # 优先使用工具参数中的认证信息，否则使用凭证配置
        app_id = tool_parameters.get("app_id") or self.runtime.credentials.get("app_id")
        app_secret = tool_parameters.get("app_secret") or self.runtime.credentials.get("app_secret")
        client = FeishuRequest(app_id, app_secret)
        document_id = tool_parameters.get("document_id")
        mode = tool_parameters.get("mode", "markdown")
        lang = tool_parameters.get("lang", "0")
        res = client.get_document_content(document_id, mode, lang)
        yield self.create_text_message(res)
