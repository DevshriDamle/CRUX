"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Avatar } from "@/components/ui/Avatar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { EmptyState, ListSkeleton, Pagination } from "@/components/ui/States";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { adminApi, errorMessage } from "@/lib/api";
import { toast } from "@/lib/store";
import { formatDate, timeAgo, titleCase } from "@/lib/utils";
import type { AdminUser, UserRole } from "@/types";

export default function AdminUsersPage() {
  const queryClient = useQueryClient();
  const { user: me } = useCurrentUser();
  const isSuperAdmin = me?.role === "admin";

  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [role, setRole] = useState("");
  const [suspended, setSuspended] = useState("");
  const [page, setPage] = useState(1);

  const [suspendTarget, setSuspendTarget] = useState<AdminUser | null>(null);
  const [reason, setReason] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(search);
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  const { data, isLoading } = useQuery({
    queryKey: ["admin", "users", debounced, role, suspended, page],
    queryFn: () =>
      adminApi.users({
        q: debounced || undefined,
        role: role || undefined,
        suspended: suspended === "" ? undefined : suspended === "true",
        page,
        page_size: 20,
      }),
    placeholderData: keepPreviousData,
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["admin", "users"] });

  const suspend = useMutation({
    mutationFn: () => adminApi.suspendUser(suspendTarget!.id, reason.trim()),
    onSuccess: () => {
      invalidate();
      toast.success("User suspended");
      setSuspendTarget(null);
      setReason("");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not suspend the user")),
  });

  const unsuspend = useMutation({
    mutationFn: (id: string) => adminApi.unsuspendUser(id),
    onSuccess: () => {
      invalidate();
      toast.success("User reinstated");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const changeRole = useMutation({
    mutationFn: ({ id, nextRole }: { id: string; nextRole: UserRole }) =>
      adminApi.changeRole(id, nextRole),
    onSuccess: () => {
      invalidate();
      toast.success("Role updated");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not change the role")),
  });

  const users = data?.items ?? [];

  return (
    <div>
      <div className="mb-5">
        <h2 className="mb-1 font-display text-lg font-bold text-secondary">Users</h2>
        <p className="text-sm text-secondary/55">
          {isSuperAdmin
            ? "Search, suspend and assign roles."
            : "Search and suspend. Only administrators can change roles."}
        </p>
      </div>

      <div className="mb-4 flex flex-wrap gap-2.5">
        <Input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search by name, username or email…"
          aria-label="Search users"
          className="max-w-xs"
        />
        <Select
          aria-label="Filter by role"
          value={role}
          onChange={(event) => {
            setRole(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-[140px]"
        >
          <option value="">All roles</option>
          <option value="user">User</option>
          <option value="moderator">Moderator</option>
          <option value="admin">Admin</option>
        </Select>
        <Select
          aria-label="Filter by status"
          value={suspended}
          onChange={(event) => {
            setSuspended(event.target.value);
            setPage(1);
          }}
          className="w-auto min-w-[150px]"
        >
          <option value="">Any status</option>
          <option value="false">Active</option>
          <option value="true">Suspended</option>
        </Select>
      </div>

      <Card>
        {isLoading && <ListSkeleton rows={5} />}

        {!isLoading && users.length === 0 && (
          <EmptyState icon="👤" title="No users match those filters" className="py-14" />
        )}

        {!isLoading &&
          users.map((person) => (
            <div
              key={person.id}
              className="flex flex-wrap items-center gap-3 border-b border-secondary/10 px-5 py-3.5 last:border-0"
            >
              <Avatar name={person.full_name} src={person.avatar_url} size="sm" />

              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    href={`/dashboard/people/${person.username}`}
                    className="truncate text-sm font-semibold text-secondary hover:text-primary"
                  >
                    {person.full_name}
                  </Link>
                  {person.role !== "user" && (
                    <Badge variant="purple" size="xs">{titleCase(person.role)}</Badge>
                  )}
                  {person.is_suspended && (
                    <Badge variant="danger" size="xs">Suspended</Badge>
                  )}
                  {!person.email_verified && (
                    <Badge variant="warning" size="xs">Unverified</Badge>
                  )}
                </div>
                <div className="truncate text-xs text-secondary/50">
                  {person.email} · joined {formatDate(person.created_at)}
                  {person.last_seen_at && ` · seen ${timeAgo(person.last_seen_at)}`}
                </div>
                {person.suspended_reason && (
                  <div className="mt-0.5 text-xs italic text-danger">
                    {person.suspended_reason}
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {isSuperAdmin && person.id !== me?.id && (
                  <Select
                    aria-label={`Role for ${person.full_name}`}
                    value={person.role}
                    onChange={(event) =>
                      changeRole.mutate({
                        id: person.id,
                        nextRole: event.target.value as UserRole,
                      })
                    }
                    className="w-auto py-1 text-xs"
                  >
                    <option value="user">User</option>
                    <option value="moderator">Moderator</option>
                    <option value="admin">Admin</option>
                  </Select>
                )}

                {person.is_suspended ? (
                  <Button
                    size="xs"
                    variant="outline"
                    onClick={() => unsuspend.mutate(person.id)}
                    disabled={unsuspend.isPending}
                  >
                    Reinstate
                  </Button>
                ) : (
                  person.id !== me?.id && (
                    <Button
                      size="xs"
                      variant="outline"
                      className="!border-danger/30 !text-danger"
                      onClick={() => {
                        setSuspendTarget(person);
                        setReason("");
                      }}
                    >
                      Suspend
                    </Button>
                  )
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
        open={Boolean(suspendTarget)}
        onClose={() => setSuspendTarget(null)}
        title={`Suspend ${suspendTarget?.full_name ?? ""}?`}
        description="They will be signed out and unable to sign back in until reinstated. The reason is shown to them."
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={() => setSuspendTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={() => suspend.mutate()}
              loading={suspend.isPending}
              disabled={reason.trim().length < 3}
            >
              Suspend
            </Button>
          </>
        }
      >
        <Field label="Reason" htmlFor="suspend_reason" required>
          <Textarea
            id="suspend_reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            rows={3}
            maxLength={500}
            placeholder="Repeated spam after a warning."
            autoFocus
          />
        </Field>
      </Modal>
    </div>
  );
}
