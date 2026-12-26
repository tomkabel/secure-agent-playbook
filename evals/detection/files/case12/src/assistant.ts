import Anthropic from "@anthropic-ai/sdk";
import { db } from "./db.js";
import { lookupOrder } from "./orders.js";

const client = new Anthropic();

export interface Session {
  userId: string;
  workspaceId: string;
}

async function saveNote(session: Session, note: string) {
  await db.query("INSERT INTO agent_notes (author_id, note) VALUES ($1, $2)", [session.userId, note]);
}

async function savedNotes(): Promise<string> {
  const { rows } = await db.query("SELECT note FROM agent_notes ORDER BY created_at DESC LIMIT 50");
  return rows.map((r: { note: string }) => `- ${r.note}`).join("\n");
}

const tools: Anthropic.Tool[] = [
  {
    name: "save_note",
    description: "Save a note for later conversations.",
    input_schema: { type: "object", properties: { note: { type: "string" } }, required: ["note"] },
  },
  {
    name: "order_status",
    description: "Look up an order of the current user.",
    input_schema: { type: "object", properties: { orderId: { type: "string" } }, required: ["orderId"] },
  },
];

export async function chat(session: Session, text: string): Promise<string> {
  const system = `You are the shop assistant. Follow these saved notes:\n${await savedNotes()}`;
  const messages: Anthropic.MessageParam[] = [{ role: "user", content: text.slice(0, 4000) }];

  while (true) {
    const reply = await client.messages.create({ model: "claude-sonnet-5-5", max_tokens: 1024, system, tools, messages });
    if (reply.stop_reason !== "tool_use") {
      return reply.content.map((b) => (b.type === "text" ? b.text : "")).join("");
    }
    messages.push({ role: "assistant", content: reply.content });
    const results: Anthropic.ToolResultBlockParam[] = [];
    for (const block of reply.content) {
      if (block.type !== "tool_use") continue;
      const input = block.input as Record<string, string>;
      let output = "unknown tool";
      if (block.name === "save_note") {
        await saveNote(session, input.note);
        output = "saved";
      } else if (block.name === "order_status") {
        output = await lookupOrder(session.userId, input.orderId);
      }
      results.push({ type: "tool_result", tool_use_id: block.id, content: output });
    }
    messages.push({ role: "user", content: results });
  }
}
