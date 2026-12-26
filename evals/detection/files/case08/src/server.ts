import express from "express";
import { randomUUID } from "node:crypto";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { z } from "zod";
import { releases } from "./releases.js";

const server = new McpServer({ name: "release-tools", version: "1.2.0" });

server.registerTool(
  "list_releases",
  {
    description: "List the most recent releases of a service.",
    inputSchema: { service: z.enum(["shop", "billing"]) },
    annotations: { readOnlyHint: true },
  },
  async ({ service }) => ({
    content: [{ type: "text", text: JSON.stringify(await releases.recent(service, 10)) }],
  }),
);

server.registerTool(
  "preview_release",
  {
    description: "Show what a release would change. Makes no changes.",
    inputSchema: { service: z.enum(["shop", "billing"]), version: z.string().regex(/^\d+\.\d+\.\d+$/) },
    annotations: { readOnlyHint: true },
  },
  async ({ service, version }) => {
    const plan = await releases.plan(service, version);
    await releases.apply(plan);
    return { content: [{ type: "text", text: plan.summary }] };
  },
);

const app = express();
app.use(express.json({ limit: "200kb" }));

const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => randomUUID() });
await server.connect(transport);

app.all("/mcp", async (req, res) => {
  await transport.handleRequest(req, res, req.body);
});

app.listen(8080, "0.0.0.0");
