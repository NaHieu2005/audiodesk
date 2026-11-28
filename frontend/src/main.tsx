import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  AudioLines, AudioWaveform, BookOpenText, Headphones, LogOut, MessageCircle,
  Copy, Package, Plus, RotateCcw, Send, ShieldCheck, Sparkles, Ticket as TicketIcon, X,
} from "lucide-react";
import "@fontsource-variable/inter";
import "@fontsource-variable/lora";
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
type CopilotDraft = {
  provider: string;
  status: "ready" | "missing_policy" | "closed";
  topic: string | null;
  draft: string | null;
  checklist: string[];
  sources: Source[];
};
type Tab = "chat" | "orders" | "catalog" | "tickets";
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
const customerNavigation = [
  { key: "chat", label: "Trò chuyện", shortLabel: "Trò chuyện", Icon: MessageCircle },
  { key: "orders", label: "Đơn hàng của tôi", shortLabel: "Đơn hàng", Icon: Package },
  { key: "catalog", label: "Sản phẩm", shortLabel: "Sản phẩm", Icon: Headphones },
  { key: "tickets", label: "Yêu cầu hỗ trợ", shortLabel: "Yêu cầu", Icon: TicketIcon },
] as const;
const staffNavigation = [
  { key: "tickets", label: "Hộp thư hỗ trợ", shortLabel: "Hộp thư", Icon: TicketIcon },
] as const;

function Brand() {
  return <div className="brand">
    <span className="logo"><AudioWaveform size={23} aria-hidden="true" /></span>
    AudioDesk
  </div>;
}

function StatusBadge({ status }: { status: string }) {
  return <span className="badge status-badge" data-status={status}>
    {statusName[status] || status}
  </span>;
}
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

