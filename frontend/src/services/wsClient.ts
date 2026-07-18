import type { WsClientMessage, WsServerMessage } from '@/types';
import { MockWebSocket } from '@/mocks/mockWsServer';
import { ensureAuth } from './authApi';

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';
const WS_BASE = import.meta.env.VITE_WS_URL || `ws://${window.location.host}`;

type MessageHandler = (msg: WsServerMessage) => void;

class WsClientClass {
  private ws: WebSocket | MockWebSocket | null = null;
  private handler: MessageHandler | null = null;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private reconnectDelay = 1000;
  private maxReconnectDelay = 30000;
  private lastSceneId: string | null = null;
  private shouldReconnect = false;
  private authToken: string | null = null;
  private pending: WsClientMessage[] = [];

  /** Open WS early (e.g. on home page) so practice start is faster. */
  warmConnection(): void {
    if (USE_MOCK) return;
    const state = this.ws ? (this.ws as WebSocket).readyState : WebSocket.CLOSED;
    if (state === WebSocket.OPEN || state === WebSocket.CONNECTING) return;
    void ensureAuth().then((token) => {
      this.authToken = token;
      if (!this.ws || (this.ws as WebSocket).readyState === WebSocket.CLOSED) {
        this._createWebSocket(token);
      }
    });
  }

  connect(handler: MessageHandler): void {
    this.handler = handler;
    this.shouldReconnect = true;

    if (USE_MOCK) {
      this.disconnect();
      this.ws = new MockWebSocket();
      this.ws.onmessage = (data: string) => {
        const msg = JSON.parse(data) as WsServerMessage;
        this.handler?.(msg);
      };
      this.ws.onclose = () => {};
      return;
    }

    const state = this.ws ? (this.ws as WebSocket).readyState : WebSocket.CLOSED;
    if (state === WebSocket.OPEN || state === WebSocket.CONNECTING) {
      return;
    }

    this.disconnect();
    void this._connectWithAuth();
  }

  private async _connectWithAuth(): Promise<void> {
    try {
      this.authToken = await ensureAuth();
      this._createWebSocket(this.authToken);
    } catch {
      this._createWebSocket();
    }
  }

  private _wsUrl(token?: string): string {
    const base = `${WS_BASE}/ws/practice`;
    return token ? `${base}?token=${encodeURIComponent(token)}` : base;
  }

  private _createWebSocket(token?: string): void {
    const url = this._wsUrl(token);
    this.ws = new WebSocket(url);

    this.ws.onopen = () => {
      this.reconnectDelay = 1000;
      this.handler?.({ type: 'connected' } as WsServerMessage);

      const hasPendingStart = this.pending.some((m) => m.type === 'start');
      if (this.lastSceneId && !hasPendingStart) {
        this._sendNow({ type: 'start', sceneId: this.lastSceneId });
      }
      this._flushPending();
    };

    this.ws.onmessage = (event: MessageEvent) => {
      const msg = JSON.parse(event.data as string) as WsServerMessage;
      this.handler?.(msg);
    };

    this.ws.onclose = (event: CloseEvent) => {
      this.handler?.({ type: 'disconnected' } as WsServerMessage);
      if (this.shouldReconnect && event.code !== 1000) {
        this.scheduleReconnect();
      }
    };

    this.ws.onerror = () => {
      this.ws?.close?.();
    };
  }

  private _sendNow(msg: WsClientMessage): void {
    if (!this.ws || USE_MOCK) return;
    if ((this.ws as WebSocket).readyState === WebSocket.OPEN) {
      (this.ws as WebSocket).send(JSON.stringify(msg));
    }
  }

  private _flushPending(): void {
    const queue = this.pending.splice(0);
    for (const msg of queue) {
      this.send(msg);
    }
  }

  send(msg: WsClientMessage): void {
    if (msg.type === 'start' && 'sceneId' in msg) {
      this.lastSceneId = msg.sceneId;
    }
    if (msg.type === 'end') {
      this.lastSceneId = null;
      this.shouldReconnect = false;
      this.pending = [];
    }

    if (USE_MOCK) {
      if (!this.ws) return;
      (this.ws as MockWebSocket).handleClientMessage(JSON.stringify(msg));
      return;
    }

    if (!this.ws || (this.ws as WebSocket).readyState !== WebSocket.OPEN) {
      this.pending.push(msg);
      return;
    }

    this._sendNow(msg);
  }

  disconnect(): void {
    this.shouldReconnect = false;
    this.pending = [];
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      if (USE_MOCK) {
        (this.ws as MockWebSocket).close();
      } else {
        (this.ws as WebSocket).close(1000);
      }
      this.ws = null;
    }
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimer) return;

    this.handler?.({
      type: 'reconnecting',
      delay: this.reconnectDelay,
    } as WsServerMessage);

    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      if (this.handler && this.shouldReconnect) {
        void this._connectWithAuth();
      }
    }, this.reconnectDelay);

    this.reconnectDelay = Math.min(this.reconnectDelay * 2, this.maxReconnectDelay);
  }
}

export const wsClient = new WsClientClass();
