export interface ParsedSSEEvent {
  event: string;
  data: string;
  id?: string;
}

/**
 * 逐块解析 `text/event-stream` 响应。
 * 处理多行 data、CRLF、事件之间以空行分隔以及流结尾的残留内容。
 */
export async function readSSEStream(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: ParsedSSEEvent) => void,
): Promise<void> {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const flushBlock = (block: string) => {
    let eventName = "message";
    let dataLines: string[] = [];
    let eventId: string | undefined;

    block.split(/\r?\n/).forEach((line) => {
      if (!line || line.startsWith(":")) return;
      const separator = line.indexOf(":");
      const field = separator === -1 ? line : line.slice(0, separator);
      let value = separator === -1 ? "" : line.slice(separator + 1);
      if (value.startsWith(" ")) value = value.slice(1);

      if (field === "event") eventName = value;
      if (field === "data") dataLines.push(value);
      if (field === "id") eventId = value;
    });

    if (dataLines.length > 0) {
      onEvent({ event: eventName, data: dataLines.join("\n"), id: eventId });
    }
  };

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

      let boundary = buffer.indexOf("\n\n");
      while (boundary !== -1) {
        const block = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        if (block.trim()) flushBlock(block);
        boundary = buffer.indexOf("\n\n");
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) flushBlock(buffer);
  } finally {
    reader.releaseLock();
  }
}
