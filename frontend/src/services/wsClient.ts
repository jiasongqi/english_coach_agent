import type { WsClientMessage, WsServerMessage } from '@/types';
import { MockWebSocket } from '@/mocks/mockWsServer';

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';
const WS_URL = import.meta.env.VITE_WS_URL || `ws://${window.location.host}`;

type MessageHandler = (msg: WsServerMessage) => void;

class WsClientClass {
  private ws: WebSocket | MockWebSocket | null = null;
  private handler: MessageHandler | null = null;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private reconnectDelay = 1000;

  connect(handler: MessageHandler): void {
    this.handler = handler;
    this.disconnect();

    if (USE_MOCK) {
      this.ws = new MockWebSocket();
      this.ws.onmessage = (data: string) => {
        const msg = JSON.parse(data) as WsServerMessage;
        this.handler?.(msg);
      };
      this.ws.onclose = () => {};
      this.handler?.({
        type: 'session_started',
        sessionId: 'mock-session',
        mode: 'choice',
      });
    } else {
      const url = `${WS_URL}/ws/practice`;
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.reconnectDelay = 1000;
      };

      this.ws.onmessage = (event: MessageEvent) => {
        const msg = JSON.parse(event.data as string) as WsServerMessage;
        this.handler?.(msg);
      };

      this.ws.onclose = () => {
        this.scheduleReconnect();
      };

      this.ws.onerror = () => {
        this.ws?.close?.();
      };
    }
  }

  send(msg: WsClientMessage): void {
    if (!this.ws) return;
    if (USE_MOCK) {
      (this.ws as MockWebSocket).handleClientMessage(JSON.stringify(msg));
    } else {
      (this.ws as WebSocket).send(JSON.stringify(msg));
    }
  }

  disconnect(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      if (USE_MOCK) {
        (this.ws as MockWebSocket).close();
      } else {
        (this.ws as WebSocket).close();
      }
      this.ws = null;
    }
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimer) return;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      if (this.handler) {
        this.connect(this.handler);
      }
    }, this.reconnectDelay);
    this.reconnectDelay = Math.min(this.reconnectDelay * 2, 30000);
  }
}

export const wsClient = new WsClientClass();
