import json
import logging
import os
import secrets
import time
from datetime import timedelta
from typing import Literal
from uuid import uuid4
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError, OperationalError
from backend import db as m
from backend.providers import ProviderError
from backend.security import token_hash, verify
from backend.copilot import CopilotDraft, prepare_draft
from backend.tools import CreateInput, OrderInput, TicketInput, ToolError, Tools, ticket_data
from backend.workflow import Workflow

app = FastAPI(title="AudioDesk", version="0.1.0", description="Fictional audio store support demo")
logger = logging.getLogger("supportflow")
logging.basicConfig(level=logging.INFO, format="%(message)s")


def get_db():
    with m.Session() as db:
        yield db


def current_user(request: Request, db=Depends(get_db)):
    token = request.cookies.get("sf_session", "")
    login = db.get(m.Login, token_hash(token))
    if not login or login.expires <= m.now():
        raise ToolError("UNAUTHORIZED", "Vui lòng đăng nhập.", 401)
    return db.get(m.User, login.user_id)


def staff(user=Depends(current_user)):
    if user.role != "staff":
        raise ToolError("FORBIDDEN", "Chỉ dành cho nhân viên.", 403)
    return user


@app.middleware("http")
async def request_guard(request, call_next):
    # Cookie-based authentication: reject cross-site writes, including login.
    origin = request.headers.get("origin")
    same_origin = str(request.base_url).rstrip("/")
    allowed = {
        same_origin,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        os.getenv("FRONTEND_ORIGIN", "").rstrip("/"),
    }
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in allowed:
        return JSONResponse({"error": {"code": "ORIGIN_DENIED", "message": "Origin denied"}}, 403)
    started = time.perf_counter()
    response = await call_next(request)
    logger.info(
        json.dumps(
            {
                "event": "request",
                "method": request.method,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000),
            }
        )
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(ToolError)
async def tool_error(request, exc):
    return JSONResponse({"error": {"code": exc.code, "message": exc.message}}, exc.status)


@app.exception_handler(ProviderError)
async def provider_error(request, exc):
    return JSONResponse(
        {"error": {"code": exc.code, "message": "Provider không trả kết quả hợp lệ. Vui lòng thử lại."}}, 502
    )


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def validation_error(request, exc):
    return JSONResponse({"error": {"code": "VALIDATION_ERROR", "message": "Dữ liệu không hợp lệ."}}, 422)


@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(
        {
            "error": {
                "code": "CONFLICT",
                "message": "Yêu cầu đã thay đổi hoặc ticket đã tồn tại. Hãy tải lại.",
            }
        },
        409,
    )


@app.exception_handler(OperationalError)
async def database_error(request, exc):
    return JSONResponse(
        {"error": {"code": "DATABASE_UNAVAILABLE", "message": "Dữ liệu tạm thời chưa sẵn sàng."}}, 503
    )


@app.exception_handler(Exception)
async def internal_error(request, exc):
    logger.error(json.dumps({"event": "request_failed", "type": type(exc).__name__}))
    return JSONResponse(
        {"error": {"code": "INTERNAL_ERROR", "message": "Không xử lý được yêu cầu. Vui lòng thử lại."}}, 500
    )


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(StrictInput):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class ChatInput(StrictInput):
    message: str = Field(min_length=1, max_length=2000)


class Confirmation(StrictInput):
    session_id: str
    confirmed: bool


class StatusInput(StrictInput):
    status: Literal["open", "reviewing", "resolved", "rejected"]


def user_data(user):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


@app.post("/api/auth/login")
def login(args: Credentials, response: Response, db=Depends(get_db)):
    user = db.scalar(select(m.User).where(m.User.email == args.email))
    if not user or not verify(args.password, user.password_hash):
        raise ToolError("INVALID_CREDENTIALS", "Email hoặc mật khẩu không đúng.", 401)
    token = secrets.token_urlsafe(32)
    db.add(m.Login(token_hash=token_hash(token), user_id=user.id, expires=m.now() + timedelta(hours=8)))
    db.commit()
    response.set_cookie(
        "sf_session",
        token,
        httponly=True,
        samesite="strict",
        max_age=28800,
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    )
    return user_data(user)


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, db=Depends(get_db)):
    login = db.get(m.Login, token_hash(request.cookies.get("sf_session", "")))
    if login:
        db.delete(login)
        db.commit()
    response.delete_cookie("sf_session")
    return {"ok": True}


