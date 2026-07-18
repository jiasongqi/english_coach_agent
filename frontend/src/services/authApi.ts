import { apiPost } from './apiClient';

const TOKEN_KEY = 'english_coach_token';
const USER_ID_KEY = 'english_coach_user_id';

export interface AuthToken {
  accessToken: string;
  userId: string;
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUserId(): string {
  return localStorage.getItem(USER_ID_KEY) || 'default';
}

export function setAuth(token: AuthToken): void {
  localStorage.setItem(TOKEN_KEY, token.accessToken);
  localStorage.setItem(USER_ID_KEY, token.userId);
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_ID_KEY);
}

/** Obtain or refresh JWT for the current user. */
export async function ensureAuth(userId?: string): Promise<string> {
  const existing = getStoredToken();
  const uid = userId || getStoredUserId();
  if (existing) return existing;

  const resp = await apiPost<{
    accessToken: string;
    userId: string;
  }>('/api/auth/token', { userId: uid });

  setAuth({ accessToken: resp.accessToken, userId: resp.userId });
  return resp.accessToken;
}
