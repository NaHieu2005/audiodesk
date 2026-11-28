from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from backend.providers import get_provider
from backend.tools import Tools, OrderInput, PolicyInput, EligibilityInput, TicketInput


class State(TypedDict, total=False):
    text: str
    chat_id: str
    memory: dict
    extraction: dict
    answer: str
    sources: list
    order: dict
    items: list
    eligibility: dict
    pending: dict
    ticket: dict
    handoff: bool
    missing: list


class Workflow:
    def __init__(self, tools: Tools, provider=None):
        self.tools = tools
        self.provider = provider or get_provider()
        graph = StateGraph(State)
        for name in ["intent", "collect", "read", "validate", "propose"]:
            graph.add_node(name, getattr(self, name))
        graph.add_edge(START, "intent")
        graph.add_edge("intent", "collect")
        graph.add_conditional_edges("collect", lambda s: END if s.get("answer") else "read")
        graph.add_conditional_edges("read", lambda s: END if s.get("answer") else "validate")
        graph.add_conditional_edges(
            "validate", lambda s: "propose" if s.get("eligibility", {}).get("eligible") else END
        )
        graph.add_edge("propose", END)
        self.graph = graph.compile()

    def intent(self, state):
        extraction = self.provider.extract(state["text"], state["memory"]).model_dump(exclude_none=True)
        memory = dict(state["memory"])
        if extraction.get("order_id") and extraction["order_id"] != memory.get("order_id"):
            memory = {"intent": memory.get("intent", "other")}
        if extraction.get("item_id") and extraction["item_id"] != memory.get("item_id"):
            memory.pop("item_id", None)
        for key, value in extraction.items():
            if key == "intent" and value in ("other", "order") and memory.get("intent") == "return":
                continue
            memory[key] = value
        return {"memory": memory, "extraction": extraction}

    def collect(self, state):
        memory = state["memory"]
        intent = memory.get("intent")
        if intent in ("return", "order") and not memory.get("order_id"):
            return {"answer": "Bạn cho mình mã đơn hàng (ví dụ SF-0001) nhé.", "missing": ["order_id"]}
        if intent == "other":
            return {
                "answer": "Mình có thể tra đơn, giải thích chính sách và tiếp nhận đổi trả/bảo hành. Bạn cần hỗ trợ gì?"
            }
        return {}

    def read(self, state):
        memory = state["memory"]
        intent = memory["intent"]
        if intent == "ticket":
            if not memory.get("ticket_id"):
                return {"answer": "Bạn cho mình mã ticket nhé.", "missing": ["ticket_id"]}
            ticket = self.tools.get_ticket_status(TicketInput(ticket_id=memory["ticket_id"])).model_dump()
            return {"ticket": ticket, "answer": f"Ticket {ticket['id']}: {ticket['status']}."}
        if intent == "policy":
            sources = self.tools.search_policies(PolicyInput(query=state["text"]))
            return {
                "sources": [s.model_dump(mode="json") for s in sources],
                "answer": "\n\n".join(
                    f"{s.excerpt} [{s.policy_id} v{s.version} · {s.section}]" for s in sources
                )
                if sources
                else "Mình chưa tìm thấy bằng chứng phù hợp trong chính sách. Bạn có thể hỏi cụ thể hơn hoặc liên hệ nhân viên.",
                "handoff": not bool(sources),
            }
        args = OrderInput(order_id=memory["order_id"])
        order = self.tools.get_order(args).model_dump()
        items = [i.model_dump() for i in self.tools.list_order_items(args)]
        if intent == "order":
            return {
                "order": order,
                "items": items,
                "answer": f"Đơn {order['id']}: {order['status']}. Mã vận chuyển giả lập: {order['tracking']}.",
            }
        result = {"order": order, "items": items}
        if len(items) == 1 and not memory.get("item_id"):
            memory = {**memory, "item_id": items[0]["id"]}
        if memory.get("item_id") not in [i["id"] for i in items]:
            return {
                **result,
                "answer": "Đơn có nhiều sản phẩm. Bạn chọn mã sản phẩm cần hỗ trợ nhé: "
                + ", ".join(f"{i['id']} · {i['name']}" for i in items),
                "missing": ["item_id"],
            }
        if not memory.get("reason") or not memory.get("issue"):
            return {
                **result,
                "memory": memory,
                "answer": "Sản phẩm bị lỗi gì, hay bạn muốn đổi vì không phù hợp?",
                "missing": ["reason", "issue"],
            }
        return {**result, "memory": memory}

    def validate(self, state):
        memory = state["memory"]
        result = self.tools.check_return_eligibility(
            EligibilityInput(**{k: memory[k] for k in ["order_id", "item_id", "reason"]})
        )
        query = (
            "bảo hành lỗi"
            if result.kind == "warranty"
            else "đổi trả lỗi sản phẩm"
            if memory["reason"] == "defect"
            else "đổi ý"
        )
        sources = self.tools.search_policies(PolicyInput(query=query))
        required = "warranty" if result.kind == "warranty" else "returns"
        sources = [s for s in sources if s.policy_id == required]
        if not sources:
            return {
                "answer": "Không đủ bằng chứng chính sách để đề xuất. Vui lòng liên hệ nhân viên.",
                "handoff": True,
                "eligibility": {**result.model_dump(), "eligible": False},
            }
        return {
            "sources": [s.model_dump(mode="json") for s in sources],
            "eligibility": result.model_dump(),
            "handoff": not result.eligible,
            **(
                {"answer": result.explanation + " Bạn có thể liên hệ nhân viên tại quầy hỗ trợ demo."}
                if not result.eligible
                else {}
            ),
        }

    def propose(self, state):
        memory = state["memory"]
        payload = {k: memory[k] for k in ["order_id", "item_id", "reason", "issue"]}
        payload.update(kind=state["eligibility"]["kind"], sources=state["sources"])
        pending = self.tools.propose(state["chat_id"], payload)
        return {
            "pending": pending,
            "answer": state["eligibility"]["explanation"]
            + " Vui lòng xem đề xuất bên dưới và xác nhận để tạo ticket. Chưa có ticket nào được tạo.",
        }