@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {**user_data(user), "provider": os.getenv("PROVIDER", "demo")}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/ready")
def ready(db=Depends(get_db)):
    db.execute(text("SELECT 1"))
    db.execute(select(m.User.id).limit(1))
    return {"status": "ready"}


def own_chat(db, user, chat_id):
    chat = db.get(m.Chat, chat_id)
    if not chat or chat.user_id != user.id:
        raise ToolError("NOT_FOUND", "Không tìm thấy cuộc trò chuyện.", 404)
    return chat


def lock_chat(db, chat):
    changed = db.execute(
        update(m.Chat)
        .where(m.Chat.id == chat.id, m.Chat.revision == chat.revision)
        .values(revision=m.Chat.revision + 1)
    ).rowcount
    if changed != 1:
        raise ToolError("CONFLICT", "Cuộc trò chuyện đang thay đổi. Vui lòng thử lại.", 409)


@app.post("/api/sessions")
def create_session(user=Depends(current_user), db=Depends(get_db)):
    chat = m.Chat(id=uuid4().hex, user_id=user.id, state={})
    db.add(chat)
    db.commit()
    return {"id": chat.id}


@app.get("/api/sessions")
def sessions(user=Depends(current_user), db=Depends(get_db)):
    return [{"id": c.id} for c in db.scalars(select(m.Chat).where(m.Chat.user_id == user.id)).all()]


@app.get("/api/sessions/{chat_id}")
def get_session(chat_id: str, user=Depends(current_user), db=Depends(get_db)):
    own_chat(db, user, chat_id)
    messages = db.scalars(
        select(m.Message).where(m.Message.chat_id == chat_id).order_by(m.Message.created, m.Message.id)
    ).all()
    active = db.scalar(
        select(m.Pending.id).where(
            m.Pending.chat_id == chat_id, m.Pending.status == "pending", m.Pending.expires > m.now()
        )
    )
    return {
        "id": chat_id,
        "active_action": active,
        "messages": [{"role": row.role, "content": row.content, "payload": row.payload} for row in messages],
    }


@app.post("/api/sessions/{chat_id}/messages")
def send_message(chat_id: str, args: ChatInput, user=Depends(current_user), db=Depends(get_db)):
    chat = own_chat(db, user, chat_id)
    lock_chat(db, chat)
    # Every subsequent message invalidates the old preview before a new one can be proposed.
    db.execute(
        update(m.Pending)
        .where(m.Pending.chat_id == chat_id, m.Pending.status == "pending")
        .values(status="superseded")
    )
    tools = Tools(db, user)
    workflow = Workflow(tools)

    def stream():
        started = time.perf_counter()
        state = {"text": args.message, "chat_id": chat_id, "memory": chat.state}
        try:
            yield 'event: status\ndata: {"message":"Đang kiểm tra yêu cầu"}\n\n'
            for event in workflow.graph.stream(state, {"recursion_limit": 10}, stream_mode="updates"):
                for node, delta in event.items():
                    state.update(delta or {})
                    yield (
                        "event: status\ndata: "
                        + json.dumps(
                            {
                                "message": {
                                    "intent": "Đã tiếp nhận",
                                    "collect": "Đang kiểm tra thông tin",
                                    "read": "Đã tra cứu",
                                    "validate": "Đã kiểm tra điều kiện",
                                    "propose": "Đã chuẩn bị đề xuất",
                                }[node]
                            },
                            ensure_ascii=False,
                        )
                        + "\n\n"
                    )
            chat.state = state["memory"]
            payload = {
                k: state[k]
                for k in [
                    "order",
                    "items",
                    "sources",
                    "eligibility",
                    "pending",
                    "ticket",
                    "handoff",
                    "missing",
                ]
                if k in state
            }
            payload["developer"] = {
                "provider": workflow.provider.name,
                "events": tools.events,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                "usage": workflow.provider.usage,
            }
            db.add(m.Message(id=uuid4().hex, chat_id=chat_id, role="user", content=args.message, payload={}))
            db.add(
                m.Message(
                    id=uuid4().hex,
                    chat_id=chat_id,
                    role="assistant",
                    content=state["answer"],
                    payload=payload,
                )
            )
            db.commit()
            yield (
                "event: final\ndata: "
                + json.dumps({"content": state["answer"], "payload": payload}, ensure_ascii=False)
                + "\n\n"
            )
        except Exception as exc:
            db.rollback()
            logger.error(json.dumps({"event": "workflow_failed", "type": type(exc).__name__}))
            code = getattr(exc, "code", "WORKFLOW_FAILURE")
            message = (
                exc.message if isinstance(exc, ToolError) else "Không xử lý được yêu cầu. Vui lòng thử lại."
            )
            yield (
                "event: error\ndata: "
                + json.dumps({"code": code, "message": message}, ensure_ascii=False)
                + "\n\n"
            )

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/actions/{action_id}/confirm")
def confirm(action_id: str, args: Confirmation, user=Depends(current_user), db=Depends(get_db)):
    chat = own_chat(db, user, args.session_id)
    lock_chat(db, chat)
    tools = Tools(db, user)
    if not args.confirmed:
        action = db.get(m.Pending, action_id)
        if not action or action.chat_id != chat.id or action.user_id != user.id:
            raise ToolError("NOT_FOUND", "Không tìm thấy đề xuất.", 404)
        if action.status != "pending":
            raise ToolError("STALE_CONFIRMATION", "Đề xuất không còn hiệu lực.", 409)
        action.status = "cancelled"
        payload, content = {}, "Đã hủy đề xuất. Chưa tạo ticket."
    else:
        ticket = tools.create_support_ticket(
            CreateInput(action_id=action_id, session_id=chat.id, confirmed=True)
        )
        payload, content = (
            {"ticket": ticket.model_dump()},
            f"Đã tạo ticket {ticket.id}. Nhân viên sẽ kiểm tra yêu cầu.",
        )
    db.add(m.Message(id=uuid4().hex, chat_id=chat.id, role="assistant", content=content, payload=payload))
    db.commit()
    return {"content": content, "payload": payload}


