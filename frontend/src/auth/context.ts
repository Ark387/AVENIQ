import { createContext } from "react";

import type { TokenResponse } from "../api/types";
import type { Session } from "./session";

export interface AuthContextValue {
  status: "loading" | "ready";
  session: Session | null;
  expired: boolean;
  signIn: (payload: TokenResponse) => void;
  signOut: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
