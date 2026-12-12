import fs from "node:fs";
import path from "node:path";

/**
 * Live comments for a Vite preview.
 * POST /__feedback { "text": "..." } appends one JSON line.
 * GET /__feedback returns the last 50 lines.
 * The inbox file is web/feedback/inbox.jsonl so agents can read it.
 */
export function liveFeedback(options = {}) {
  const file = options.file ?? path.resolve("feedback/inbox.jsonl");
  return {
    name: "live-feedback",
    configureServer(server) {
      server.middlewares.use("/__feedback", (req, res) => {
        if (req.method === "GET") {
          const lines = fs.existsSync(file)
            ? fs.readFileSync(file, "utf8").trim().split("\n").filter(Boolean).slice(-50)
            : [];
          res.setHeader("content-type", "application/json");
          res.end(JSON.stringify({ comments: lines.map((line) => JSON.parse(line)) }));
          return;
        }
        if (req.method !== "POST") {
          res.statusCode = 405;
          res.end();
          return;
        }
        const chunks = [];
        req.on("data", (chunk) => chunks.push(chunk));
        req.on("end", () => {
          let text = "";
          try {
            text = String(JSON.parse(Buffer.concat(chunks).toString("utf8")).text ?? "").trim();
          } catch {
            res.statusCode = 400;
            res.end('{"error":"json"}');
            return;
          }
          if (!text || text.length > 2000) {
            res.statusCode = 400;
            res.end('{"error":"text"}');
            return;
          }
          fs.mkdirSync(path.dirname(file), { recursive: true });
          fs.appendFileSync(
            file,
            `${JSON.stringify({ at: new Date().toISOString(), text })}\n`,
          );
          res.setHeader("content-type", "application/json");
          res.end('{"ok":true}');
        });
      });
    },
  };
}
