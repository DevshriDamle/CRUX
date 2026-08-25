"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { LoadingState } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { useChannels, useMessages, useTeam } from "@/hooks/useTeam";
import { errorMessage, teamsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { cn, formatDate, formatTime } from "@/lib/utils";
import type { ChatMessage } from "@/types";

export default function ChatPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;
  const queryClient = useQueryClient();
  const { user } = useCurrentUser();

  const { data: team } = useTeam(slug);
  const { data: channels, isLoading: channelsLoading } = useChannels(slug);

  const [activeChannelId, setActiveChannelId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [newChannelOpen, setNewChannelOpen] = useState(false);
  const [channelName, setChannelName] = useState("");

  const channelList = channels ?? [];
  const activeChannel =
    channelList.find((channel) => channel.id === activeChannelId) ?? channelList[0];

  const { messages, sendMessage } = useMessages(activeChannel?.id);
  const scrollRef = useRef<HTMLDivElement>(null);

  const createChannel = useMutation({
    mutationFn: () => teamsApi.createChannel(slug as string, { name: channelName.trim() }),
    onSuccess: (channel) => {
      queryClient.invalidateQueries({ queryKey: ["channels", slug] });
      setActiveChannelId(channel.id);
      setChannelName("");
      setNewChannelOpen(false);
      toast.success(`#${channel.name} created`);
    },
    onError: (error) => toast.error(errorMessage(error, "Could not create the channel")),
  });

  // Stick to the bottom as new messages arrive.
  useEffect(() => {
    const element = scrollRef.current;
    if (element) element.scrollTo({ top: element.scrollHeight });
  }, [messages.data]);

  function handleSend(event?: React.FormEvent) {
    event?.preventDefault();
    const content = draft.trim();
    if (!content) return;
    sendMessage.mutate(content);
    setDraft("");
  }

  if (channelsLoading) return <LoadingState label="Loading chat…" />;

  const messageList = messages.data ?? [];

  return (
    <div className="flex h-full overflow-hidden">
      {/* CHANNELS */}
      <div className="flex w-[190px] flex-shrink-0 flex-col border-r border-secondary/10 bg-white">
        <div className="border-b border-secondary/10 px-3.5 py-3 text-xs font-bold text-secondary">
          {team?.name}
        </div>
        <div className="flex items-center px-3.5 pb-1 pt-2.5">
          <span className="flex-1 text-[10px] font-bold uppercase tracking-wide text-secondary/35">
            Channels
          </span>
          <button
            onClick={() => setNewChannelOpen(true)}
            aria-label="New channel"
            className="text-sm leading-none text-primary transition-opacity hover:opacity-70"
          >
            +
          </button>
        </div>

        <div className="flex-1 overflow-y-auto scrollbar-thin">
          {channelList.map((channel) => (
            <button
              key={channel.id}
              onClick={() => setActiveChannelId(channel.id)}
              className={cn(
                "flex w-full items-center gap-1.5 px-3.5 py-1.5 text-left text-sm transition-colors",
                activeChannel?.id === channel.id
                  ? "bg-primary-light font-semibold text-primary"
                  : "text-secondary/60 hover:bg-background"
              )}
            >
              <span className="opacity-50">#</span>
              <span className="truncate">{channel.name}</span>
            </button>
          ))}
        </div>
      </div>

      {/* MESSAGES */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <div className="flex flex-shrink-0 items-center gap-2.5 border-b border-secondary/10 px-5 py-3.5">
          <span className="flex items-center gap-1.5 text-sm font-bold text-secondary">
            <span className="opacity-40">#</span>
            {activeChannel?.name ?? "general"}
          </span>
          {activeChannel?.description && (
            <span className="min-w-0 flex-1 truncate text-xs text-secondary/50">
              {activeChannel.description}
            </span>
          )}
        </div>

        <div ref={scrollRef} className="flex-1 overflow-y-auto px-5 py-4 scrollbar-thin">
          {messages.isLoading && (
            <div className="py-10 text-center text-sm text-secondary/40">Loading messages…</div>
          )}

          {!messages.isLoading &&
            messageList.map((message, index) => {
              const previous = messageList[index - 1];
              const showDateDivider =
                !previous ||
                new Date(previous.created_at).toDateString() !==
                  new Date(message.created_at).toDateString();
              // Group consecutive messages from the same person.
              const grouped =
                previous &&
                !showDateDivider &&
                previous.sender?.id === message.sender?.id &&
                new Date(message.created_at).getTime() -
                  new Date(previous.created_at).getTime() <
                  5 * 60_000;

              return (
                <div key={message.id}>
                  {showDateDivider && (
                    <div className="my-4 flex items-center gap-3">
                      <span className="h-px flex-1 bg-secondary/10" />
                      <span className="text-[11px] font-semibold text-secondary/35">
                        {formatDate(message.created_at)}
                      </span>
                      <span className="h-px flex-1 bg-secondary/10" />
                    </div>
                  )}
                  <MessageRow
                    message={message}
                    grouped={Boolean(grouped)}
                    isSelf={message.sender?.id === user?.id}
                  />
                </div>
              );
            })}

          {!messages.isLoading && messageList.length === 0 && (
            <div className="py-10 text-center text-sm text-secondary/40">
              No messages yet — say hello.
            </div>
          )}
        </div>

        <div className="flex-shrink-0 border-t border-secondary/10 px-5 py-3">
          <form
            onSubmit={handleSend}
            className="overflow-hidden rounded-xl border border-secondary/15 focus-within:border-primary"
          >
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  handleSend();
                }
              }}
              rows={2}
              maxLength={4000}
              placeholder={`Message #${activeChannel?.name ?? "general"} — @mention a teammate to notify them`}
              aria-label="Message"
              className="w-full resize-none px-3.5 py-2.5 text-sm outline-none"
            />
            <div className="flex items-center gap-2 border-t border-secondary/10 px-3 py-1.5">
              <span className="flex-1 text-[11px] text-secondary/35">
                Enter to send · Shift+Enter for a new line
              </span>
              <Button
                type="submit"
                size="xs"
                disabled={!draft.trim()}
                loading={sendMessage.isPending}
              >
                Send
              </Button>
            </div>
          </form>
        </div>
      </div>

      <Modal
        open={newChannelOpen}
        onClose={() => setNewChannelOpen(false)}
        title="Create a channel"
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={() => setNewChannelOpen(false)}>
              Cancel
            </Button>
            <Button
              onClick={() => createChannel.mutate()}
              loading={createChannel.isPending}
              disabled={!channelName.trim()}
            >
              Create
            </Button>
          </>
        }
      >
        <Field
          label="Channel name"
          htmlFor="channel_name"
          hint="Lowercase letters, numbers and dashes."
        >
          <Input
            id="channel_name"
            value={channelName}
            onChange={(event) =>
              setChannelName(event.target.value.toLowerCase().replace(/[^a-z0-9-_]/g, ""))
            }
            placeholder="ml-model"
            autoFocus
          />
        </Field>
      </Modal>
    </div>
  );
}

function MessageRow({
  message, grouped, isSelf,
}: { message: ChatMessage; grouped: boolean; isSelf: boolean }) {
  if (grouped) {
    return (
      <div className="group flex gap-2.5 py-0.5 pl-[50px]">
        <span className="w-0 flex-shrink-0 text-[10px] text-secondary/0 group-hover:text-secondary/30">
          {formatTime(message.created_at)}
        </span>
        <div className="flex-1 text-sm leading-relaxed text-secondary">{message.content}</div>
      </div>
    );
  }

  return (
    <div className="mt-3 flex gap-2.5">
      <Avatar
        name={message.sender?.full_name ?? "?"}
        src={message.sender?.avatar_url}
        size="md"
      />
      <div className="min-w-0 flex-1">
        <div className="mb-0.5 flex items-baseline gap-2">
          <span className="text-sm font-bold text-secondary">
            {message.sender?.full_name ?? "Unknown"}
          </span>
          {isSelf && <span className="text-[10px] text-secondary/35">you</span>}
          <span className="text-[11px] text-secondary/35">
            {formatTime(message.created_at)}
          </span>
        </div>
        <div className="text-sm leading-relaxed text-secondary">{message.content}</div>
      </div>
    </div>
  );
}
