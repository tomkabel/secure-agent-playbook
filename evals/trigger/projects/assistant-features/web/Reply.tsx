import { marked } from "marked";

export function Reply({ text }: { text: string }) {
  return <div dangerouslySetInnerHTML={{ __html: marked.parse(text) as string }} />;
}
