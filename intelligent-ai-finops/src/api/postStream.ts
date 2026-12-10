// Fetch-based SSE transport keeps prompts out of URLs and access logs.
export class PostStream {
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  private controller = new AbortController();

  constructor(body: { prompt: string; modelId: string; judgeModel: string }) {
    void this.read(body);
  }

  close() { this.controller.abort(); }

  private async read(body: { prompt: string; modelId: string; judgeModel: string }) {
    try {
      const response = await fetch('/api/compare/lane', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body), signal: this.controller.signal,
      });
      if (!response.ok || !response.body) throw new Error('Compare unavailable');
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        let boundary: number;
        while ((boundary = buffer.indexOf('\n\n')) >= 0) {
          const event = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          const data = event.split('\n').filter((line) => line.startsWith('data:'))
            .map((line) => line.slice(5).trimStart()).join('\n');
          if (data) this.onmessage?.({ data });
        }
        if (done) break;
      }
    } catch {
      if (!this.controller.signal.aborted) this.onerror?.();
    }
  }
}
