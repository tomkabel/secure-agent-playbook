import { execFile } from "node:child_process";
import { realpath, readFile, stat } from "node:fs/promises";
import path from "node:path";
import { promisify } from "node:util";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

const run = promisify(execFile);
const root = await realpath(process.argv[2] ?? ".");
const MAX_BYTES = 200_000;

async function insideRoot(relative: string): Promise<string> {
  const resolved = await realpath(path.join(root, relative));
  if (resolved !== root && !resolved.startsWith(root + path.sep)) {
    throw new Error("path is outside the project");
  }
  return resolved;
}

const server = new McpServer({ name: "project-reader", version: "0.4.0" });

server.registerTool(
  "read_file",
  {
    description: "Read a text file of the project.",
    inputSchema: { file: z.string().max(500) },
    annotations: { readOnlyHint: true },
  },
  async ({ file }) => {
    const target = await insideRoot(file);
    const info = await stat(target);
    if (!info.isFile() || info.size > MAX_BYTES) throw new Error("not a readable file");
    return { content: [{ type: "text", text: await readFile(target, "utf8") }] };
  },
);

server.registerTool(
  "file_history",
  {
    description: "List the last 20 commits that changed a file.",
    inputSchema: { file: z.string().max(500) },
    annotations: { readOnlyHint: true },
  },
  async ({ file }) => {
    const target = await insideRoot(file);
    const { stdout } = await run(
      "git",
      ["-C", root, "log", "-n", "20", "--format=%h %ad %s", "--date=short", "--", target],
      { timeout: 10_000, maxBuffer: MAX_BYTES },
    );
    return { content: [{ type: "text", text: stdout }] };
  },
);

await server.connect(new StdioServerTransport());
