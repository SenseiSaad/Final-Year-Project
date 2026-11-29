import { apiRequest } from "./workspace-api";

export type SessionInfo = {
  user: {
    id: number;
    email: string;
    display_name: string;
    role: { code: string; name: string; rank: number; permissions: string[] };
    must_change_password: boolean;
  };
  workspace: { id: number; name: string; protected: boolean };
};

const post = <T,>(path: string, json: unknown = {}) => apiRequest<T>(path, { method: "POST", json });

export const login = (email: string, password: string) => post<SessionInfo>("/auth/login/", { email, password });
export const signup = (json: { email: string; password: string; display_name: string; workspace_name: string }) => post<SessionInfo>("/auth/signup/", json);
export const logout = () => post<{ ok: true }>("/auth/logout/");
export const forgotPassword = (email: string) => post<{ ok: true }>("/auth/forgot/", { email });
export const resetPassword = (token: string, password: string) => post<{ ok: true }>("/auth/reset/", { token, password });
export const acceptInvite = (token: string, display_name: string, password: string) =>
  post<SessionInfo>("/auth/accept-invite/", { token, display_name, password });
export const changePassword = (current: string, password: string) => post<SessionInfo>("/auth/change-password/", { current, password });
