import readmeMarkdown from "../../README.md?raw";

type Block =
  | { type: "h1" | "h2" | "h3"; text: string }
  | { type: "paragraph"; text: string }
  | { type: "list"; items: string[] }
  | { type: "code"; text: string };

function parseMarkdown(markdown: string): Block[] {
  const lines = markdown.split("\n");
  const blocks: Block[] = [];
  let index = 0;

  const pushParagraph = (items: string[]) => {
    const text = items.join(" ").trim();
    if (text) blocks.push({ type: "paragraph", text });
  };

  while (index < lines.length) {
    const line = lines[index].trim();

    if (!line) {
      index += 1;
      continue;
    }

    if (line.startsWith("```")) {
      const codeLines: string[] = [];
      index += 1;
      while (index < lines.length && !lines[index].trim().startsWith("```")) {
        codeLines.push(lines[index]);
        index += 1;
      }
      blocks.push({ type: "code", text: codeLines.join("\n") });
      index += 1;
      continue;
    }

    if (line.startsWith("# ")) {
      blocks.push({ type: "h1", text: line.slice(2).trim() });
      index += 1;
      continue;
    }

    if (line.startsWith("## ")) {
      blocks.push({ type: "h2", text: line.slice(3).trim() });
      index += 1;
      continue;
    }

    if (line.startsWith("### ")) {
      blocks.push({ type: "h3", text: line.slice(4).trim() });
      index += 1;
      continue;
    }

    if (line.startsWith("- ")) {
      const items: string[] = [];
      while (index < lines.length && lines[index].trim().startsWith("- ")) {
        items.push(lines[index].trim().slice(2).trim());
        index += 1;
      }
      blocks.push({ type: "list", items });
      continue;
    }

    const paragraphLines: string[] = [];
    while (
      index < lines.length &&
      lines[index].trim() &&
      !lines[index].trim().startsWith("#") &&
      !lines[index].trim().startsWith("- ") &&
      !lines[index].trim().startsWith("```")
    ) {
      paragraphLines.push(lines[index].trim());
      index += 1;
    }
    pushParagraph(paragraphLines);
  }

  return blocks;
}

function renderInline(text: string) {
  const parts = text.split(/(`[^`]+`)/g);
  return parts.map((part, index) => {
    if (part.startsWith("`") && part.endsWith("`")) {
      return <code key={`${part}-${index}`}>{part.slice(1, -1)}</code>;
    }
    return <span key={`${part}-${index}`}>{part}</span>;
  });
}

export function ReadmePage() {
  const blocks = parseMarkdown(readmeMarkdown);

  return (
    <div className="leoland-readme">
      <section className="hero-card">
        <p className="eyebrow">Internal README</p>
        <h1>Leoland repo guide</h1>
        <p className="hero-copy">
          This mirrors the repo README inside the app so the current prototype posture stays visible
          alongside the experience shell.
        </p>
      </section>

      <section className="panel leoland-readme__panel">
        {blocks.map((block, index) => {
          if (block.type === "h1") {
            return (
              <div key={index} className="leoland-readme__heading">
                <p className="eyebrow">README</p>
                <h2>{block.text}</h2>
              </div>
            );
          }

          if (block.type === "h2") return <h3 key={index}>{block.text}</h3>;
          if (block.type === "h3") return <h4 key={index}>{block.text}</h4>;

          if (block.type === "list") {
            return (
              <ul key={index} className="leoland-readme__list">
                {block.items.map((item) => (
                  <li key={item}>{renderInline(item)}</li>
                ))}
              </ul>
            );
          }

          if (block.type === "code") {
            return (
              <pre key={index} className="leoland-readme__code">
                <code>{block.text}</code>
              </pre>
            );
          }

          return (
            <p key={index} className="leoland-readme__paragraph">
              {renderInline(block.text)}
            </p>
          );
        })}
      </section>
    </div>
  );
}
