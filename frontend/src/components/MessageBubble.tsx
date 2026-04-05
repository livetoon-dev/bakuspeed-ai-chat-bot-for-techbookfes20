import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type MessageBubbleProps = {
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  streaming?: boolean;
};

export function MessageBubble({ role, content, createdAt, streaming = false }: MessageBubbleProps) {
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
