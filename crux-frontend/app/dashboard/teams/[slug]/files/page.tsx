"use client";

import { useParams } from "next/navigation";
import { useRef, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { EmptyState, LoadingState } from "@/components/ui/States";
import { useTeamFiles } from "@/hooks/useTeam";
import { cn, formatBytes, resolveMediaUrl, timeAgo } from "@/lib/utils";

function fileIcon(name: string, mimeType: string): string {
  if (mimeType.startsWith("image/")) return "🖼️";
  if (mimeType === "application/pdf") return "📄";
  if (mimeType.includes("zip")) return "📦";
  if (mimeType.includes("spreadsheet") || mimeType === "text/csv") return "📈";
  if (mimeType.includes("wordprocessing")) return "📋";
  if (mimeType.includes("presentation")) return "📊";
  if (mimeType.startsWith("text/") || mimeType === "application/json") return "📃";
  const extension = name.split(".").pop()?.toLowerCase() ?? "";
  if (["py", "js", "ts", "tsx", "rs", "go"].includes(extension)) return "🧾";
  return "📁";
}

export default function FilesPage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug;
  const inputRef = useRef<HTMLInputElement>(null);

  const { files, upload } = useTeamFiles(slug);
  const [search, setSearch] = useState("");
  const [dragging, setDragging] = useState(false);

  const fileList = (files.data ?? []).filter((file) =>
    file.file_name.toLowerCase().includes(search.trim().toLowerCase())
  );

  function handleFiles(selected: FileList | null) {
    if (!selected?.length) return;
    // Upload sequentially so a partial failure is obvious in the toasts.
    Array.from(selected).forEach((file) => upload.mutate(file));
  }

  if (files.isLoading) return <LoadingState label="Loading files…" />;

  return (
    <div
      className="h-full overflow-y-auto p-5"
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        handleFiles(event.dataTransfer.files);
      }}
    >
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <Input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search files…"
          aria-label="Search files"
          className="max-w-[280px]"
        />
        <Button onClick={() => inputRef.current?.click()} loading={upload.isPending}>
          + Upload file
        </Button>
        <input
          ref={inputRef}
          type="file"
          multiple
          className="hidden"
          onChange={(event) => {
            handleFiles(event.target.files);
            event.target.value = "";
          }}
        />
        <span className="text-xs text-secondary/40">
          Up to 25MB · images, PDFs, documents, archives
        </span>
      </div>

      {dragging && (
        <div className="mb-5 rounded-xl border-2 border-dashed border-primary bg-primary-light/50 py-10 text-center text-sm font-semibold text-primary">
          Drop files to upload
        </div>
      )}

      {fileList.length === 0 ? (
        <EmptyState
          icon="📁"
          title={search ? "No files match that search" : "No files yet"}
          description={
            search
              ? "Try a different filename."
              : "Drop a file anywhere on this page, or use the upload button."
          }
          action={
            search ? undefined : { label: "Upload a file", onClick: () => inputRef.current?.click() }
          }
        />
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
          {fileList.map((file) => (
            <a
              key={file.id}
              href={resolveMediaUrl(file.url) ?? "#"}
              target="_blank"
              rel="noreferrer noopener"
              className={cn(
                "flex flex-col rounded-xl border border-secondary/10 bg-white p-4 text-center transition-all",
                "hover:-translate-y-0.5 hover:border-primary hover:shadow-sm"
              )}
            >
              <div className="mb-2.5 text-3xl">{fileIcon(file.file_name, file.mime_type)}</div>
              <div className="mb-1 break-words text-xs font-semibold text-secondary line-clamp-2">
                {file.file_name}
              </div>
              <div className="text-[11px] text-secondary/40">{formatBytes(file.size_bytes)}</div>
              {file.uploader && (
                <div className="mt-2.5 flex items-center justify-center gap-1.5 border-t border-secondary/10 pt-2.5 text-[10px] text-secondary/35">
                  <Avatar
                    name={file.uploader.full_name}
                    src={file.uploader.avatar_url}
                    size="xs"
                  />
                  <span className="truncate">{timeAgo(file.created_at)}</span>
                </div>
              )}
            </a>
          ))}

          <button
            onClick={() => inputRef.current?.click()}
            className="flex min-h-[120px] flex-col items-center justify-center rounded-xl border-2 border-dashed border-secondary/15 transition-colors hover:border-primary hover:bg-primary-light/30"
          >
            <div className="mb-1.5 text-2xl">+</div>
            <div className="text-xs font-semibold text-secondary/55">Upload file</div>
          </button>
        </div>
      )}
    </div>
  );
}
