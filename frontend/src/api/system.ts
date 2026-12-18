import api, { rootApi } from "./client";
import type { HealthStatus, LlmStatus, SafeSettings } from "./types";

export async function getHealth(): Promise<HealthStatus> {
  const { data } = await rootApi.get<HealthStatus>("/health");
  return data;
}

export async function getLlmStatus(): Promise<LlmStatus> {
  const { data } = await api.get<LlmStatus>("/system/providers/status");
  return data;
}

export async function getSafeSettings(): Promise<SafeSettings> {
  const { data } = await api.get<SafeSettings>("/system/settings");
  return data;
}
