"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/Button";
import { Field, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { errorMessage, teamsApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { cn } from "@/lib/utils";

interface ReviewTeammateModalProps {
  open: boolean;
  onClose: () => void;
  teamSlug: string;
  teammate: { id: string; name: string } | null;
}

const RATING_LABELS = [
  "",
  "Did not work out",
  "Below expectations",
  "Solid contributor",
  "Great to work with",
  "Exceptional",
];

export function ReviewTeammateModal({
  open, onClose, teamSlug, teammate,
}: ReviewTeammateModalProps) {
  const queryClient = useQueryClient();
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = useMutation({
    mutationFn: () =>
      teamsApi.review(teamSlug, {
        reviewee_id: teammate!.id,
        rating,
        comment: comment.trim() || undefined,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reputation"] });
      toast.success(`Review submitted for ${teammate?.name}`);
      setComment("");
      setRating(5);
      setError(null);
      onClose();
    },
    onError: (err) => setError(errorMessage(err, "Could not submit the review")),
  });

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Review ${teammate?.name ?? "your teammate"}`}
      description="Peer reviews feed reputation. One review per teammate, per team."
      footer={
        <>
          <Button variant="outline" onClick={onClose} type="button">
            Cancel
          </Button>
          <Button onClick={() => submit.mutate()} loading={submit.isPending}>
            Submit review
          </Button>
        </>
      }
    >
      <FormError message={error} />

      <Field label="Rating" hint={RATING_LABELS[rating]}>
        <div className="flex gap-1.5">
          {[1, 2, 3, 4, 5].map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setRating(value)}
              aria-label={`${value} star${value > 1 ? "s" : ""}`}
              aria-pressed={rating === value}
              className={cn(
                "flex h-11 w-11 items-center justify-center rounded-lg border text-xl transition-colors",
                value <= rating
                  ? "border-warning bg-warning-light"
                  : "border-secondary/15 bg-white opacity-40 hover:opacity-70"
              )}
            >
              ⭐
            </button>
          ))}
        </div>
      </Field>

      <Field
        label="Comment"
        htmlFor="review_comment"
        hint="Optional — specifics are far more useful than praise."
      >
        <Textarea
          id="review_comment"
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          rows={4}
          maxLength={1000}
          placeholder="Shipped the sensor firmware ahead of schedule and documented it properly."
        />
      </Field>
    </Modal>
  );
}
