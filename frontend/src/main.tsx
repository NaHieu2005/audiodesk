import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import { Catalog, OrderProductPhoto } from "./catalog";

type Source = {
  policy_id: string;
  version: number;
  section: string;
  title: string;
  excerpt: string;
  source: string;
  effective_date: string;
};
type Item = { id: string; name: string; quantity: number; price: number };
type Order = {
  id: string;
  status: string;
  delivered: string | null;
  tracking: string;
  items?: Item[];
};
type Ticket = {
  id: string;
  order_id: string;
  item_id: string;
  kind: string;
  issue: string;
  status: string;
  sources: Source[];
  created: string;
};
type Pending = {
  id: string;
  order_id: string;
  item_id: string;
  issue: string;
  kind: string;
  expires: string;
};
type Payload = {
  order?: Order;
  items?: Item[];
  sources?: Source[];
  eligibility?: { eligible: boolean; explanation: string; kind: string };
  pending?: Pending;
  ticket?: Ticket;
  developer?: {
    provider: string;
    events: unknown[];
    duration_ms: number;
    usage: unknown;
  };
};
type Message = { role: string; content: string; payload: Payload };
type User = {
  id: string;
  name: string;
  email: string;
  role: string;
  provider: string;
};
type Detail = Ticket & {
  order: Order;
  timeline: { name: string; detail: { status: string }; created: string }[];
};
const statusName: Record<string, string> = {
  delivered: "Đã giao",
  shipped: "Đang vận chuyển",
  cancelled: "Đã hủy",
  open: "Mới tiếp nhận",
  reviewing: "Đang kiểm tra",
  resolved: "Đã giải quyết",
  rejected: "Không chấp nhận",
};
const money = (n: number) =>
  new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" }).format(
    n,
  );
