from datetime import timedelta
from typing import Any, Literal
from uuid import uuid4
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from backend import db as models
from backend.retrieval import BM25Retriever, Source
from backend.rules import Eligibility, check


class ToolError(Exception):
    def __init__(self, code: str, message: str, status=400):
        self.code, self.message, self.status = code, message, status
        super().__init__(message)


class OrderInput(BaseModel):
    order_id: str = Field(pattern=r"^SF-\d{4}$")


class PolicyInput(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


class EligibilityInput(OrderInput):
    item_id: str
    reason: Literal["defect", "change_mind"]


class CreateInput(BaseModel):
    action_id: str
    session_id: str
    confirmed: Literal[True]


class TicketInput(BaseModel):
    ticket_id: str


class ToolOutput(BaseModel):
    tool: str
    data: Any


class OrderOutput(BaseModel):
    id: str
    status: str
    delivered: str | None
    tracking: str


class ItemOutput(BaseModel):
    id: str
    name: str
    quantity: int
    price: int


class TicketOutput(BaseModel):
    id: str
    order_id: str
    item_id: str
    kind: str
    issue: str
    status: str
    sources: list
    created: str


def ticket_data(ticket):
    return TicketOutput(
        id=ticket.id,
        order_id=ticket.order_id,
        item_id=ticket.item_id,
        kind=ticket.kind,
        issue=ticket.issue,
        status=ticket.status,
        sources=ticket.sources,
        created=ticket.created.isoformat(),
    ).model_dump()


class Tools:
    def __init__(self, db, user, clock=None, retriever=None):
        self.db, self.user = db, user
        self.clock = clock or models.today()
        self.retriever = retriever or BM25Retriever()
        self.events = []

    def record(self, name, summary):
        self.events.append({"tool": name, "result": summary})

    def order(self, order_id):
        order = self.db.get(models.Order, order_id)
        if order is None or (self.user.role != "staff" and order.user_id != self.user.id):
            raise ToolError("NOT_FOUND", "Không tìm thấy đơn hàng thuộc tài khoản của bạn.", 404)
        return order

    def get_order(self, args: OrderInput) -> OrderOutput:
        order = self.order(args.order_id)
        self.record("get_order", "found")
        return OrderOutput(
            id=order.id,
            status=order.status,
            delivered=order.delivered.isoformat() if order.delivered else None,
            tracking=order.tracking,
        )

    def list_order_items(self, args: OrderInput) -> list[ItemOutput]:
        self.order(args.order_id)
        rows = self.db.scalars(select(models.Item).where(models.Item.order_id == args.order_id)).all()
        self.record("list_order_items", {"count": len(rows)})
        return [
            ItemOutput(
                id=i.id,
                name=self.db.get(models.Product, i.product_id).name,
                quantity=i.quantity,
                price=self.db.get(models.Product, i.product_id).price,
            )
            for i in rows
        ]

    def search_policies(self, args: PolicyInput) -> list[Source]:
        # Public policy read; still requires an authenticated tool context.
        if not self.user:
            raise ToolError("UNAUTHORIZED", "Cần đăng nhập.", 401)
        sources = self.retriever.search(args.query, self.clock)
        self.record("search_policies", {"count": len(sources)})
        return sources

    def check_return_eligibility(self, args: EligibilityInput) -> Eligibility:
        order = self.order(args.order_id)
        item = self.db.get(models.Item, args.item_id)
        if not item or item.order_id != order.id:
            raise ToolError("INVALID_ITEM", "Sản phẩm không thuộc đơn hàng này.")
        existing = self.db.scalar(select(models.Ticket.id).where(models.Ticket.item_id == item.id))
        result = check(order.status, order.delivered, args.reason, self.clock, bool(existing))
        self.record("check_return_eligibility", {"code": result.code})
        return result

    def get_ticket_status(self, args: TicketInput) -> TicketOutput:
        ticket = self.db.get(models.Ticket, args.ticket_id)
        if not ticket or (self.user.role != "staff" and ticket.user_id != self.user.id):
            raise ToolError("NOT_FOUND", "Không tìm thấy ticket.", 404)
        self.record("get_ticket_status", "found")
        return TicketOutput(**ticket_data(ticket))

    def create_support_ticket(self, args: CreateInput) -> TicketOutput:
        if self.user.role != "customer":
            raise ToolError("FORBIDDEN", "Chỉ khách hàng xác nhận yêu cầu của mình.", 403)
        pending = self.db.get(models.Pending, args.action_id)
        if not pending or pending.user_id != self.user.id or pending.chat_id != args.session_id:
            raise ToolError("NOT_FOUND", "Không tìm thấy đề xuất.", 404)
        # Replay of the same confirmed action returns the durable result.
        if pending.status == "executed":
            ticket = self.db.scalar(select(models.Ticket).where(models.Ticket.action_id == pending.id))
            return self.get_ticket_status(TicketInput(ticket_id=ticket.id))
        if pending.status != "pending" or pending.expires <= models.now():
            raise ToolError("STALE_CONFIRMATION", "Đề xuất đã hết hiệu lực. Vui lòng kiểm tra lại.", 409)
        payload = pending.payload
        eligibility = self.check_return_eligibility(
            EligibilityInput(**{k: payload[k] for k in ("order_id", "item_id", "reason")})
        )
        if not eligibility.eligible or eligibility.kind != payload["kind"]:
            raise ToolError("STALE_CONFIRMATION", "Điều kiện đã thay đổi; vui lòng kiểm tra lại.", 409)
        changed = self.db.execute(
            update(models.Pending)
            .where(models.Pending.id == pending.id, models.Pending.status == "pending")
            .values(status="executed")
        ).rowcount
        if changed != 1:
            raise ToolError("CONFLICT", "Yêu cầu đang được xử lý. Vui lòng thử lại.", 409)
        ticket = models.Ticket(
            id="T-" + uuid4().hex[:10].upper(),
            user_id=self.user.id,
            action_id=pending.id,
            order_id=payload["order_id"],
            item_id=payload["item_id"],
            issue=payload["issue"],
            kind=payload["kind"],
            sources=payload["sources"],
        )
        self.db.add(ticket)
        self.db.flush()
        self.db.add(
            models.Event(
                id=uuid4().hex,
                chat_id=args.session_id,
                ticket_id=ticket.id,
                name="ticket_created",
                detail={"status": "open"},
            )
        )
        self.record("create_support_ticket", "created")
        return TicketOutput(**ticket_data(ticket))

    def propose(self, chat_id, payload):
        if self.user.role != "customer":
            raise ToolError("FORBIDDEN", "Chỉ khách hàng tạo đề xuất cho đơn hàng của mình.", 403)
        action = models.Pending(
            id=uuid4().hex,
            chat_id=chat_id,
            user_id=self.user.id,
            payload=payload,
            expires=models.now() + timedelta(minutes=15),
        )
        self.db.add(action)
        self.db.flush()
        return {"id": action.id, "expires": action.expires.isoformat(), **payload}
