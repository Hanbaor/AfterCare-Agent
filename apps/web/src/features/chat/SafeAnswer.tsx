import Markdown from "react-markdown";

// Navigation and evidence come from trusted tool cards. Model prose may format text
// but cannot add images, raw HTML, or a new destination for customer actions.
export function SafeAnswer({ text }: { text: string }) {
  return (
    <div className="chat-answer">
      <Markdown
        skipHtml
        allowedElements={[
          "p",
          "strong",
          "em",
          "ul",
          "ol",
          "li",
          "blockquote",
          "code",
          "pre",
          "br",
          "h1",
          "h2",
          "h3",
          "h4",
          "hr",
        ]}
        unwrapDisallowed
      >
        {text}
      </Markdown>
    </div>
  );
}
