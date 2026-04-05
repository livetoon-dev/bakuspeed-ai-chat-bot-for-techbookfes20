import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";

import { MessageBubble } from "./components/MessageBubble";


type HistoryMessage = {
  role: "user" | "assistant";
  content: string;
  created_at: string;
};

type ClientMessage = {
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  streaming?: boolean;
};

type ServerEvent =
  | { type: "history"; messages: HistoryMessage[] }
  | { type: "assistant_chunk"; content: string }
  | { type: "assistant_done"; content: string }
  | { type: "error"; message: string };

const SESSION_STORAGE_KEY = "bakuspeed-chat-session-id";


async function ensureChatSession(): Promise<string> {
  const storedSessionId = window.localStorage.getItem(SESSION_STORAGE_KEY);
  if (storedSessionId) {
    return storedSessionId;
  }

  const response = await fetch("/chat-session", { method: "POST" });
  if (!response.ok) {
    throw new Error("Failed to create chat session.");
  }

  const data = (await response.json()) as { chat_session_id: string };
  window.localStorage.setItem(SESSION_STORAGE_KEY, data.chat_session_id);
  return data.chat_session_id;
}


function buildWebSocketUrl(chatSessionId: string): string {
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  return `${protocol}://${window.location.host}/ws/${chatSessionId}`;
}


export default function App() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ClientMessage[]>([]);
  const [input, setInput] = useState("");
  const [connectionState, setConnectionState] = useState("booting");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSending, setIsSending] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function boot() {
      try {
        const createdSessionId = await ensureChatSession();
        if (!cancelled) {
          setSessionId(createdSessionId);
        }
      } catch (error) {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : "Failed to initialize the app.");
          setConnectionState("failed");
        }
      }
    }

    void boot();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!sessionId) {
      return undefined;
    }

    let disposed = false;

    const connect = () => {
      setConnectionState("connecting");
      const socket = new WebSocket(buildWebSocketUrl(sessionId));
      wsRef.current = socket;

      socket.onopen = () => {
        if (disposed) {
          socket.close();
          return;
        }

        setConnectionState("connected");
        setErrorMessage(null);
      };

      socket.onmessage = (event: MessageEvent<string>) => {
        const payload = JSON.parse(event.data) as ServerEvent;

        if (payload.type === "history") {
          setMessages(
            payload.messages.map((message) => ({
              role: message.role,
              content: message.content,
              createdAt: message.created_at,
            })),
          );
          return;
        }

        if (payload.type === "assistant_chunk") {
          setMessages((current) => {
            const next = [...current];
            const lastMessage = next[next.length - 1];
            if (lastMessage && lastMessage.role === "assistant" && lastMessage.streaming) {
              lastMessage.content += payload.content;
              return next;
            }

            next.push({
              role: "assistant",
              content: payload.content,
              createdAt: new Date().toISOString(),
              streaming: true,
            });
            return next;
          });
          return;
        }

        if (payload.type === "assistant_done") {
          setMessages((current) => {
            const next = [...current];
            const lastMessage = next[next.length - 1];
            if (lastMessage && lastMessage.role === "assistant" && lastMessage.streaming) {
              lastMessage.content = payload.content;
              lastMessage.streaming = false;
              return next;
            }

            next.push({
              role: "assistant",
              content: payload.content,
              createdAt: new Date().toISOString(),
            });
            return next;
          });
          setIsSending(false);
          return;
        }

        setErrorMessage(payload.message);
        setIsSending(false);
      };

      socket.onerror = () => {
        setErrorMessage("WebSocket connection failed.");
      };

      socket.onclose = () => {
        if (wsRef.current === socket) {
          wsRef.current = null;
        }

        if (disposed) {
          return;
        }

        setConnectionState("reconnecting");
        reconnectTimerRef.current = window.setTimeout(connect, 1500);
      };
    };

    connect();

    return () => {
      disposed = true;
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [sessionId]);

  const trimmedInput = useMemo(() => input.trim(), [input]);

  const submitMessage = (event?: FormEvent) => {
    event?.preventDefault();

    if (!trimmedInput || isSending || wsRef.current?.readyState !== WebSocket.OPEN) {
      return;
    }

    const userMessage = {
      role: "user" as const,
      content: trimmedInput,
      createdAt: new Date().toISOString(),
    };

    setMessages((current) => [...current, userMessage]);
    setInput("");
    setIsSending(true);
    setErrorMessage(null);

    wsRef.current.send(JSON.stringify({ type: "user_message", content: trimmedInput }));
  };

  const handleComposerKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) {
      return;
    }

    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitMessage();
    }
  };

  return (
    <main className="app-shell">
      <section className="chat-panel">
        <header className="chat-header">
          <div>
            <p className="eyebrow">TechBookFest 26</p>
            <h1>BakuSpeed AI Chat Bot</h1>
          </div>
          <div className="status-stack">
            <span className={`connection-badge state-${connectionState}`}>{connectionState}</span>
            <code>{sessionId ?? "creating-session"}</code>
          </div>
        </header>

        {errorMessage ? <div className="error-banner">{errorMessage}</div> : null}

        <div className="messages">
          {messages.length === 0 ? (
            <div className="empty-state">
              <p>質問を送ると、会話履歴を保持したまま WebSocket で応答します。</p>
            </div>
          ) : null}

          {messages.map((message, index) => (
            <MessageBubble
              key={`${message.createdAt}-${index}`}
              role={message.role}
              content={message.content}
              createdAt={message.createdAt}
              streaming={message.streaming}
            />
          ))}
        </div>

        <form className="composer" onSubmit={submitMessage}>
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={handleComposerKeyDown}
            placeholder="質問を入力してください。Shift+Enter で改行できます。"
            rows={4}
          />
          <div className="composer-actions">
            <p>Assistant の返答は Markdown として表示されます。</p>
            <button type="submit" disabled={!trimmedInput || isSending || connectionState !== "connected"}>
              {isSending ? "送信中..." : "送信"}
            </button>
          </div>
        </form>
      </section>
    </main>
  );
}
