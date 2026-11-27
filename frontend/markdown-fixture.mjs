import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const fixture = `# Heading

**Bold**, *italic*, and \`inline code\`.<br>

- One
- Two

| Column | Value |
| --- | --- |
| Safe | [link](https://example.com) |

\`\`\`js
const safe = true;
\`\`\`

<script>alert("not rendered")</script>`;

const output = renderToStaticMarkup(
  createElement(ReactMarkdown, { remarkPlugins: [remarkGfm] }, fixture),
);

if (!output.includes("<table>") || output.includes("<script>")) {
  throw new Error("Markdown fixture did not render safely.");
}

console.log("Markdown fixture rendered safely.");
