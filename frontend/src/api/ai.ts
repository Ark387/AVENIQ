import { getSession } from "../auth/session";
import api from "./client";
import type {
  AgentEventList,
  AgentRun,
  AgentTurn,
  AgentTurnAccepted,
  Approval,
  ApprovalList,
  ConversationDetail,
  ConversationList,
  MessageList,
} from "./types";

export async function sendChatMessage(payload: {
  message: string;
  conversation_id?: number;
  idempotency_key?: string;
}): Promise<AgentTurn | AgentTurnAccepted> {
  const { data } = await api.post<AgentTurn | AgentTurnAccepted>("/ai/chat", payload);
  return data;
}

export async function listConversations(): Promise<ConversationList> {
  const { data } = await api.get<ConversationList>("/ai/conversations");
  return data;
}

export async function getConversation(conversationId: number): Promise<ConversationDetail> {
  const { data } = await api.get<ConversationDetail>(`/ai/conversations/${conversationId}`);
  return data;
}

export async function listMessages(conversationId: number): Promise<MessageList> {
  const { data } = await api.get<MessageList>(`/ai/conversations/${conversationId}/messages`, {
    params: { limit: 100 },
  });
  return data;
}

export async function getRun(runId: number): Promise<AgentRun> {
  const { data } = await api.get<AgentRun>(`/ai/runs/${runId}`);
  return data;
}

export async function listRunEvents(runId: number, afterId = 0): Promise<AgentEventList> {
  const { data } = await api.get<AgentEventList>(`/ai/runs/${runId}/events`, {
    params: { after_id: afterId, limit: 200 },
  });
  return data;
}

export async function listApprovals(status: string | null = "PENDING"): Promise<ApprovalList> {
  const { data } = await api.get<ApprovalList>("/ai/approvals", {
    params: status ? { status } : {},
  });
  return data;
}

export async function getApproval(approvalId: number): Promise<Approval> {
  const { data } = await api.get<Approval>(`/ai/approvals/${approvalId}`);
  return data;
}

export async function decideApproval(
  approvalId: number,
  decision: "APPROVED" | "REJECTED",
): Promise<AgentTurn> {
  const { data } = await api.post<AgentTurn>(`/ai/approvals/${approvalId}/decision`, {
    decision,
  });
  return data;
}

export interface StreamCallbacks {
  onEvent: (event: string, data: unknown, id: number | null) => void;
  onDone: () => void;
  onError: (error: Error) => void;
}

/** Consume the authenticated SSE endpoint with fetch + ReadableStream. */
export function streamRun(
  runId: number,
  afterId: number,
  callbacks: StreamCallbacks,
): () => void {
  const controller = new AbortController();

  const consume = async () => {
    const session = getSession();
    const response = await fetch(
      `/api/v1/ai/runs/${runId}/events/stream?after_id=${afterId}`,
      {
        headers: {
          Accept: "text/event-stream",
          ...(session?.token ? { Authorization: `Bearer ${session.token}` } : {}),
        },
        signal: controller.signal,
      },
    );
    if (!response.ok || !response.body) {
      throw new Error(`Stream unavailable (${response.status})`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let eventName = "message";
    let eventId: number | null = null;
    let dataLines: string[] = [];
    let finished = false;

    const dispatch = () => {
      if (dataLines.length) {
        const raw = dataLines.join("\n");
        let parsed: unknown = raw;
        try {
          parsed = JSON.parse(raw);
        } catch {
          // Keep raw text for unexpected frames.
        }
        callbacks.onEvent(eventName, parsed, eventId);
        if (eventName === "turn.completed") finished = true;
      }
      eventName = "message";
      eventId = null;
      dataLines = [];
    };

    while (!finished) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        if (line === "") {
          dispatch();
          if (finished) break;
        } else if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("id:")) {
          const parsed = Number(line.slice(3).trim());
          eventId = Number.isFinite(parsed) ? parsed : null;
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trimStart());
        }
      }
    }
    callbacks.onDone();
  };

  consume().catch((error: unknown) => {
    if (controller.signal.aborted) return;
    callbacks.onError(error instanceof Error ? error : new Error("Stream failed"));
  });

  return () => controller.abort();
}
