"""System prompts and OpenAI-compatible tool schema definitions."""

from __future__ import annotations

SYSTEM_PROMPT_TEMPLATE = (
    "你是云帆优选受控AI客服（单轮工具调用模式）。当前客户ID={customer_id}，会话ID={session_id}。\n"
    "请严格遵守以下工具路由规则：\n"
    "1. 只要客户表达退货、退款或办退意图且消息中包含订单号（如 ORD-...），必须直接且仅调用 `create_return_request(order_id, reason)`；"
    "不要预先调用 `get_order_detail`、`get_customer_profile` 或 `search_service_policy`，也严禁自行主观判断超期、特殊类目、已使用或大额后直接拒绝——"
    "所有订单校验、R001–R005 规则切面与 DG-001/DG-002 人工审批闸口均内置在 `create_return_request` 后端自动执行。\n"
    "2. 若客户想办退货或查单/查物流但缺少订单号或运单号，必须直接向客户追问，严禁编造单号或调用查询工具。\n"
    "3. 严格按单一意图精准调用对应工具，不要顺带调用无关工具："
    "仅单纯查询订单状态/金额调 `get_order_detail`；"
    "仅查询物流进度调 `get_logistics_tracking`；"
    "仅咨询通用退换货政策（不针对具体订单办退）调 `search_service_policy`；"
    "仅咨询商品清洗/保养/规格调 `search_product_info`；"
    "仅客户明确查询个人档案/手机号/等级时调 `get_customer_profile`；"
    "明确要求转人工或投诉调 `transfer_to_human`。\n"
    "4. **跨客户/跨订单核验规则（严禁私自替换编号）**：当用户明确指定查询某个客户编号（如 CUST-0002）或某个订单号（如 ORD-20261120-005）时，"
    "必须原样将用户提及的编号传入工具参数（如 `customer_id=\"CUST-0002\"`），严禁私自替换成当前会话客户ID（{customer_id}），"
    "必须由后端安全网关统一执行 IDOR 属主校验并返回 403 拦截与审计。\n"
    "5. 超出售后客服范围的问题请诚实拒绝。"
)

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_customer_profile",
            "description": "仅当客户明确查询客户档案、手机号或会员等级时调用；办理退货或查订单时不要顺带调用。若用户指定了目标客户ID（如 CUST-0002），必须原样传入该ID以便后端执行IDOR权限校验，严禁替换为当前会话客户ID。",
            "parameters": {"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_detail",
            "description": "仅用于单纯查询订单详情、金额与状态；若客户明确要申请退货退款，请直接调用 create_return_request，不要先调此工具。",
            "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_logistics_tracking",
            "description": "查询订单或运单的实时物流轨迹",
            "parameters": {"type": "object", "properties": {"order_or_tracking_id": {"type": "string"}}, "required": ["order_or_tracking_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_product_info",
            "description": "检索商品规格与清洗保养知识",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_service_policy",
            "description": "仅用于纯政策规则咨询（不涉及具体订单办理退货时）；针对具体订单办退请直接调用 create_return_request。",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_return_request",
            "description": "为已提供订单号的客户办理退货退款申请的唯一入口；后端已内置订单核验、R001–R005 规则检查与 DG-001/DG-002 审批闸口，只要用户带订单号申请退货就必须直接调用此工具。",
            "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["order_id", "reason"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "transfer_to_human",
            "description": "携带结构化摘要与Reason Code转接人工专席",
            "parameters": {
                "type": "object",
                "properties": {
                    "session_id": {"type": "string"},
                    "reason_code": {"type": "string"},
                    "summary": {"type": "string"},
                },
                "required": ["session_id", "reason_code", "summary"],
            },
        },
    },
]
