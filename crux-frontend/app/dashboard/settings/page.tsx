"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { FormError } from "@/components/auth/AuthShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Checkbox, Field, Input, Select } from "@/components/ui/Field";
import { ConfirmDialog } from "@/components/ui/Modal";
import { LoadingState } from "@/components/ui/States";
import { ME_QUERY_KEY, useCurrentUser, useLogout } from "@/hooks/useCurrentUser";
import { authApi, errorMessage, usersApi } from "@/lib/api";
import { toast } from "@/lib/store";
import { formatDate, titleCase } from "@/lib/utils";
import type { ProfileVisibility } from "@/types";

const VISIBILITY_HELP: Record<ProfileVisibility, string> = {
  public: "Anyone on CRUX can see your full profile.",
  connections: "Only people you have connected with can see your full profile.",
  private: "Your profile is hidden and you are excluded from the people directory.",
};

export default function SettingsPage() {
  const { user, isLoading } = useCurrentUser();
  const queryClient = useQueryClient();
  const router = useRouter();
  const logout = useLogout();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [deactivateOpen, setDeactivateOpen] = useState(false);

  const { data: authConfig } = useQuery({
    queryKey: ["auth-config"],
    queryFn: authApi.config,
  });

  const updatePrivacy = useMutation({
    mutationFn: (body: Record<string, unknown>) => usersApi.updateMe(body),
    onSuccess: (updated) => {
      queryClient.setQueryData(ME_QUERY_KEY, updated);
      toast.success("Settings saved");
    },
    onError: (error) => toast.error(errorMessage(error, "Could not save settings")),
  });

  const resendVerification = useMutation({
    mutationFn: authApi.resendVerification,
    onSuccess: () => toast.success("Verification email sent — check your inbox"),
    onError: (error) => toast.error(errorMessage(error, "Could not send the email")),
  });

  const changePassword = useMutation({
    mutationFn: () => authApi.changePassword(currentPassword, newPassword),
    onSuccess: () => {
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPasswordError(null);
      toast.success("Password changed");
    },
    onError: (error) => setPasswordError(errorMessage(error, "Could not change your password")),
  });

  const deactivate = useMutation({
    mutationFn: usersApi.deactivate,
    onSuccess: () => {
      toast.success("Your account has been deactivated");
      logout();
      router.push("/");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (isLoading || !user) return <LoadingState label="Loading settings…" />;

  function submitPassword(event: React.FormEvent) {
    event.preventDefault();
    setPasswordError(null);
    if (newPassword.length < 8) {
      setPasswordError("Your new password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("The two new passwords do not match.");
      return;
    }
    changePassword.mutate();
  }

  return (
    <div className="mx-auto max-w-3xl p-5 sm:p-7">
      <div className="mb-6">
        <h1 className="mb-1 font-display text-xl font-bold text-secondary">Settings</h1>
        <p className="text-sm text-secondary/55">
          Account, privacy and security. Profile content lives in{" "}
          <Link href="/dashboard/profile/settings" className="text-primary hover:underline">
            Profile settings
          </Link>
          .
        </p>
      </div>

      <div className="flex flex-col gap-4">
        {/* ACCOUNT */}
        <Card>
          <CardHeader><CardTitle>Account</CardTitle></CardHeader>
          <CardBody className="flex flex-col gap-3 text-sm">
            <Row label="Email">
              <span className="flex items-center gap-2">
                {user.email}
                {user.email_verified ? (
                  <Badge variant="success" size="xs">Verified</Badge>
                ) : (
                  <Badge variant="warning" size="xs">Unverified</Badge>
                )}
              </span>
            </Row>
            <Row label="Username">@{user.username}</Row>
            <Row label="Role">{titleCase(user.role)}</Row>
            <Row label="Member since">{formatDate(user.created_at)}</Row>

            {!user.email_verified && (
              <div className="mt-2 flex flex-wrap items-center gap-3 rounded-lg border border-warning/25 bg-warning-light px-3.5 py-3">
                <span className="min-w-0 flex-1 text-xs text-warning">
                  Verify your email to unlock team creation and reduce rate limits.
                  {!authConfig?.email_enabled &&
                    " (This server has no mail transport configured — the link is written to the API logs.)"}
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => resendVerification.mutate()}
                  loading={resendVerification.isPending}
                >
                  Resend link
                </Button>
              </div>
            )}
          </CardBody>
        </Card>

        {/* PRIVACY */}
        <Card>
          <CardHeader><CardTitle>Privacy</CardTitle></CardHeader>
          <CardBody>
            <Field
              label="Profile visibility"
              htmlFor="visibility"
              hint={VISIBILITY_HELP[user.profile_visibility]}
            >
              <Select
                id="visibility"
                value={user.profile_visibility}
                onChange={(event) =>
                  updatePrivacy.mutate({ profile_visibility: event.target.value })
                }
              >
                <option value="public">Public</option>
                <option value="connections">Connections only</option>
                <option value="private">Private</option>
              </Select>
            </Field>

            <div className="flex flex-col gap-3">
              <Checkbox
                label="Show my email on my profile"
                checked={user.show_email}
                onChange={(event) => updatePrivacy.mutate({ show_email: event.target.checked })}
              />
              <Checkbox
                label="Show my skills publicly"
                checked={user.show_skills}
                onChange={(event) => updatePrivacy.mutate({ show_skills: event.target.checked })}
              />
              <Checkbox
                label="Show my reputation publicly"
                checked={user.show_reputation}
                onChange={(event) =>
                  updatePrivacy.mutate({ show_reputation: event.target.checked })
                }
              />
              <Checkbox
                label="Include me in AI matching"
                description="Turn this off and you will not appear as a collaborator match for anyone."
                checked={user.allow_ai_matching}
                onChange={(event) =>
                  updatePrivacy.mutate({ allow_ai_matching: event.target.checked })
                }
              />
            </div>
          </CardBody>
        </Card>

        {/* PASSWORD */}
        <Card>
          <CardHeader><CardTitle>Password</CardTitle></CardHeader>
          <CardBody>
            {user.has_password ? (
              <form onSubmit={submitPassword}>
                <FormError message={passwordError} />
                <Field label="Current password" htmlFor="current_password">
                  <Input
                    id="current_password"
                    type="password"
                    autoComplete="current-password"
                    value={currentPassword}
                    onChange={(event) => setCurrentPassword(event.target.value)}
                    required
                  />
                </Field>
                <div className="grid gap-x-5 sm:grid-cols-2">
                  <Field label="New password" htmlFor="new_password">
                    <Input
                      id="new_password"
                      type="password"
                      autoComplete="new-password"
                      value={newPassword}
                      onChange={(event) => setNewPassword(event.target.value)}
                      required
                    />
                  </Field>
                  <Field
                    label="Confirm new password"
                    htmlFor="confirm_password"
                    error={
                      confirmPassword && confirmPassword !== newPassword
                        ? "Passwords do not match"
                        : undefined
                    }
                  >
                    <Input
                      id="confirm_password"
                      type="password"
                      autoComplete="new-password"
                      value={confirmPassword}
                      invalid={Boolean(confirmPassword) && confirmPassword !== newPassword}
                      onChange={(event) => setConfirmPassword(event.target.value)}
                      required
                    />
                  </Field>
                </div>
                <div className="flex justify-end">
                  <Button type="submit" loading={changePassword.isPending}>
                    Change password
                  </Button>
                </div>
              </form>
            ) : (
              <p className="text-sm text-secondary/55">
                You signed up with Google, so there is no password on this account. Use{" "}
                <Link href="/auth/forgot-password" className="text-primary hover:underline">
                  the reset flow
                </Link>{" "}
                to set one.
              </p>
            )}
          </CardBody>
        </Card>

        {/* DANGER ZONE */}
        <Card className="border-danger/20">
          <CardHeader>
            <CardTitle className="!text-danger">Danger zone</CardTitle>
          </CardHeader>
          <CardBody className="flex flex-wrap items-center gap-3">
            <div className="min-w-0 flex-1">
              <div className="text-sm font-semibold text-secondary">Deactivate account</div>
              <div className="text-xs text-secondary/55">
                Your account stops working and you disappear from matching. Problems, comments
                and project credits you contributed stay attributed to you.
              </div>
            </div>
            <Button variant="danger" size="sm" onClick={() => setDeactivateOpen(true)}>
              Deactivate
            </Button>
          </CardBody>
        </Card>
      </div>

      <ConfirmDialog
        open={deactivateOpen}
        onClose={() => setDeactivateOpen(false)}
        onConfirm={() => deactivate.mutate()}
        title="Deactivate your account?"
        description="You will be signed out immediately. Contact support if you want it back."
        confirmLabel="Deactivate my account"
        destructive
        loading={deactivate.isPending}
      />
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-wrap justify-between gap-4">
      <span className="text-secondary/50">{label}</span>
      <span className="text-right font-medium text-secondary">{children}</span>
    </div>
  );
}
