"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Field, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { errorMessage, moderationApi } from "@/lib/api";
import { toast } from "@/lib/store";
import type { ReportReason, ReportTargetType } from "@/types";

const REASONS: { value: ReportReason; label: string }[] = [
  { value: "spam", label: "Spam or advertising" },
  { value: "harassment", label: "Harassment or abuse" },
  { value: "off_topic", label: "Off topic for CRUX" },
  { value: "misinformation", label: "Misleading or false" },
  { value: "inappropriate", label: "Inappropriate content" },
  { value: "other", label: "Something else" },
];

interface ReportButtonProps {
  targetType: ReportTargetType;
  targetId: string;
  /** Render as a plain text link instead of a button. */
  asLink?: boolean;
  label?: string;
}

export function ReportButton({
  targetType, targetId, asLink, label = "Report",
}: ReportButtonProps) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<ReportReason>("spam");
  const [details, setDetails] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = useMutation({
    mutationFn: () =>
      moderationApi.report({
        target_type: targetType,
        target_id: targetId,
        reason,
        details: details.trim() || undefined,
      }),
    onSuccess: () => {
      setOpen(false);
      setDetails("");
      toast.success("Report submitted — a moderator will review it");
    },
    onError: (err) => setError(errorMessage(err, "Could not submit the report")),
  });

  return (
    <>
      {asLink ? (
        <button
          onClick={() => setOpen(true)}
          className="text-xs text-secondary/40 transition-colors hover:text-danger"
        >
          {label}
        </button>
      ) : (
        <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
          ⚑ {label}
        </Button>
      )}

      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Report this content"
        description="Reports go to the moderation queue. Nobody is told who filed them."
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => submit.mutate()} loading={submit.isPending}>
              Submit report
            </Button>
          </>
        }
      >
        <FormError message={error} />

        <Field label="Reason" htmlFor="report_reason">
          <Select
            id="report_reason"
            value={reason}
            onChange={(event) => setReason(event.target.value as ReportReason)}
          >
            {REASONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>

        <Field label="Details" htmlFor="report_details" hint="Optional context for the moderator.">
          <Textarea
            id="report_details"
            value={details}
            onChange={(event) => setDetails(event.target.value)}
            rows={3}
            maxLength={1000}
            placeholder="What is wrong with this?"
          />
        </Field>
      </Modal>
    </>
  );
}
