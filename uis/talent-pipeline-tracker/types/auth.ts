/** Types for the Nexova account API (services/api): login, users and profiles. */

export type Role = "admin" | "manager" | "user";

export interface Profile {
  id: number;
  user_id: number;
  name: string | null;
  phone: string | null;
  address: string | null;
}

export interface Me {
  id: number;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  profile: Profile | null;
}

export interface ProfileInput {
  name: string;
  phone: string;
  address: string;
}

export interface RegisterInput extends ProfileInput {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
}