function TicketCopilot({ ticket }: { ticket: Detail }) {
  const [result, setResult] = useState<CopilotDraft | null>(null);
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const closed = ticket.status === "resolved" || ticket.status === "rejected";

  async function generate() {
    setBusy(true);
    setError("");
    setCopied(false);
    try {
      const draft = await api<CopilotDraft>("/staff/tickets/" + encodeURIComponent(ticket.id) + "/draft", { method: "POST" });
      setResult(draft);
      setReply(draft.draft ?? "");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    setError("");
    try {
      await navigator.clipboard.writeText(reply);
      setCopied(true);
    } catch {
      setError("Không thể truy cập clipboard. Bạn có thể chọn và sao chép văn bản trong ô bản nháp.");
    }
  }

  return <section className="staff-copilot" aria-labelledby="copilot-heading">
    <div className="copilot-header">
      <span className="context-icon"><Sparkles size={19} aria-hidden="true" /></span>
      <div>
        <h4 id="copilot-heading">Trợ lý xử lý ticket</h4>
        <p>Kiểm tra gợi ý và chỉnh bản nháp trước khi sử dụng.</p>
      </div>
      {!closed && <button disabled={busy} onClick={generate}>
        {busy ? "Đang tra chính sách…" : result ? "Tạo lại bản nháp" : "Tạo bản nháp"}
      </button>}
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {(closed || result?.status === "closed") && <p>Ticket đã kết thúc.</p>}
    {result?.status === "missing_policy" && (
      <p role="status">Chưa tìm thấy chính sách còn hiệu lực phù hợp. Hãy kiểm tra hồ sơ thủ công.</p>
    )}
    {result?.status === "ready" && <div className="copilot-result">
      <div className="row">
        <strong>{result.topic}</strong>
        <span className="badge">{result.provider === "demo" ? "Gợi ý theo quy tắc" : "Phân loại bằng LLM"}</span>
      </div>
      <div>
        <b>Cần xác minh</b>
        <ul>{result.checklist.map((item) => <li key={item}>{item}</li>)}</ul>
      </div>
      <div>
        <b>Chính sách tham chiếu</b>
        <Sources sources={result.sources} />
      </div>
      <label>
        Bản nháp gửi khách
        <textarea rows={5} value={reply} onChange={(e) => { setReply(e.target.value); setCopied(false); }} />
      </label>
      <div className="copilot-actions">
        <button disabled={!reply.trim()} onClick={copy}>
          <Copy size={16} aria-hidden="true" /> Sao chép bản nháp
        </button>
        <span role="status">{copied ? "Đã sao chép bản nháp." : ""}</span>
      </div>
    </div>}
  </section>;
}

function OrderCard({ order, items }: { order: Order; items?: Item[] }) {
  return (
    <div className="order-card">
      <div className="row">
        <b className="reference-number">{order.id}</b>
        <StatusBadge status={order.status} />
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
        {order.delivered
          ? "Giao ngày " + new Date(order.delivered + "T00:00:00Z").toLocaleDateString("vi-VN", { timeZone: "UTC" })
          : "Vận chuyển · " + order.tracking}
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
    [tab, setTab] = useState<Tab>("chat"),
    [orders, setOrders] = useState<Order[]>([]),
    [tickets, setTickets] = useState<Ticket[]>([]);
  const [chat, setChat] = useState(""),
    [messages, setMessages] = useState<Message[]>([]),
    [active, setActive] = useState<string | null>(null),
    [input, setInput] = useState(""),
    [progress, setProgress] = useState(""),
    [last, setLast] = useState(""),
    [detail, setDetail] = useState<Detail | null>(null);
  const messagePane = useRef<HTMLDivElement>(null);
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
    const pane = messagePane.current;
    if (pane) pane.scrollTop = messages.length || progress ? pane.scrollHeight : 0;
  }, [messages, progress, tab]);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [tab]);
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
    setBusy(true);
    try {
      await api("/auth/logout", { method: "POST" });
      setUser(null);
      setOrders([]);
      setTickets([]);
      setDetail(null);
      setMessages([]);
      setChat("");
      setActive(null);
      setInput("");
      setLast("");
      setError("");
      setTab("chat");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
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
          <Brand />
          <div className="intro-copy">
            <h1>Hỗ trợ thiết bị âm thanh</h1>
            <p>Tra đơn hàng, xem chính sách và gửi yêu cầu đổi trả trong cùng một cuộc trò chuyện.</p>
          </div>
          <a className="intro-credit" href="https://unsplash.com/photos/vKnT3Q0yQNA" target="_blank" rel="noreferrer">
            Ảnh: Amr Taha™ · Unsplash
          </a>
        </section>
        <section className="login-side">
          <form onSubmit={login}>
            <div className="mobile-brand"><Brand /></div>
            <span className="eyebrow">Tài khoản demo</span>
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
              <p>Chọn vai trò để điền thông tin đăng nhập mẫu.</p>
              <div className="demo-role-options">
                <button
                  type="button"
                  aria-pressed={email === "customer1@demo.local"}
                  onClick={() => { setEmail("customer1@demo.local"); setPassword("Demo123!"); }}
                >
                  Tài khoản khách hàng
                </button>
                <button
                  type="button"
                  aria-pressed={email === "staff@demo.local"}
                  onClick={() => { setEmail("staff@demo.local"); setPassword("Demo123!"); }}
                >
                  Tài khoản nhân viên
                </button>
              </div>
            </div>
          </form>
        </section>
      </div>
    );
  const dev = messages.filter((m) => m.payload.developer).at(-1)
    ?.payload.developer;
  const navigation = user.role === "staff" ? staffNavigation : customerNavigation;
  const activeTab = user.role === "staff" ? "tickets" : tab;
  const pageTitle = {
    chat: "Trung tâm hỗ trợ",
    orders: "Đơn hàng của bạn",
    catalog: "Sản phẩm",
    tickets: user.role === "staff" ? "Hộp thư hỗ trợ" : "Yêu cầu hỗ trợ",
  }[activeTab];
  const trackedOrder = orders.find((order) => order.status === "shipped") ?? orders[0];
  const returnOrder = orders.find((order) => order.status === "delivered") ?? orders[0];
  const suggestions = [
    { Icon: Package, label: "Đơn hàng của tôi đâu?", note: "Xem tiến độ giao hàng", text: "Tra cứu " + (trackedOrder?.id ?? "đơn hàng") },
    {
      Icon: RotateCcw,
      label: "Sản phẩm cần đổi trả",
      note: "Kiểm tra điều kiện tiếp nhận",
      text: returnOrder
        ? returnOrder.id + " sản phẩm không hoạt động, tôi muốn đổi hàng"
        : "Tôi muốn đổi hàng",
    },
    {
      Icon: BookOpenText,
      label: "Tìm hiểu chính sách",
      note: "Xem thời hạn và điều kiện",
      text: "Chính sách đổi trả và bảo hành thế nào?",
    },
  ];
  return (
    <div className="app">
      <aside className="sidebar">
        <Brand />
        <nav aria-label="Điều hướng chính">
          {navigation.map(({ key, Icon, label, shortLabel }) => (
            <button
              className={activeTab === key ? "selected" : ""}
              aria-label={label}
              aria-current={activeTab === key ? "page" : undefined}
              onClick={() => setTab(key)}
              key={key}
            >
              <Icon size={19} aria-hidden="true" />
              <span className="nav-label">{label}</span>
              <span className="nav-short-label">{shortLabel}</span>
              {key === "tickets" && <small className="nav-count">{tickets.length}</small>}
            </button>
          ))}
        </nav>
        <div className="profile">
          <span className="avatar">{user.name[0]}</span>
          <div>
            <b>{user.name}</b>
            <small>
              {user.role === "staff" ? "Nhân viên demo" : "Khách hàng demo"}
            </small>
          </div>
          <button className="icon-button" disabled={busy} onClick={logout} title="Đăng xuất" aria-label="Đăng xuất">
            <LogOut size={17} aria-hidden="true" />
          </button>
        </div>
      </aside>
      <main>
        <header className="workspace-header">
          <div>
            <h1>{pageTitle}</h1>
          </div>
          <span className="mode">
            <AudioLines size={16} aria-hidden="true" />
            {user.provider === "demo" ? "Chế độ demo" : "Chế độ LLM"}
          </span>
          <button
            className="icon-button mobile-logout"
            disabled={busy}
            onClick={logout}
            aria-label="Đăng xuất"
          >
            <LogOut size={19} aria-hidden="true" />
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
            <button className="icon-button" onClick={() => setError("")} aria-label="Đóng thông báo">
              <X size={19} aria-hidden="true" />
            </button>
          </div>
        )}
        {activeTab === "chat" ? (
          <div className="chat-layout">
            <section className="chat-panel">
              <div className="chat-heading">
                <span className="agent-avatar"><AudioWaveform size={22} aria-hidden="true" /></span>
                <div>
                  <b>Trợ lý AudioDesk</b>
                  <small>Tra đơn, đổi trả và bảo hành</small>
                </div>
                <button className="subtle" disabled={busy} onClick={newChat} aria-label="Cuộc trò chuyện mới">
                  <Plus size={17} aria-hidden="true" />
                  <span>Cuộc trò chuyện mới</span>
                </button>
              </div>
              <div className="messages" ref={messagePane}>
                {!messages.length && (
                  <div className="welcome">
                    <div className="welcome-hero editorial-hero">
                      <div className="editorial-body">
                        <h2>Xin chào, {user.name.split(" ").at(-1)}.</h2>
                        <p>Bạn muốn tra đơn hàng hay cần hỗ trợ về thiết bị?</p>
                      </div>
                    </div>
                    <div className="suggestions">
                      {suggestions.map(({ Icon, label, note, text }) => (
                        <button
                          key={label}
                          disabled={busy || !chat}
                          onClick={() => send(text)}
                        >
                          <span className="suggestion-icon"><Icon size={21} aria-hidden="true" /></span>
                          <span className="suggestion-copy"><b>{label}</b><small>{note}</small></span>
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
                    <Send size={16} aria-hidden="true" /> Gửi
                  </button>
                </div>
                <small>Đề xuất đổi trả cần bạn xác nhận trước khi gửi cho nhân viên.</small>
              </form>
            </section>
            <aside className="context">
              {trackedOrder && <section className="context-panel">
                <div className="context-title">
                  <span className="context-icon"><Package size={19} aria-hidden="true" /></span>
                  <h2>{trackedOrder.status === "shipped" ? "Đơn đang giao" : "Đơn của bạn"}</h2>
                </div>
                <div className="context-order">
                  <span className="reference-number">{trackedOrder.id}</span>
                  <StatusBadge status={trackedOrder.status} />
                </div>
                {trackedOrder.items?.[0] && <p>{trackedOrder.items[0].name}</p>}
                <button onClick={() => setTab("orders")}>Xem đơn hàng</button>
              </section>}
              <section className="context-panel policy-panel">
                <div className="context-title">
                  <span className="context-icon"><ShieldCheck size={19} aria-hidden="true" /></span>
                  <h2>Đổi trả và bảo hành</h2>
                </div>
                <dl>
                  <div><dt>Đổi trả do lỗi</dt><dd>30 ngày</dd></div>
                  <div><dt>Đổi ý</dt><dd>7 ngày</dd></div>
                  <div><dt>Bảo hành lỗi</dt><dd>365 ngày</dd></div>
                </dl>
                <small>Mốc tính từ ngày giao hàng theo chính sách demo.</small>
              </section>
              <button className="context-catalog" onClick={() => setTab("catalog")}>
                <Headphones size={21} aria-hidden="true" />
                Khám phá thiết bị
              </button>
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
        ) : activeTab === "catalog" ? (
          <Catalog />
        ) : activeTab === "orders" ? (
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
                      <b className="reference-number">{t.id}</b>
                      <small>
                        {t.order_id} · {t.item_id} ·{" "}
                        {t.kind === "return" ? "Đổi trả" : "Bảo hành"}
                      </small>
                      <p>{t.issue}</p>
                    </div>
                    <StatusBadge status={t.status} />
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
                <TicketCopilot key={detail.id + ":" + detail.status} ticket={detail} />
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
          <span>AudioDesk · Cửa hàng demo</span>
          {(activeTab === "catalog" || activeTab === "chat") && (
            <a href="https://unsplash.com/photos/eI4dUz-AjuA" target="_blank" rel="noreferrer">Ảnh bìa: Creatopy</a>
          )}
        </footer>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
