import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type MessageTimings = {
  embeddingsMs: number;
  qdrantSearchMs: number;
  llmMs: number;
  totalMs: number;
};

type MessageBubbleProps = {
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  streaming?: boolean;
  timings?: MessageTimings;
};

export function MessageBubble({ role, content, createdAt, streaming = false, timings }: MessageBubbleProps) {
  const timestamp = new Date(createdAt).toLocaleTimeString("ja-JP", {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <article className={`message message-${role}`}>
      <div className="message-meta">
        <span>{role === "user" ? "You" : "Assistant"}</span>
        <span>{timestamp}</span>
      </div>
      {role === "assistant" && timings ? (
        <div className="message-timings">
          <span>Embeddings {timings.embeddingsMs}ms</span>
          <span>Qdrant {timings.qdrantSearchMs}ms</span>
          <span>LLM {timings.llmMs}ms</span>
          <span>Total {timings.totalMs}ms</span>
        </div>
      ) : null}
      <div className="message-body">
        {role === "assistant" ? (
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{content || (streaming ? "..." : "")}</ReactMarkdown>
        ) : (
          <p>{content}</p>
        )}
      </div>
      {streaming ? <div className="message-streaming">Responding...</div> : null}
    </article>
  );
}
