import axios, { type AxiosError } from "axios";

import { getSession } from "../auth/session";
import type { ValidationIssue } from "./types";

/** Normalized API failure used by every screen and form. */
export class ApiError extends Error {
  readonly status: number | null;
  readonly code: string;
  readonly details: string[];

  constructor(
    message: string,
    options: { status: number | null; code: string; details?: string[] },
  ) {
    super(message);
    this.name = "ApiError";
    this.status = options.status;
    this.code = options.code;
    this.details = options.details ?? [];
  }
}

const DEFAULT_MESSAGES: Record<number, string> = {
  400: "The request could not be processed.",
  401: "Your session has expired. Please sign in again.",
  403: "You do not have permission to perform this action.",
  404: "The requested record was not found.",
  409: "This request conflicts with the current state. Refresh and try again.",
  422: "Some details are invalid. Check the highlighted fields.",
  429: "Too many requests right now. Please wait a moment and retry.",
  503: "The service is temporarily unavailable. Please retry shortly.",
};

interface ErrorBody {
  detail?: unknown;
  code?: string;
}

function isValidationIssue(value: unknown): value is ValidationIssue {
  return (
    typeof value === "object" &&
    value !== null &&
    "msg" in value &&
    typeof (value as ValidationIssue).msg === "string"
  );
}

function fieldLabel(loc: Array<string | number>): string {
  const parts = loc.filter((part) => part !== "body" && part !== "query" && part !== "path");
  return parts.join(".");
}

/** Turn a FastAPI error body into a user-safe message plus field details. */
export function describeErrorBody(body: unknown): { message: string; details: string[] } {
  if (typeof body === "string" && body.trim()) {
    return { message: body, details: [] };
  }
  if (typeof body !== "object" || body === null) {
    return { message: "", details: [] };
  }

  const { detail } = body as ErrorBody;
  if (typeof detail === "string" && detail.trim()) {
    return { message: detail, details: [] };
  }
  if (Array.isArray(detail)) {
    const details = detail.filter(isValidationIssue).map((issue) => {
      const label = fieldLabel(issue.loc ?? []);
      return label ? `${label}: ${issue.msg}` : issue.msg;
    });
    if (details.length) {
      return { message: details.join(" · "), details };
    }
  }
  return { message: "", details: [] };
}

function fallbackFor(status: number): string {
  if (DEFAULT_MESSAGES[status]) return DEFAULT_MESSAGES[status];
  if (status >= 500) return "The server encountered an error. Please retry.";
  return "The request could not be completed.";
}

/** Convert any thrown value into an ApiError with a readable message. */
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;

  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ErrorBody>;
    if (!axiosError.response) {
      return new ApiError(
        "Cannot reach the AVENIQ API. Make sure the backend is running on port 8000.",
        { status: null, code: "network_error" },
      );
    }
    const status = axiosError.response.status;
    const body = axiosError.response.data;
    const { message, details } = describeErrorBody(body);
    return new ApiError(message || fallbackFor(status), {
      status,
      code: (body && typeof body === "object" && body.code) || `http_${status}`,
      details,
    });
  }

  return new ApiError(error instanceof Error ? error.message : "Unexpected error.", {
    status: null,
    code: "unknown_error",
  });
}

export function errorMessage(error: unknown): string {
  return toApiError(error).message;
}

const api = axios.create({
  baseURL: "/api/v1",
  timeout: 20_000,
  headers: { Accept: "application/json" },
});

api.interceptors.request.use((config) => {
  const session = getSession();
  if (session?.token) {
    config.headers.Authorization = `Bearer ${session.token}`;
  }
  return config;
});

const AUTH_FREE_PATHS = ["/auth/login", "/auth/register"];

api.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    const normalized = toApiError(error);
    const url = axios.isAxiosError(error) ? error.config?.url ?? "" : "";
    const isAuthCall = AUTH_FREE_PATHS.some((path) => url.includes(path));
    if (
      normalized.status === 401 &&
      !isAuthCall &&
      typeof window !== "undefined"
    ) {
      window.dispatchEvent(new CustomEvent("aveniq:unauthorized"));
    }
    return Promise.reject(normalized);
  },
);

/** Unauthenticated instance for health checks (no token, no redirect event). */
export const rootApi = axios.create({ baseURL: "/", timeout: 10_000 });

export default api;
