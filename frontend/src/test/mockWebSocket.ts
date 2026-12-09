/** A stand-in for the browser WebSocket. Tests open, message, and drop it on demand. */
export class MockWebSocket {
  static instances: MockWebSocket[] = []

  url: string
  closed = false
  onopen: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null

  constructor(url: string) {
    this.url = url
    MockWebSocket.instances.push(this)
  }

  close() {
    this.closed = true
  }

  // Test helpers: simulate what the server does
  open() {
    this.onopen?.()
  }

  receive(message: unknown) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }

  drop() {
    this.onclose?.()
  }
}
