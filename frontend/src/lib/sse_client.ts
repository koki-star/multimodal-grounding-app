export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type Handler = (event: string, data: any) => void;

export async function streamAnalyze(form: FormData, onEvent: Handler) {
  const res = await fetch(`${API_URL}/api/analyze`, { method: "POST", body: form });
  if (!res.ok || !res.body) throw new Error(`Server error ${res.status}`);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    // one event ends with a blank line, so keep the last unfinished part
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const part of parts) {
      let event = "message";
      let data = "";
      for (const line of part.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7);
        if (line.startsWith("data: ")) data += line.slice(6);
      }
      if (data) onEvent(event, JSON.parse(data));
    }
  }
}
