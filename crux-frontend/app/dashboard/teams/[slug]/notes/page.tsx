"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { ConfirmDialog } from "@/components/ui/Modal";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { useNotes } from "@/hooks/useTeam";
import { cn, timeAgo, truncate } from "@/lib/utils";

export default function NotesPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;

  const { notes, createNote, updateNote, deleteNote } = useNotes(slug);
  const noteList = notes.data ?? [];

  const [activeId, setActiveId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const active = noteList.find((note) => note.id === activeId) ?? noteList[0] ?? null;

  // Load the selected note into the editor without clobbering in-progress edits.
  useEffect(() => {
    if (!active) {
      setTitle("");
      setContent("");
      return;
    }
    setTitle(active.title);
    setContent(active.content ?? "");
  }, [active?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  function handleNewNote() {
    createNote.mutate(
      { title: "Untitled", content: "" },
      { onSuccess: (note) => setActiveId(note.id) }
    );
  }

  function saveTitle() {
    if (active && title.trim() && title !== active.title) {
      updateNote.mutate({ noteId: active.id, data: { title: title.trim() } });
    }
  }

  function saveContent() {
    if (active && content !== (active.content ?? "")) {
      updateNote.mutate({ noteId: active.id, data: { content } });
    }
  }

  if (notes.isLoading) return <LoadingState label="Loading notes…" />;

  return (
    <div className="flex h-full overflow-hidden">
      {/* NOTE LIST */}
      <div className="flex w-[220px] flex-shrink-0 flex-col border-r border-secondary/10 bg-white">
        <div className="flex items-center gap-2 border-b border-secondary/10 px-3.5 py-3">
          <span className="flex-1 text-xs font-bold text-secondary">Notes</span>
          <button
            onClick={handleNewNote}
            aria-label="New note"
            className="text-lg leading-none text-primary transition-opacity hover:opacity-70"
          >
            +
          </button>
        </div>

        <div className="flex-1 overflow-y-auto scrollbar-thin">
          {noteList.map((note) => (
            <button
              key={note.id}
              onClick={() => setActiveId(note.id)}
              className={cn(
                "w-full border-b border-secondary/10 px-3.5 py-2.5 text-left transition-colors",
                active?.id === note.id ? "bg-primary-light" : "hover:bg-background"
              )}
            >
              <div
                className={cn(
                  "mb-0.5 truncate text-sm font-semibold",
                  active?.id === note.id ? "text-primary" : "text-secondary"
                )}
              >
                {note.is_pinned && "📌 "}
                {note.title || "Untitled"}
              </div>
              <div className="truncate text-[11px] text-secondary/40">
                {truncate(note.content, 40) || "No content"}
              </div>
              <div className="mt-0.5 text-[10px] text-secondary/30">
                {timeAgo(note.updated_at ?? note.created_at)}
                {note.author && ` · ${note.author.full_name.split(" ")[0]}`}
              </div>
            </button>
          ))}

          {noteList.length === 0 && (
            <div className="px-3.5 py-8 text-center text-xs text-secondary/40">
              No notes yet
            </div>
          )}
        </div>
      </div>

      {/* EDITOR */}
      {active ? (
        <div className="flex flex-1 flex-col overflow-hidden">
          <div className="flex flex-shrink-0 items-center gap-2.5 border-b border-secondary/10 px-5 py-2.5">
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              onBlur={saveTitle}
              aria-label="Note title"
              maxLength={200}
              className="flex-1 bg-transparent font-display text-xl font-bold text-secondary outline-none"
            />
            <Button
              variant="ghost"
              size="xs"
              onClick={() =>
                updateNote.mutate({
                  noteId: active.id,
                  data: { is_pinned: !active.is_pinned },
                })
              }
            >
              {active.is_pinned ? "📌 Pinned" : "📌 Pin"}
            </Button>
            <Button
              variant="ghost"
              size="xs"
              className="!text-danger"
              onClick={() => setConfirmDelete(true)}
            >
              Delete
            </Button>
          </div>

          <div className="flex-1 overflow-y-auto px-7 py-5">
            <textarea
              value={content}
              onChange={(event) => setContent(event.target.value)}
              onBlur={saveContent}
              placeholder="Start writing… notes are shared with the whole team."
              aria-label="Note content"
              className="h-full w-full max-w-2xl resize-none bg-transparent text-sm leading-7 text-secondary outline-none"
            />
          </div>

          <div className="flex-shrink-0 border-t border-secondary/10 px-7 py-2 text-xs text-secondary/35">
            {updateNote.isPending ? "Saving…" : "Changes save when you click away"}
          </div>
        </div>
      ) : (
        <div className="flex flex-1 items-center justify-center">
          <EmptyState
            icon="📝"
            title="No notes yet"
            description="Shared notes are where the team's thinking lives between meetings."
            action={{ label: "Create the first note", onClick: handleNewNote }}
          />
        </div>
      )}

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        onConfirm={() => {
          if (active) deleteNote.mutate(active.id);
          setActiveId(null);
          setConfirmDelete(false);
        }}
        title="Delete this note?"
        description="This cannot be undone."
        confirmLabel="Delete"
        destructive
      />
    </div>
  );
}
