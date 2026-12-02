import { apiRequest } from "./workspace-api";

export type SessionInfo = {
  user: {
    id: number;
    email: string;
    login: string;
    display_name: string;
    role: { code: string; name: string; rank: number; permissions: string[] };
    must_change_password: boolean;
  };
  workspace: { id: number; name: string; protected: boolean; kind: "solo" | "organization"; domain: string };
};

const post = <T,>(path: string, json: unknown = {}) => apiRequest<T>(path, { method: "POST", json });

/* People type name@company; the .vercel.app ending is fixed and added here */
export const loginName = (typed: string) => `${typed.trim().toLowerCase().replace(/\.vercel\.app$/, "")}.vercel.app`;
export const login = (typed: string, password: string) => post<SessionInfo>("/auth/login/", { username: loginName(typed), password });
export type SignupInput = {
  account_type: "solo" | "organization";
  username: string;
  password: string;
  display_name: string;
  workspace_name?: string;
  company_slug?: string;
  designation?: string;
  expected_size?: string;
  website?: string;
};
export const signup = (json: SignupInput) => post<SessionInfo>("/auth/signup/", json);
export const logout = () => post<{ ok: true }>("/auth/logout/");
export const resetPassword = (token: string, password: string) => post<{ ok: true }>("/auth/reset/", { token, password });
export const acceptInvite = (token: string, display_name: string, password: string) =>
  post<SessionInfo>("/auth/accept-invite/", { token, display_name, password });
export const changePassword = (current: string, password: string) => post<SessionInfo>("/auth/change-password/", { current, password });
