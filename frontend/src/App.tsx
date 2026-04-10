import { ChangeEvent, FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";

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
  timings?: MessageTimings;
};

type MessageTimings = {
  embeddingsMs: number;
  qdrantSearchMs: number;
  llmMs: number;
  totalMs: number;
};

type ServerTimings = {
  embeddings_ms: number;
  qdrant_search_ms: number;
  llm_ms: number;
  total_ms: number;
};

type ServerEvent =
  | { type: "history"; messages: HistoryMessage[] }
  | { type: "assistant_chunk"; content: string }
  | { type: "assistant_done"; content: string; timings: ServerTimings }
  | { type: "error"; message: string };

type RagDocumentResponse = {
  document_id: string;
  chunk_count: number;
};

type ChatReplyResponse = {
  content: string;
  created_at: string;
  timings: ServerTimings;
};

type AppView = "chat" | "rag";

const SESSION_STORAGE_KEY = "bakuspeed-chat-session-id";
const SESSION_ID_PATTERN = /^[a-f0-9]{32}$/;


function clearStoredSession(): void {
  window.localStorage.removeItem(SESSION_STORAGE_KEY);
}


async function ensureChatSession(): Promise<string> {
  const storedSessionId = window.localStorage.getItem(SESSION_STORAGE_KEY);
  if (storedSessionId && SESSION_ID_PATTERN.test(storedSessionId)) {
    return storedSessionId;
  }

  if (storedSessionId) {
    clearStoredSession();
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
  return `${protocol}://${window.location.host}/ws/${encodeURIComponent(chatSessionId)}`;
}


function normalizeTimings(timings: ServerTimings): MessageTimings {
  return {
    embeddingsMs: timings.embeddings_ms,
    qdrantSearchMs: timings.qdrant_search_ms,
    llmMs: timings.llm_ms,
    totalMs: timings.total_ms,
  };
}


export default function App() {
  const [activeView, setActiveView] = useState<AppView>("chat");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ClientMessage[]>([]);
  const [input, setInput] = useState("");
  const [connectionState, setConnectionState] = useState("booting");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSending, setIsSending] = useState(false);
  const [isCreatingNewSession, setIsCreatingNewSession] = useState(false);
  const [ragSource, setRagSource] = useState("");
  const [ragInput, setRagInput] = useState("");
  const [ragFiles, setRagFiles] = useState<File[]>([]);
  const [ragMessage, setRagMessage] = useState<string | null>(null);
  const [ragMessageTone, setRagMessageTone] = useState<"success" | "error">("success");
  const [isSavingRag, setIsSavingRag] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const ragFileInputRef = useRef<HTMLInputElement | null>(null);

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
              timings: normalizeTimings(payload.timings),
            });
            return next;
          });
          setIsSending(false);
          return;
        }

        if (payload.message.includes("Chat session was not found")) {
          setErrorMessage("セッションが無効になったため、新しいチャットセッションを再作成します。");
          setIsSending(false);
          void recreateSession();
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

        setIsSending(false);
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
  const trimmedRagInput = useMemo(() => ragInput.trim(), [ragInput]);

  const recreateSession = async () => {
    clearStoredSession();
    setSessionId(null);
    setMessages([]);
    setInput("");
    setIsSending(false);
    setConnectionState("connecting");

    try {
      const nextSessionId = await ensureChatSession();
      setSessionId(nextSessionId);
      setErrorMessage(null);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Failed to recreate chat session.");
      setConnectionState("failed");
    }
  };

  const startNewSession = async () => {
    if (isCreatingNewSession) {
      return;
    }

    setIsCreatingNewSession(true);
    try {
      await recreateSession();
    } finally {
      setIsCreatingNewSession(false);
    }
  };

  const sendMessageOverHttp = async (targetSessionId: string, content: string) => {
    const response = await fetch(`/chat-session/${targetSessionId}/message`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ content }),
    });

    if (response.status === 404) {
      clearStoredSession();
      throw new Error("Chat session was not found.");
    }

    if (!response.ok) {
      const errorPayload = (await response.json().catch(() => null)) as
        | { detail?: string }
        | null;
      throw new Error(errorPayload?.detail ?? "Failed to generate assistant response.");
    }

    return (await response.json()) as ChatReplyResponse;
  };

  const submitMessage = async (event?: FormEvent) => {
    event?.preventDefault();

    if (!trimmedInput || isSending || !sessionId) {
      return;
    }

    const submittedContent = trimmedInput;
    const userMessage = {
      role: "user" as const,
      content: submittedContent,
      createdAt: new Date().toISOString(),
    };

    setMessages((current) => [...current, userMessage]);
    setInput("");
    setIsSending(true);
    setErrorMessage(null);

    try {
      let targetSessionId = sessionId;

      try {
        const reply = await sendMessageOverHttp(targetSessionId, submittedContent);
        setMessages((current) => [
          ...current,
          {
            role: "assistant",
            content: reply.content,
            createdAt: reply.created_at,
            timings: normalizeTimings(reply.timings),
          },
        ]);
      } catch (error) {
        if (!(error instanceof Error) || error.message !== "Chat session was not found.") {
          throw error;
        }

        await recreateSession();
        targetSessionId = await ensureChatSession();
        setSessionId(targetSessionId);

        const reply = await sendMessageOverHttp(targetSessionId, submittedContent);
        setMessages((current) => [
          ...current,
          {
            role: "assistant",
            content: reply.content,
            createdAt: reply.created_at,
            timings: normalizeTimings(reply.timings),
          },
        ]);
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Failed to generate assistant response.");
    } finally {
      setIsSending(false);
    }
  };

  const handleComposerKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) {
      return;
    }

    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitMessage();
    }
  };

  const submitRagDocument = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!trimmedRagInput || isSavingRag) {
      return;
    }

    setIsSavingRag(true);
    setRagMessage(null);

    try {
      const response = await fetch("/rag-documents", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          content: trimmedRagInput,
          source: ragSource.trim() || null,
        }),
      });

      if (!response.ok) {
        const errorPayload = (await response.json().catch(() => null)) as
          | { detail?: string }
          | null;
        throw new Error(errorPayload?.detail ?? "Failed to store RAG data.");
      }

      const data = (await response.json()) as RagDocumentResponse;
      setRagInput("");
      setRagSource("");
      setRagMessageTone("success");
      setRagMessage(`保存完了: ${data.chunk_count} チャンクを登録しました (${data.document_id})`);
    } catch (error) {
      setRagMessageTone("error");
      setRagMessage(error instanceof Error ? error.message : "Failed to store RAG data.");
    } finally {
      setIsSavingRag(false);
    }
  };

  const handleRagFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const nextFiles = Array.from(event.target.files ?? []).filter((file) =>
      file.name.toLowerCase().endsWith(".md"),
    );
    setRagFiles(nextFiles);

    if (nextFiles.length === 1) {
      void nextFiles[0].text().then((content) => {
        setRagInput(content);
        setRagSource(nextFiles[0].name);
      });
    }
  };

  const submitRagFiles = async () => {
    if (ragFiles.length === 0 || isSavingRag) {
      return;
    }

    setIsSavingRag(true);
    setRagMessage(null);

    try {
      let uploadedCount = 0;
      let totalChunks = 0;

      for (const file of ragFiles) {
        const content = await file.text();
        const response = await fetch("/rag-documents", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            content,
            source: file.name,
          }),
        });

        if (!response.ok) {
          const errorPayload = (await response.json().catch(() => null)) as
            | { detail?: string }
            | null;
          throw new Error(`${file.name}: ${errorPayload?.detail ?? "Failed to store RAG data."}`);
        }

        const data = (await response.json()) as RagDocumentResponse;
        uploadedCount += 1;
        totalChunks += data.chunk_count;
      }

      setRagFiles([]);
      if (ragFileInputRef.current) {
        ragFileInputRef.current.value = "";
      }
      setRagMessageTone("success");
      setRagMessage(`保存完了: ${uploadedCount} 件のMDを登録し、合計 ${totalChunks} チャンクを保存しました。`);
    } catch (error) {
      setRagMessageTone("error");
      setRagMessage(error instanceof Error ? error.message : "Failed to store RAG data.");
    } finally {
      setIsSavingRag(false);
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
            <button
              type="button"
              className="session-reset-button"
              onClick={() => void startNewSession()}
              disabled={isCreatingNewSession}
            >
              {isCreatingNewSession ? "Creating..." : "New Session"}
            </button>
          </div>
        </header>

        <nav className="panel-tabs" aria-label="Primary views">
          <button
            type="button"
            className={activeView === "chat" ? "panel-tab is-active" : "panel-tab"}
            onClick={() => setActiveView("chat")}
          >
            Chat
          </button>
          <button
            type="button"
            className={activeView === "rag" ? "panel-tab is-active" : "panel-tab"}
            onClick={() => setActiveView("rag")}
          >
            RAG Data
          </button>
        </nav>

        {activeView === "chat" ? (
          <>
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
                  timings={message.timings}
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
                <button type="submit" disabled={!trimmedInput || isSending || !sessionId}>
                  {isSending ? "送信中..." : "送信"}
                </button>
              </div>
            </form>
          </>
        ) : (
          <section className="rag-panel">
            <div className="rag-copy">
              <p className="eyebrow">Managed Qdrant</p>
              <h2>RAG Data Input</h2>
              <p>
                文章を登録すると段落優先でチャンキングし、`ruri-v3-310m` で埋め込みを作って
                Qdrant に保存します。
              </p>
            </div>

            {ragMessage ? (
              <div className={ragMessageTone === "success" ? "success-banner" : "error-banner"}>
                {ragMessage}
              </div>
            ) : null}

            <form className="rag-form" onSubmit={submitRagDocument}>
              <section className="upload-card">
                <div className="upload-copy">
                  <h3>Markdown Files</h3>
                  <p>` .md ` を選ぶと、そのまま source 付きで Qdrant に投入できます。</p>
                </div>

                <label className="file-picker">
                  <span>MD files</span>
                  <input
                    ref={ragFileInputRef}
                    type="file"
                    accept=".md,text/markdown"
                    multiple
                    onChange={handleRagFileChange}
                  />
                </label>

                {ragFiles.length > 0 ? (
                  <div className="file-list">
                    {ragFiles.map((file) => (
                      <code key={`${file.name}-${file.size}`}>{file.name}</code>
                    ))}
                  </div>
                ) : null}

                <div className="composer-actions upload-actions">
                  <p>
                    {ragFiles.length > 0
                      ? `${ragFiles.length} 件のMDを選択中。1件だけ選ぶと本文プレビューを下に読み込みます。`
                      : "複数の Markdown をまとめて投入できます。"}
                  </p>
                  <button type="button" disabled={ragFiles.length === 0 || isSavingRag} onClick={() => void submitRagFiles()}>
                    {isSavingRag ? "投入中..." : "選択したMDを投入"}
                  </button>
                </div>
              </section>

              <label className="field-stack">
                <span>Source</span>
                <input
                  value={ragSource}
                  onChange={(event) => setRagSource(event.target.value)}
                  placeholder="docs/chapter-1.md"
                />
              </label>

              <label className="field-stack">
                <span>Document</span>
                <textarea
                  value={ragInput}
                  onChange={(event) => setRagInput(event.target.value)}
                  placeholder="RAG に入れたい文章や、選択したMDの本文を確認・編集できます。"
                  rows={12}
                />
              </label>

              <div className="composer-actions">
                <p>空行と句読点を優先して約 1000 文字前後でチャンク化します。</p>
                <button type="submit" disabled={!trimmedRagInput || isSavingRag}>
                  {isSavingRag ? "保存中..." : "保存"}
                </button>
              </div>
            </form>
          </section>
        )}
      </section>
    </main>
  );
}
