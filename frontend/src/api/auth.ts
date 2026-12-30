import { ENDPOINTS } from "./endpoints";
import { apiBlob, apiRequest } from "./http";
import type {
  ActivateRequest,
  AuthData,
  ChangePasswordRequest,
  LoginRequest,
  RegisterRequest,
  UpdateProfileRequest,
  UserInfo,
} from "./types";

export const authApi = {
  register(body: RegisterRequest): Promise<AuthData> {
    return apiRequest<AuthData>(ENDPOINTS.auth.register, {
      method: "POST",
      body,
      auth: false,
    });
  },

  login(body: LoginRequest): Promise<AuthData> {
    return apiRequest<AuthData>(ENDPOINTS.auth.login, {
      method: "POST",
      body,
      auth: false,
    });
  },

  me(signal?: AbortSignal): Promise<UserInfo> {
    return apiRequest<UserInfo>(ENDPOINTS.auth.me, { signal });
  },

  /** 修改当前用户个人资料：PATCH /api/v1/auth/me */
  updateProfile(body: UpdateProfileRequest): Promise<UserInfo> {
    return apiRequest<UserInfo>(ENDPOINTS.auth.me, {
      method: "PATCH",
      body,
    });
  },

  activate(body: ActivateRequest): Promise<AuthData> {
    return apiRequest<AuthData>(ENDPOINTS.auth.activate, {
      method: "POST",
      body,
      auth: false,
    });
  },

  changePassword(body: ChangePasswordRequest): Promise<null> {
    return apiRequest<null>(ENDPOINTS.auth.changePassword, {
      method: "POST",
      body,
      // 旧密码错误会返回 401 INVALID_CREDENTIALS，此时不应触发全局登出
      skipUnauthorized: true,
    });
  },

  /** 退出登录：POST /api/v1/auth/logout，通知服务端注销当前访问令牌 */
  logout(): Promise<null> {
    return apiRequest<null>(ENDPOINTS.auth.logout, {
      method: "POST",
      // 令牌已失效时仍由调用方完成本地清理，避免触发重复跳转
      skipUnauthorized: true,
    });
  },

  /** 上传或替换当前用户头像：POST /api/v1/auth/me/avatar，multipart 字段名 file */
  uploadAvatar(file: File, signal?: AbortSignal): Promise<UserInfo> {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<UserInfo>(ENDPOINTS.auth.avatar, {
      method: "POST",
      body: formData,
      signal,
    });
  },

  /** 删除当前用户头像：DELETE /api/v1/auth/me/avatar */
  deleteAvatar(): Promise<UserInfo> {
    return apiRequest<UserInfo>(ENDPOINTS.auth.avatar, { method: "DELETE" });
  },

  /** 获取当前用户头像二进制：带 Authorization 拉取 Blob，不把 JWT 拼入 URL */
  async fetchAvatar(signal?: AbortSignal): Promise<Blob> {
    return apiBlob(ENDPOINTS.auth.avatar, signal);
  },
};
