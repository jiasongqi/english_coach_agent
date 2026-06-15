import type { UserBasic, UserMemory } from '@/types';
import { apiGet } from './apiClient';

interface ProfileResponse {
  userBasic: UserBasic;
  memory: UserMemory;
}

export const userApi = {
  getProfile: (): Promise<ProfileResponse> => apiGet('/api/user/profile'),
};
