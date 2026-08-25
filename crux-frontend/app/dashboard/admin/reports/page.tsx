"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody } from "@/components/ui/Card";
import { Checkbox, Field, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ListSkeleton, Pagination } from "@/components/ui/States";
import { adminApi, errorMessage } from "@/lib/api";
import { toast } from "@/lib/store";
import { timeAgo, titleCase } from "@/lib/utils";
import type { Report, ReportStatus } from "@/types";

const STATUS_VARIANT: Record<ReportStatus, BadgeVariant> = {
  open: "danger",
  reviewing: "warning",
  actioned: "success",
  dismissed: "neutral",
};

export default function AdminReportsPage() {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<string>("open");
  const [page, setPage] = useState(1);
  const [active, setActive] = useState<Report | null>(null);
  const [decision, setDecision] = useState<ReportStatus>("actioned");
  const [resolution, setResolution] = useState("");
  const [unpublish, setUnpublish] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["admin", "reports", status, page],
    queryFn: () =>
      adminApi.reports({ status: status || undefined, page, page_size: 20 }),
    placeholderData: keepPreviousData,
  });

  const resolve = useMutation({
    mutationFn: () =>
      adminApi.resolveReport(active!.id, {
        status: decision,
        resolution: resolution.trim() || undefined,
        unpublish_target: unpublish,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin"] });
      toast.success("Report resolved");
      setActive(null);
      setResolution("");
      setUnpublish(false);
    },
    onError: (error) => toast.error(errorMessage(error, "Could not resolve the report")),
  });

  const reports = data?.items ?? [];

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="mb-1 font-display text-lg font-bold text-secondary">
            Moderation queue
          </h2>
          <p className="text-sm text-secondary/55">
            Open reports first, then oldest first — nothing gets forgotten.
          </p>
        </div>
        <Select
          aria-label="Filter by status"
          value={status}
          onChange={(event) => {
            setStatus(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-[150px] py-1.5 text-xs"
        >
          <option value="">All reports</option>
          <option value="open">Open</option>
          <option value="reviewing">Reviewing</option>
          <option value="actioned">Actioned</option>
          <option value="dismissed">Dismissed</option>
        </Select>
      </div>

      <Card>
        {isLoading && <ListSkeleton rows={4} />}

        {!isLoading && reports.length === 0 && (
          <EmptyState
            icon="🛡️"
            title="Nothing in the queue"
            description={
              status === "open"
                ? "No open reports. Good sign."
                : "No reports match this filter."
            }
            className="py-14"
          />
        )}

        {!isLoading &&
          reports.map((report) => (
            <div
              key={report.id}
              className="border-b border-secondary/10 px-5 py-4 last:border-0"
            >
              <div className="mb-2 flex flex-wrap items-center gap-2">
                <Badge variant={STATUS_VARIANT[report.status]} size="xs">
                  {titleCase(report.status)}
                </Badge>
                <Badge variant="neutral" size="xs">{titleCase(report.target_type)}</Badge>
                <Badge variant="warning" size="xs">{titleCase(report.reason)}</Badge>
                <span className="text-xs text-secondary/40">
                  {timeAgo(report.created_at)}
                </span>
              </div>

              {report.target_preview && (
                <div className="mb-2 rounded-lg border border-secondary/10 bg-background px-3 py-2">
                  {report.target_preview.deleted ? (
                    <span className="text-xs italic text-secondary/40">
                      The reported content no longer exists.
                    </span>
                  ) : (
                    <>
                      {typeof report.target_preview.title === "string" && (
                        <div className="mb-0.5 text-sm font-semibold text-secondary">
                          {report.target_preview.title}
                        </div>
                      )}
                      {typeof report.target_preview.username === "string" && (
                        <div className="mb-0.5 text-sm font-semibold text-secondary">
                          {String(report.target_preview.full_name)} (@
                          {String(report.target_preview.username)})
                        </div>
                      )}
                      {typeof report.target_preview.excerpt === "string" && (
                        <p className="text-xs leading-relaxed text-secondary/60">
                          {report.target_preview.excerpt}
                        </p>
                      )}
                      {typeof report.target_preview.bio === "string" && (
                        <p className="text-xs leading-relaxed text-secondary/60">
                          {report.target_preview.bio}
                        </p>
                      )}
                    </>
                  )}
                </div>
              )}

              {report.details && (
                <p className="mb-2 text-xs italic text-secondary/60">
                  Reporter said: “{report.details}”
                </p>
              )}

              <div className="flex flex-wrap items-center gap-3">
                {report.reporter && (
                  <span className="flex items-center gap-1.5 text-xs text-secondary/45">
                    <Avatar
                      name={report.reporter.full_name}
                      src={report.reporter.avatar_url}
                      size="xs"
                    />
                    {report.reporter.full_name}
                  </span>
                )}

                {report.status === "actioned" || report.status === "dismissed" ? (
                  <span className="text-xs text-secondary/45">
                    Resolved by {report.reviewer?.full_name ?? "a moderator"}
                    {report.resolution && ` — ${report.resolution}`}
                  </span>
                ) : (
                  <Button
                    size="xs"
                    className="ml-auto"
                    onClick={() => {
                      setActive(report);
                      setDecision("actioned");
                      setResolution("");
                      setUnpublish(false);
                    }}
                  >
                    Review
                  </Button>
                )}
              </div>
            </div>
          ))}
      </Card>

      {data && (
        <Pagination
          page={data.page}
          pageSize={data.page_size}
          total={data.total}
          onChange={setPage}
        />
      )}

      <Modal
        open={Boolean(active)}
        onClose={() => setActive(null)}
        title="Resolve this report"
        description={
          active
            ? `${titleCase(active.target_type)} reported for ${titleCase(active.reason)}.`
            : undefined
        }
        footer={
          <>
            <Button variant="outline" onClick={() => setActive(null)}>
              Cancel
            </Button>
            <Button onClick={() => resolve.mutate()} loading={resolve.isPending}>
              Resolve
            </Button>
          </>
        }
      >
        <Field label="Decision" htmlFor="decision">
          <Select
            id="decision"
            value={decision}
            onChange={(event) => setDecision(event.target.value as ReportStatus)}
          >
            <option value="actioned">Actioned — the report was valid</option>
            <option value="dismissed">Dismissed — no action needed</option>
            <option value="reviewing">Still reviewing</option>
          </Select>
        </Field>

        <Field
          label="Resolution note"
          htmlFor="resolution"
          hint="Sent to the reporter as a notification."
        >
          <Textarea
            id="resolution"
            value={resolution}
            onChange={(event) => setResolution(event.target.value)}
            rows={3}
            maxLength={1000}
            placeholder="Removed the content and warned the author."
          />
        </Field>

        <Checkbox
          label="Also remove the reported content"
          description="Unpublishes a problem or showcase, hides a comment or message, locks a discussion."
          checked={unpublish}
          onChange={(event) => setUnpublish(event.target.checked)}
        />
      </Modal>
    </div>
  );
}
