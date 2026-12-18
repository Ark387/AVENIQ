import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowRight,
  CheckCircle2,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  Sparkles,
  WifiOff,
} from "lucide-react";
import { Link } from "react-router-dom";

import {
  getConversation,
  getRun,
  listConversations,
  listMessages,
  listRunEvents,
  sendChatMessage,
  streamRun,
} from "../api/ai";
import { errorMessage } from "../api/client";
import type {
  AgentEvent,
  AgentRun,
  AgentTurnAccepted,
  ConversationDetail,
  ConversationSummary,
  MessageList,
} from "../api/types";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { PageHeader } from "../components/ui/PageHeader";
import { EmptyState, ErrorState, InlineAlert, PageSpinner } from "../components/ui/States";
import { useToast } from "../components/ui/Toast";
import { formatTime } from "../lib/format";

export default function AssistantPage() {
  const { notify } = useToast();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [messages, setMessages] = useState<MessageList | null>(null);
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [run, setRun] = useState<AgentRun | null>(null);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [polling, setPolling] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [lastMessage, setLastMessage] = useState("");

  const stopRef = useRef<(() => void) | null>(null);
  const pollRef = useRef<number | null>(null);
  const lastIdRef = useRef(0);
  const finishedRef = useRef(false);
  const activeRef = useRef<number | null>(null);
  activeRef.current = activeId;

  const refreshConversations = useCallback(async () => {
    try {
      const data = await listConversations();
      setConversations(data.items);
      return data.items;
    } catch (caught) {
      setError(errorMessage(caught));
      return [];
    }
  }, []);

  useEffect(() => {
    refreshConversations()
      .then((items) => {
        if (items.length > 0) setActiveId((current) => current ?? items[0].conversation_id);
      })
      .finally(() => setLoading(false));
  }, [refreshConversations]);

  useEffect(() => {
    if (activeId === null) {
      setMessages(null);
      setDetail(null);
      setEvents([]);
      setRun(null);
      return;
    }
    let alive = true;
    setLoading(true);
    setError(null);
    Promise.all([listMessages(activeId), getConversation(activeId)])
      .then(([messageList, conversation]) => {
        if (!alive) return;
        setMessages(messageList);
        setDetail(conversation);
        const latest = conversation.latest_run;
        setRun(latest);
        if (!latest) {
          setEvents([]);
          lastIdRef.current = 0;
          return;
        }
        return listRunEvents(latest.run_id, 0).then((eventList) => {
          if (!alive) return;
          setEvents(eventList.items);
          lastIdRef.current = eventList.next_after_id;
          if (latest.status === "RUNNING") {
            beginStream(latest.run_id, eventList.next_after_id);
          }
        });
      })
      .catch((caught) => {
        if (alive) setError(errorMessage(caught));
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, refreshKey]);

  const stopAll = useCallback(() => {
    stopRef.current?.();
    stopRef.current = null;
    if (pollRef.current !== null) {
      window.clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  useEffect(() => () => stopAll(), [stopAll]);

  const appendEvents = (incoming: AgentEvent[]) => {
    if (incoming.length === 0) return;
    setEvents((current) => {
      const seen = new Set(current.map((item) => item.id));
      return [...current, ...incoming.filter((item) => !seen.has(item.id))];
    });
  };

  const finish = useCallback(
    async (runId: number) => {
      if (finishedRef.current) return;
      finishedRef.current = true;
      stopAll();
      setStreaming(false);
      setPolling(false);
      try {
        const [currentRun, eventList] = await Promise.all([
          getRun(runId),
          listRunEvents(runId, lastIdRef.current),
        ]);
        setRun(currentRun);
        appendEvents(eventList.items);
        lastIdRef.current = eventList.next_after_id;
      } catch {
        // The conversation refresh below still reconciles persisted messages.
      }
      setRefreshKey((value) => value + 1);
      refreshConversations();
    },
    [refreshConversations, stopAll],
  );

  const startPolling = useCallback(
    (runId: number) => {
      setPolling(true);
      const tick = async () => {
        try {
          const current = await getRun(runId);
          setRun(current);
          const eventList = await listRunEvents(runId, lastIdRef.current);
          lastIdRef.current = eventList.next_after_id;
          appendEvents(eventList.items);
          if (current.status !== "RUNNING") {
            finish(runId);
          }
        } catch {
          // Keep the interval; transient errors are retried.
        }
      };
      void tick();
      pollRef.current = window.setInterval(tick, 1800);
    },
    [finish],
  );

  const beginStream = useCallback(
    (runId: number, afterId: number) => {
      stopAll();
      finishedRef.current = false;
      lastIdRef.current = afterId;
      setStreaming(true);
      setPolling(false);

      const connect = (retried: boolean) => {
        stopRef.current = streamRun(runId, lastIdRef.current, {
          onEvent: (name, data, id) => {
            if (id !== null) lastIdRef.current = id;
            if (name === "agent.event" && data) {
              appendEvents([data as AgentEvent]);
            }
          },
          onDone: () => void finish(runId),
          onError: () => {
            if (!retried) {
              connect(true);
            } else {
              startPolling(runId);
            }
          },
        });
      };
      connect(false);
    },
    [finish, startPolling, stopAll],
  );

  const send = async (event: FormEvent) => {
    event.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    setSending(true);
    setError(null);
    setLastMessage(text);
    try {
      const response = await sendChatMessage({
        message: text,
        conversation_id: activeId ?? undefined,
        idempotency_key: crypto.randomUUID(),
      });
      setInput("");
      const accepted = response as AgentTurnAccepted;
      if (activeRef.current !== accepted.conversation_id) {
        setActiveId(accepted.conversation_id);
      }
      setRefreshKey((value) => value + 1);
      await refreshConversations();
      if (accepted.status === "RUNNING") {
        setEvents([]);
        beginStream(accepted.run_id, 0);
      } else {
        setRefreshKey((value) => value + 1);
        notify("Request completed", { tone: "success" });
      }
    } catch (caught) {
      const message = errorMessage(caught);
      setError(message);
      notify("Message failed", { tone: "error", description: message });
    } finally {
      setSending(false);
    }
  };

  const startNew = () => {
    stopAll();
    setActiveId(null);
    setInput("");
    setError(null);
    setDetail(null);
    setMessages(null);
    setEvents([]);
    setRun(null);
  };

  const pendingApproval = detail?.pending_approval ?? null;
  const runStatus = run?.status ?? null;

  return (
    <div className="space-y-4">
      <PageHeader
        eyebrow="AI operations"
        title="AI assistant"
        description="Ask AVENIQ to prepare orders, read Khata, inspect stock or build reports. Money- and stock-moving actions wait for owner approval."
        actions={
          <Button variant="secondary" onClick={startNew}>
            <MessageSquarePlus className="size-4" aria-hidden /> New conversation
          </Button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[268px_1fr]">
        <aside className="rounded-[14px] border border-line bg-surface shadow-card">
          <div className="flex items-center justify-between border-b border-line/85 px-4 py-3">
            <p className="text-[12px] font-medium text-muted">Conversations</p>
            <span className="font-display text-[11px] font-medium text-muted/70 tabular">
              {conversations.length}
            </span>
          </div>
          <div className="max-h-56 overflow-y-auto p-2 lg:max-h-[62vh]">
            {conversations.length === 0 && (
              <p className="px-2 py-4 text-[12px] text-muted">No conversations yet.</p>
            )}
            {conversations.map((conversation) => (
              <button
                key={conversation.conversation_id}
                type="button"
                onClick={() => {
                  stopAll();
                  setActiveId(conversation.conversation_id);
                }}
                className={`relative mb-1 w-full rounded-[9px] px-3 py-2 text-left transition-colors ${
                  activeId === conversation.conversation_id
                    ? "bg-accent-soft/80 text-accent-strong"
                    : "text-ink hover:bg-panel"
                }`}
              >
                {activeId === conversation.conversation_id && (
                  <span
                    className="absolute inset-y-2 left-0 w-[2px] rounded-r-full bg-accent"
                    aria-hidden
                  />
                )}
                <p className="truncate text-[12.5px] font-medium">{conversation.title}</p>
                <p className={`mt-0.5 truncate text-[10.5px] ${activeId === conversation.conversation_id ? "text-accent-strong/65" : "text-muted"}`}>
                  {conversation.message_count} messages
                </p>
              </button>
            ))}
          </div>
        </aside>

        <section className="flex min-h-[65vh] flex-col overflow-hidden rounded-[14px] border border-line bg-surface shadow-card">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line/85 px-4 py-2.5">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex size-7 shrink-0 items-center justify-center rounded-[7px] bg-accent-soft text-accent-strong ring-1 ring-inset ring-accent/15">
                <Sparkles className="size-[14px]" aria-hidden />
              </span>
              <span className="truncate font-display text-[13px] font-semibold text-ink">
                {detail?.title ?? "New conversation"}
              </span>
            </div>
            <div className="flex items-center gap-2">
              {runStatus === "RUNNING" && (
                <Badge tone="accent">
                  <span className="size-1.5 animate-pulse rounded-full bg-accent" aria-hidden />
                  {streaming ? "Streaming" : polling ? "Polling" : "Running"}
                </Badge>
              )}
              {runStatus === "WAITING_APPROVAL" && <Badge tone="warning">Awaiting approval</Badge>}
              {runStatus === "COMPLETED" && <Badge tone="positive">Completed</Badge>}
              {runStatus === "FAILED" && <Badge tone="danger">Failed</Badge>}
            </div>
          </div>

          <div className="flex-1 space-y-3.5 overflow-y-auto px-4 py-5">
            {loading && !messages && <PageSpinner label="Loading conversation…" />}
            {!loading && messages && messages.items.length === 0 && (
              <>
                <EmptyState
                  icon={Sparkles}
                  title="Start an operations conversation"
                  description="Try “Which products are low on stock?”, “What is Usman Tariq's balance?” or “Prepare a payment of 500 for Usman Tariq”."
                />
                <div className="mx-auto flex max-w-md flex-wrap justify-center gap-1.5">
                  {[
                    "Which products are low on stock?",
                    "What is today's sales total?",
                    "Show recent unpaid orders",
                  ].map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => setInput(suggestion)}
                      className="rounded-full border border-line bg-panel/60 px-3 py-1 text-[11.5px] text-muted transition-colors hover:border-accent/35 hover:text-ink"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </>
            )}
            {messages?.items.map((message) => (
              <div
                key={message.id}
                className={`flex ${message.sender === "USER" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[86%] rounded-[13px] px-3.5 py-2.5 text-[13px] leading-6 ${
                    message.sender === "USER"
                      ? "rounded-br-[4px] bg-accent text-white shadow-[0_8px_18px_-14px_rgb(8_82_73/0.9)]"
                      : "rounded-bl-[4px] border border-line bg-panel/80 text-ink"
                  }`}
                >
                  {message.sender !== "USER" && (
                    <p className="mb-1 text-[10.5px] font-semibold text-accent">AVENIQ</p>
                  )}
                  <p className="whitespace-pre-wrap">{message.content}</p>
                  <p
                    className={`mt-1 text-[10px] tabular ${
                      message.sender === "USER" ? "text-white/65" : "text-muted/80"
                    }`}
                  >
                    {formatTime(message.created_at)}
                  </p>
                </div>
              </div>
            ))}
            {(streaming || polling) && (
              <div className="flex items-center gap-2 text-xs text-muted">
                <span className="size-1.5 animate-pulse rounded-full bg-accent" aria-hidden />
                AVENIQ is working…
              </div>
            )}
          </div>

          {events.length > 0 && (
            <details className="border-t border-line bg-panel/50 px-4 py-2.5" open={streaming}>
              <summary className="cursor-pointer text-[11.5px] font-medium text-muted hover:text-ink">
                Agent activity · {events.length} events
              </summary>
              <ol className="mt-2 max-h-36 space-y-1.5 overflow-y-auto">
                {events.map((item) => (
                  <li key={item.id} className="flex items-start gap-2 text-[11px] text-muted">
                    <CheckCircle2 className="mt-0.5 size-3 shrink-0 text-positive" aria-hidden />
                    <span className="font-medium text-ink">{item.agent_name}</span>
                    <span>{item.event_type.replaceAll("_", " ").toLowerCase()}</span>
                    {item.tool_name && <span className="font-mono">· {item.tool_name}</span>}
                    {item.summary && <span>· {item.summary}</span>}
                  </li>
                ))}
              </ol>
            </details>
          )}

          {runStatus === "WAITING_APPROVAL" && (
            <div className="border-t border-line bg-warning-soft px-4 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-warning">
                <span className="inline-flex items-center gap-1.5 font-medium">
                  <ShieldCheck className="size-4" aria-hidden />
                  This action needs owner approval. Nothing has been executed yet.
                </span>
                <Link
                  to="/approvals"
                  className="inline-flex items-center gap-1 font-semibold hover:underline"
                >
                  Open approvals <ArrowRight className="size-3" aria-hidden />
                </Link>
              </div>
            </div>
          )}

          {polling && (
            <div className="border-t border-line px-4 py-2 text-[11px] text-muted">
              <WifiOff className="mr-1 inline size-3" aria-hidden />
              Live stream unavailable — polling the run status instead.
            </div>
          )}

          <div className="border-t border-line bg-panel/30 p-3">
            {error && (
              <div className="mb-2">
                <InlineAlert tone="danger">{error}</InlineAlert>
                <Button
                  variant="secondary"
                  size="sm"
                  className="mt-2"
                  onClick={() => {
                    setInput(lastMessage);
                    setError(null);
                  }}
                  disabled={!lastMessage}
                >
                  Restore last message
                </Button>
              </div>
            )}
            <form onSubmit={send} className="flex items-end gap-2">
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void send(event);
                  }
                }}
                rows={2}
                maxLength={2000}
                placeholder="Ask AVENIQ about orders, credit, stock or reports…"
                className="min-h-[46px] flex-1 resize-none rounded-[10px] border border-line-strong bg-surface px-3 py-2.5 text-[13px] text-ink shadow-[0_1px_1px_rgb(22_33_29/0.03)] placeholder:text-muted/60 transition-[border-color,box-shadow] focus:border-accent focus:outline-none focus:ring-[3px] focus:ring-accent/12"
                aria-label="Message AVENIQ"
              />
              <Button type="submit" className="h-[46px]" loading={sending} disabled={!input.trim()}>
                <Send className="size-4" aria-hidden /> Send
              </Button>
            </form>
            <p className="mt-2 text-[10.5px] text-muted/85">
              AVENIQ uses safe activity summaries only. Prompts, keys and internal reasoning are
              never shown.
            </p>
          </div>
        </section>
      </div>

      {pendingApproval && (
        <ErrorState
          title="Pending approval"
          message={`Approval #${pendingApproval.approval_id} is waiting for the owner. Review it in the approval center.`}
        />
      )}
    </div>
  );
}