@app.get("/api/orders")
def orders(user=Depends(current_user), db=Depends(get_db)):
    rows = db.scalars(select(m.Order).where(m.Order.user_id == user.id).order_by(m.Order.id)).all()
    tools = Tools(db, user)
    return [
        {
            **tools.get_order(OrderInput(order_id=r.id)).model_dump(),
            "items": [i.model_dump() for i in tools.list_order_items(OrderInput(order_id=r.id))],
        }
        for r in rows
    ]


@app.get("/api/orders/{order_id}")
def order(order_id: str, user=Depends(current_user), db=Depends(get_db)):
    tools = Tools(db, user)
    args = OrderInput(order_id=order_id)
    return {
        **tools.get_order(args).model_dump(),
        "items": [i.model_dump() for i in tools.list_order_items(args)],
    }


@app.get("/api/tickets")
def tickets(user=Depends(current_user), db=Depends(get_db)):
    query = select(m.Ticket).order_by(m.Ticket.created.desc())
    if user.role != "staff":
        query = query.where(m.Ticket.user_id == user.id)
    return [ticket_data(t) for t in db.scalars(query).all()]


@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: str, user=Depends(current_user), db=Depends(get_db)):
    return Tools(db, user).get_ticket_status(TicketInput(ticket_id=ticket_id)).model_dump()


@app.get("/api/staff/tickets/{ticket_id}")
def staff_detail(ticket_id: str, user=Depends(staff), db=Depends(get_db)):
    ticket = Tools(db, user).get_ticket_status(TicketInput(ticket_id=ticket_id)).model_dump()
    ticket["order"] = order(ticket["order_id"], user, db)
    ticket["timeline"] = [
        {"name": e.name, "detail": e.detail, "created": e.created.isoformat()}
        for e in db.scalars(
            select(m.Event).where(m.Event.ticket_id == ticket_id).order_by(m.Event.created)
        ).all()
    ]
    return ticket


@app.post("/api/staff/tickets/{ticket_id}/draft")
def draft_ticket_reply(ticket_id: str, user=Depends(staff), db=Depends(get_db)) -> CopilotDraft:
    return prepare_draft(Tools(db, user), ticket_id)


@app.patch("/api/staff/tickets/{ticket_id}")
def update_ticket(ticket_id: str, args: StatusInput, user=Depends(staff), db=Depends(get_db)):
    ticket = db.get(m.Ticket, ticket_id)
    if not ticket:
        raise ToolError("NOT_FOUND", "Không tìm thấy ticket.", 404)
    ticket.status = args.status
    db.add(
        m.Event(id=uuid4().hex, ticket_id=ticket.id, name="status_updated", detail={"status": args.status})
    )
    db.commit()
    return ticket_data(ticket)