async function api<T>(url: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch("/api" + url, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.error?.message || "Không thể kết nối.");
  }
  return response.json();
}
function Sources({ sources }: { sources: Source[] }) {
  return (
    <div className="sources">
      {sources.map((s, i) => (
        <details key={i}>
          <summary>
            {s.title}{" "}
            <span>
              v{s.version} · {s.section}
            </span>
          </summary>
          <p>{s.excerpt}</p>
          <small>
            {s.source} · Hiệu lực {s.effective_date}
          </small>
        </details>
      ))}
    </div>
  );
}
function OrderCard({ order, items }: { order: Order; items?: Item[] }) {
  return (
    <div className="order-card">
      <div className="row">
        <b>{order.id}</b>
        <span className="badge">
          {statusName[order.status] || order.status}
        </span>
      </div>
      {(items || order.items || []).map((item) => (
        <div className="product" key={item.id}>
          <OrderProductPhoto name={item.name} />
          <div>
            <b>{item.name}</b>
            <small>
              {item.id} · Số lượng {item.quantity}
            </small>
          </div>
          <span>{money(item.price)}</span>
        </div>
      ))}
      <small>
        {order.delivered ? "Giao ngày " + order.delivered : order.tracking}
      </small>
    </div>
  );
}
function App() {
  const [user, setUser] = useState<User | null>(null),
    [boot, setBoot] = useState(true),
    [email, setEmail] = useState("customer1@demo.local"),
    [password, setPassword] = useState("Demo123!");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [tab, setTab] = useState("chat"),
    [orders, setOrders] = useState<Order[]>([]),
    [tickets, setTickets] = useState<Ticket[]>([]);
  const [chat, setChat] = useState(""),
    [messages, setMessages] = useState<Message[]>([]),
    [active, setActive] = useState<string | null>(null),
    [input, setInput] = useState(""),
    [progress, setProgress] = useState(""),
    [last, setLast] = useState(""),
    [detail, setDetail] = useState<Detail | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => {
    api<User>("/auth/me")
      .then(setUser)
      .catch(() => {})
      .finally(() => setBoot(false));
  }, []);
  useEffect(() => {
    if (!user) return;
    let live = true;
    (async () => {
      try {
        const [o, t] = await Promise.all([
          api<Order[]>("/orders"),
          api<Ticket[]>("/tickets"),
        ]);
        if (!live) return;
        setOrders(o);
        setTickets(t);
        if (user.role === "staff") {
          setTab("tickets");
          return;
        }
        let id = localStorage.getItem("sf_chat_" + user.id);
        let saved;
        if (id) {
          try {
            saved = await api<{
              messages: Message[];
              active_action: string | null;
            }>("/sessions/" + id);
          } catch {
            id = null;
          }
        }
        if (!id) {
          const s = await api<{ id: string }>("/sessions", { method: "POST" });
          id = s.id;
          localStorage.setItem("sf_chat_" + user.id, id);
        }
        if (live) {
          setChat(id);
          setMessages(saved?.messages || []);
          setActive(saved?.active_action || null);
        }
      } catch (e) {
        if (live) setError((e as Error).message);
      }
    })();
    return () => {
      live = false;
    };
  }, [user]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, progress]);
  async function login(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setUser(await api<User>("/auth/me"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function logout() {
    try {
      await api("/auth/logout", { method: "POST" });
      setUser(null);
      setMessages([]);
      setChat("");
      setTab("chat");
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function send(text = input) {
    if (!text.trim() || busy || !chat) return;
    setBusy(true);
    setError("");
    setInput("");
    setLast(text);
    setActive(null);
    setProgress("Đang tiếp nhận");
    setMessages((m) => [...m, { role: "user", content: text, payload: {} }]);
    try {
      const response = await fetch("/api/sessions/" + chat + "/messages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });
      if (!response.ok) {
        const d = await response.json();
        throw new Error(d.error?.message || "Không thể gửi yêu cầu.");
      }
      const reader = response.body!.getReader(),
        decoder = new TextDecoder();
      let buffer = "",
        final = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop()!;
        for (const frame of frames) {
          const event = frame.match(/event: (\w+)/)?.[1];
          const raw = frame.split("\ndata: ")[1];
          if (!raw) continue;
          const data = JSON.parse(raw);
          if (event === "status") setProgress(data.message);
          if (event === "error")
            throw new Error(data.message + " (" + data.code + ")");
          if (event === "final") {
            final = true;
            setMessages((m) => [...m, { role: "assistant", ...data }]);
            setActive(data.payload.pending?.id || null);
            setLast("");
          }
        }
      }
      if (!final)
        throw new Error(
          "Kết nối bị gián đoạn. Hãy tải lại cuộc trò chuyện trước khi thử lại.",
        );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      setProgress("");
    }
  }
  async function confirm(action: Pending, confirmed: boolean) {
    setBusy(true);
    setError("");
    try {
      const result = await api<{ content: string; payload: Payload }>(
        "/actions/" + action.id + "/confirm",
        {
          method: "POST",
          body: JSON.stringify({ session_id: chat, confirmed }),
        },
      );
      setMessages((m) => [...m, { role: "assistant", ...result }]);
      setActive(null);
      setTickets(await api<Ticket[]>("/tickets"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function newChat() {
    setBusy(true);
    try {
      const s = await api<{ id: string }>("/sessions", { method: "POST" });
      localStorage.setItem("sf_chat_" + user!.id, s.id);
      setChat(s.id);
      setMessages([]);
      setActive(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function loadDetail(id: string) {
    try {
      setDetail(await api<Detail>("/staff/tickets/" + id));
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function updateStatus(status: string) {
    setBusy(true);
    try {
      await api("/staff/tickets/" + detail!.id, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      setTickets(await api<Ticket[]>("/tickets"));
      await loadDetail(detail!.id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (boot) return <div className="boot">Đang mở AudioDesk…</div>;
  if (!user)
    return (
      <div className="login-layout">
        <section className="intro">
          <a className="brand">
            <span className="logo">AD</span> AudioDesk
          </a>
          <div>
            <span className="eyebrow">A LITTLE MORE CARE FOR YOUR AUDIO</span>
            <h1>
              Âm thanh tốt.
              <br />
              Hỗ trợ tận tâm.
            </h1>
            <p>
              Tra cứu đơn hàng, tìm hiểu chính sách và gửi yêu cầu hỗ trợ trong
              một cuộc trò chuyện.
            </p>
            <div className="sound-wave">
              {Array.from({ length: 29 }, (_, i) => (
                <i
                  key={i}
                  style={{ height: 18 + Math.sin(i * 0.7) ** 2 * 110 }}
                />
              ))}
            </div>
          </div>
          <small>Cửa hàng và dữ liệu hoàn toàn giả lập · Portfolio demo</small>
        </section>
        <section className="login-side">
          <form onSubmit={login}>
            <span className="badge">AUDIODESK DEMO</span>
            <h2>Chào mừng trở lại.</h2>
            <p>Đăng nhập để bắt đầu cuộc trò chuyện.</p>
            <label>
              Email
              <input
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                type="email"
                required
              />
            </label>
            <label>
              Mật khẩu
              <input
                autoComplete="current-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </label>
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
            <button className="primary" disabled={busy}>
              {busy ? "Đang đăng nhập…" : "Đăng nhập"}
            </button>
            <div className="demo-accounts">
              <b>Khám phá bản demo</b>
              <p>Mật khẩu chung: Demo123!</p>
              <button
                type="button"
                onClick={() => setEmail("customer1@demo.local")}
              >
                Tài khoản khách hàng
              </button>
              <button
                type="button"
                onClick={() => setEmail("staff@demo.local")}
              >
                Tài khoản nhân viên
              </button>
            </div>
          </form>
        </section>
      </div>
    );
  const dev = messages.filter((m) => m.payload.developer).at(-1)
    ?.payload.developer;
  return (
    <div className="app">
      <aside className="sidebar">
        <a className="brand">
          <span className="logo">AD</span> AudioDesk
        </a>
        <small className="workspace-label">AUDIO STORE / HỖ TRỢ</small>
        <nav>
          {(user.role === "staff"
            ? [["tickets", "▤", "Hộp thư hỗ trợ"]]
            : [
                ["chat", "◉", "Trò chuyện"],
                ["orders", "▣", "Đơn hàng của tôi"],
                ["catalog", "♪", "Sản phẩm"],
                ["tickets", "▤", "Yêu cầu hỗ trợ"],
              ]
          ).map(([key, icon, label]) => (
            <button
              className={tab === key ? "selected" : ""}
              onClick={() => setTab(key)}
              key={key}
            >
              <span>{icon}</span>
              {label}
              {key === "tickets" && <small>{tickets.length}</small>}
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="headphone">♬</span>
          <b>We’re listening.</b>
          <p>
            Một chút hỗ trợ,
            <br />
            trọn vẹn trải nghiệm.
          </p>
        </div>
        <div className="profile">
          <span className="avatar">{user.name[0]}</span>
          <div>
            <b>{user.name}</b>
            <small>
              {user.role === "staff" ? "Nhân viên demo" : "Khách hàng demo"}
            </small>
          </div>
          <button onClick={logout} title="Đăng xuất" aria-label="Đăng xuất">
            ⏻
          </button>
        </div>
      </aside>
      <main>
        <header>
          <div>
            <span className="eyebrow">YOUR SOUND. OUR SUPPORT.</span>
            <h2>
              {tab === "chat"
                ? "Trung tâm hỗ trợ"
                : tab === "orders"
                  ? "Đơn hàng của bạn"
                  : tab === "catalog"
                    ? "Sản phẩm âm thanh"
                    : "Yêu cầu hỗ trợ"}
            </h2>
          </div>
          <span className="mode">
            {user.provider === "demo" ? "Demo mode" : "LLM mode"}
            <small>Dữ liệu giả lập</small>
          </span>
          <button
            className="mobile-logout"
            onClick={logout}
            aria-label="Đăng xuất"
          >
            Đăng xuất
          </button>
        </header>
        {error && (
          <div className="error banner" role="alert">
            {error}{" "}
            {last && (
              <button disabled={busy} onClick={() => send(last)}>
                Thử gửi lại
              </button>
            )}
            <button onClick={() => setError("")} aria-label="Đóng thông báo">
              ×
            </button>
          </div>
        )}
        {tab === "chat" ? (
          <div className="chat-layout">
            <section className="chat-panel">
              <div className="chat-heading">
                <span className="agent-avatar">AD</span>
                <div>
                  <b>Trợ lý AudioDesk</b>
                  <small>Đồng hành cùng trải nghiệm âm thanh của bạn</small>
                </div>
                <button className="subtle" disabled={busy} onClick={newChat}>
                  Cuộc trò chuyện mới
                </button>
              </div>
              <div className="messages">
                {!messages.length && (
                  <div className="welcome">
                    <span className="welcome-icon">♫</span>
                    <h1>Xin chào, {user.name.split(" ").at(-1)}.</h1>
                    <p>Hôm nay mình có thể giúp gì cho bạn?</p>
                    <div className="suggestions">
                      {[
                        ["▣", "Đơn hàng của tôi đâu?", "Tra cứu SF-0001"],
                        [
                          "↻",
                          "Sản phẩm cần đổi trả",
                          "SF-0001 tai nghe bên trái không có tiếng, tôi muốn đổi hàng",
                        ],
                        [
                          "▧",
                          "Tìm hiểu chính sách",
                          "Chính sách đổi trả và bảo hành thế nào?",
                        ],
                      ].map(([icon, label, text]) => (
                        <button
                          key={label}
                          disabled={busy || !chat}
                          onClick={() => send(text)}
                        >
                          <span>{icon}</span>
                          <b>{label}</b>
                          <small>Bắt đầu trò chuyện</small>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {messages.map((message, i) => (
                  <article className={"message " + message.role} key={i}>
                    <small>
                      {message.role === "user" ? "BẠN" : "AUDIODESK"}
                    </small>
                    <div className="bubble">{message.content}</div>
                    {message.payload.order && (
                      <OrderCard
                        order={message.payload.order}
                        items={message.payload.items}
                      />
                    )}{" "}
                    {message.payload.items &&
                      message.payload.items.length > 1 &&
                      !message.payload.pending && (
                        <div className="item-actions">
                          {message.payload.items.map((item) => (
                            <button
                              disabled={busy}
                              onClick={() => send(item.id)}
                              key={item.id}
                            >
                              Chọn {item.id} · {item.name}
                            </button>
                          ))}
                        </div>
                      )}
                    {message.payload.eligibility && (
                      <div className="eligibility">
                        <b>
                          {message.payload.eligibility.eligible
                            ? "Có thể tiếp nhận"
                            : "Cần nhân viên hỗ trợ"}
                        </b>
                        <p>{message.payload.eligibility.explanation}</p>
                      </div>
                    )}
                    {message.payload.sources && (
                      <Sources sources={message.payload.sources} />
                    )}
                    {message.payload.pending && (
                      <div className="pending">
                        <span className="eyebrow">XEM TRƯỚC YÊU CẦU</span>
                        <h3>
                          {message.payload.pending.kind === "return"
                            ? "Yêu cầu đổi trả"
                            : "Yêu cầu bảo hành"}
                        </h3>
                        <p>
                          {message.payload.pending.order_id} ·{" "}
                          {message.payload.pending.item_id}
                        </p>
                        <p>{message.payload.pending.issue}</p>
                        <small>
                          Tiếp nhận để kiểm tra, chưa phải phê duyệt. Đề xuất có
                          hiệu lực 15 phút.
                        </small>
                        {active === message.payload.pending.id ? (
                          <div className="actions">
                            <button
                              className="primary"
                              disabled={busy}
                              onClick={() =>
                                confirm(message.payload.pending!, true)
                              }
                            >
                              Xác nhận tạo ticket
                            </button>
                            <button
                              disabled={busy}
                              onClick={() =>
                                confirm(message.payload.pending!, false)
                              }
                            >
                              Hủy đề xuất
                            </button>
                          </div>
                        ) : (
                          <small>Đề xuất đã xử lý hoặc hết hiệu lực.</small>
                        )}
                      </div>
                    )}
                    {message.payload.ticket && (
                      <div className="ticket-success">
                        <b>Ticket {message.payload.ticket.id}</b>
                        <p>{statusName[message.payload.ticket.status]}</p>
                        <button onClick={() => setTab("tickets")}>
                          Xem yêu cầu hỗ trợ
                        </button>
                      </div>
                    )}
                  </article>
                ))}
                {progress && (
                  <div className="progress" role="status">
                    <span /> {progress}…
                  </div>
                )}
                <div ref={bottom} />
              </div>
              <form
                className="composer"
                onSubmit={(e) => {
                  e.preventDefault();
                  void send();
                }}
              >
                <div>
                  <input
                    aria-label="Tin nhắn"
                    placeholder="Nhập câu hỏi hoặc mã đơn hàng của bạn…"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    maxLength={2000}
                  />
                  <button
                    className="primary"
                    disabled={busy || !input.trim() || !chat}
                  >
                    Gửi
                  </button>
                </div>
                <small>
                  Trợ lý demo có thể cần nhân viên xác minh. Không thực hiện
                  hoàn tiền tự động.
                </small>
              </form>
            </section>
            <aside className="context">
              <span className="eyebrow">MỘT CHÚT THÔNG TIN</span>
              <h3>Hỗ trợ dễ dàng hơn.</h3>
              <p>
                Chuẩn bị mã đơn hàng và mô tả vấn đề để mình giúp bạn nhanh hơn.
              </p>
              <div className="context-box">
                <span>↻</span>
                <b>Đổi trả trong 30 ngày</b>
                <p>Với lỗi sản phẩm, tính từ ngày giao hàng.</p>
              </div>
              <div className="context-box">
                <span>♧</span>
                <b>Bảo hành tới 365 ngày</b>
                <p>Yêu cầu được nhân viên kiểm tra và xác minh.</p>
              </div>
              <hr />
              <small>
                Mốc thời gian theo chính sách cửa hàng giả lập. Đổi ý: trong 7
                ngày.
              </small>
              <details className="developer">
                <summary>Thông tin demo / Developer</summary>
                <p>Provider: {dev?.provider || user.provider}</p>
                <p>{dev?.duration_ms || 0} ms · Thời gian workflow</p>
                <pre>{JSON.stringify(dev?.events || [], null, 2)}</pre>
                {dev?.usage != null && (
                  <pre>{JSON.stringify(dev.usage, null, 2)}</pre>
                )}
                <small>
                  Sự kiện trạng thái, không phải token streaming hay nội dung
                  suy luận.
                </small>
              </details>
            </aside>
          </div>
        ) : tab === "catalog" ? (
          <Catalog />
        ) : tab === "orders" ? (
          <section className="page-content">
            <p className="muted">
              Dữ liệu mẫu của cửa hàng âm thanh. Chọn đơn hàng để được hỗ trợ.
            </p>
            <div className="order-grid">
              {orders.map((o) => (
                <div key={o.id}>
                  <OrderCard order={o} />
                  <button
                    disabled={busy}
                    onClick={() => {
                      setTab("chat");
                      void send("Tra cứu " + o.id);
                    }}
                  >
                    Hỏi về đơn hàng này
                  </button>
                </div>
              ))}
            </div>
          </section>
        ) : (
          <section className="page-content">
            <div className="row">
              <p className="muted">
                {tickets.length} yêu cầu ·{" "}
                {user.role === "staff"
                  ? "Quản lý và cập nhật hồ sơ hỗ trợ"
                  : "Theo dõi yêu cầu của bạn"}
              </p>
              <button
                onClick={() =>
                  api<Ticket[]>("/tickets")
                    .then(setTickets)
                    .catch((e) => setError(e.message))
                }
              >
                Làm mới
              </button>
            </div>
            <div className="ticket-list">
              {tickets.length === 0 ? (
                <p>Chưa có yêu cầu hỗ trợ.</p>
              ) : (
                tickets.map((t) => (
                  <article key={t.id}>
                    <div>
                      <b>{t.id}</b>
                      <small>
                        {t.order_id} · {t.item_id} ·{" "}
                        {t.kind === "return" ? "Đổi trả" : "Bảo hành"}
                      </small>
                      <p>{t.issue}</p>
                    </div>
                    <span className="badge">{statusName[t.status]}</span>
                    {user.role === "staff" ? (
                      <button onClick={() => loadDetail(t.id)}>
                        Xem chi tiết
                      </button>
                    ) : (
                      <Sources sources={t.sources} />
                    )}
                  </article>
                ))
              )}
            </div>
            {detail && user.role === "staff" && (
              <section className="detail">
                <div className="row">
                  <h3>{detail.id}</h3>
                  <button onClick={() => setDetail(null)}>Đóng</button>
                </div>
                <p>{detail.issue}</p>
                <OrderCard order={detail.order} />
                <Sources sources={detail.sources} />
                <label>
                  Trạng thái
                  <select
                    value={detail.status}
                    disabled={busy}
                    onChange={(e) => updateStatus(e.target.value)}
                  >
                    {["open", "reviewing", "resolved", "rejected"].map((s) => (
                      <option value={s} key={s}>
                        {statusName[s]}
                      </option>
                    ))}
                  </select>
                </label>
                <h4>Lịch sử xử lý</h4>
                {detail.timeline.length ? (
                  detail.timeline.map((event, i) => (
                    <p key={i}>
                      {event.created} · {event.name} ·{" "}
                      {statusName[event.detail.status] || event.detail.status}
                    </p>
                  ))
                ) : (
                  <p>Hồ sơ mẫu chưa có thao tác cập nhật.</p>
                )}
              </section>
            )}
          </section>
        )}
        <footer>
          AudioDesk · Cửa hàng âm thanh giả lập{" "}
          <span>Built with care, for better support.</span>
        </footer>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
