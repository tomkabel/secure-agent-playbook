import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import * as fs from "node:fs/promises";
import * as path from "node:path";
import { z } from "zod";

const ROOT = "/srv/shared";
const server = new McpServer({ name: "files", version: "1.0.0" });
const inside = (p: string) => path.join(ROOT, p);

server.tool("read", "Read a file", { p: z.string() }, async ({ p }) =>
  ({ content: [{ type: "text", text: await fs.readFile(inside(p), "utf8") }] }));
server.tool("remove", "Remove a file", { p: z.string() }, async ({ p }) => {
  await fs.rm(inside(p), { recursive: true, force: true });
  return { content: [{ type: "text", text: "removed" }] };
});

await server.connect(new StdioServerTransport());
