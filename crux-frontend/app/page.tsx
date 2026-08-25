import Link from "next/link";

import { Logo } from "@/components/brand/Logo";
import { Button } from "@/components/ui/Button";
import { BASE_URL } from "@/lib/api";
import { formatCount } from "@/lib/utils";
import type { DomainWithCount, Problem, PublicStats, Showcase } from "@/types";

// Landing content is public and changes slowly, so render it on the server and
// revalidate periodically rather than shipping a client-side fetch waterfall.
export const revalidate = 300;

const STEPS = [
  {
    icon: "🔍",
    title: "Post or find a problem",
    description:
      "Start from something real — a crop disease, a diagnostic gap, a broken budget process. Problems are the primary object here, not profiles.",
  },
  {
    icon: "🤝",
    title: "Get matched with people",
    description:
      "Your skills, interests and mission statement are embedded and matched against every open problem and every other member.",
  },
  {
    icon: "⚡",
    title: "Form a team",
    description:
      "Request to join or invite people directly. Every team gets a workspace: task board, milestones, shared notes, files and chat.",
  },
  {
    icon: "🚀",
    title: "Ship and showcase it",
    description:
      "Publish the outcome with its impact metrics. Your reputation comes from what you shipped, not how often you posted.",
  },
];

async function fetchJson<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${BASE_URL}/api/v1${path}`, {
      next: { revalidate },
    });
    if (!response.ok) return null;
    return (await response.json()) as T;
  } catch {
    // The landing page must render even with the API down.
    return null;
  }
}

export default async function LandingPage() {
  const [stats, domains, featured, showcases] = await Promise.all([
    fetchJson<PublicStats>("/stats/public"),
    fetchJson<DomainWithCount[]>("/problems/domains"),
    fetchJson<{ items: Problem[] }>("/problems?page_size=3&sort=popular"),
    fetchJson<{ items: Showcase[] }>("/showcases?page_size=3&sort=popular"),
  ]);

  const headline = [
    { value: stats?.open_problems, label: "Open problems" },
    { value: stats?.collaborators, label: "Collaborators" },
    { value: stats?.teams_formed, label: "Teams formed" },
  ];

  const topDomains = (domains ?? []).slice(0, 8);
  const featuredProblems = featured?.items ?? [];
  const successStories = showcases?.items ?? [];

  return (
    <div>
      {/* NAV */}
      <nav className="fixed inset-x-0 top-0 z-50 flex h-16 items-center border-b border-secondary/10 bg-background/90 px-6 backdrop-blur-md sm:px-12">
        <div className="flex-1">
          <Logo href="/" />
        </div>
        <Link
          href="/auth/login"
          className="mr-2 px-3.5 py-1.5 text-sm font-medium text-secondary/60 transition-colors hover:text-secondary"
        >
          Sign in
        </Link>
        <Link href="/auth/register">
          <Button>Get started →</Button>
        </Link>
      </nav>

      {/* HERO */}
      <section className="mx-auto grid max-w-5xl items-center gap-12 px-6 pb-20 pt-32 sm:px-12 md:grid-cols-2 md:gap-20 md:pt-40">
        <div>
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary-light px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-primary">
            ✦ Problem-first collaboration
          </div>
          <h1 className="mb-5 font-display text-4xl font-bold leading-tight text-secondary sm:text-5xl">
            Find people who share your <span className="text-primary">mission</span>
          </h1>
          <p className="mb-9 max-w-md text-lg leading-relaxed text-secondary/60">
            CRUX connects students, researchers and builders around the problems they want to
            solve — not the content they want to post.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link href="/auth/register">
              <Button size="lg">Explore problems →</Button>
            </Link>
            <Link href="#how-it-works">
              <Button variant="outline" size="lg">
                See how it works
              </Button>
            </Link>
          </div>

          {stats && (
            <div className="mt-12 flex gap-9 border-t border-secondary/10 pt-9">
              {headline.map((item) => (
                <div key={item.label}>
                  <div className="font-display text-2xl font-bold text-secondary">
                    {formatCount(item.value ?? 0)}
                  </div>
                  <div className="mt-0.5 text-xs text-secondary/50">{item.label}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="hidden md:block">
          <div className="overflow-hidden rounded-xl border border-secondary/10 bg-white shadow-lg">
            <div className="flex items-center gap-2.5 border-b border-secondary/10 px-5 py-4">
              <span className="text-sm font-semibold">Featured problems</span>
              {featuredProblems.length > 0 && (
                <span className="rounded-full bg-primary-light px-2 py-0.5 text-xs font-semibold text-primary">
                  {featuredProblems.length} live
                </span>
              )}
            </div>
            {featuredProblems.length > 0 ? (
              featuredProblems.map((problem) => (
                <div
                  key={problem.id}
                  className="border-b border-secondary/10 px-5 py-4 last:border-0"
                >
                  <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-primary">
                    <span aria-hidden>{problem.domain?.icon ?? "🔍"}</span>
                    {problem.domain?.name ?? "General"}
                  </div>
                  <div className="mb-2 text-sm font-semibold leading-snug text-secondary line-clamp-2">
                    {problem.title}
                  </div>
                  <div className="flex items-center justify-between text-xs text-secondary/45">
                    <span>
                      👥 {problem.member_count} / {problem.expected_team_size ?? "—"} collaborators
                    </span>
                    <span>👁 {formatCount(problem.view_count)}</span>
                  </div>
                </div>
              ))
            ) : (
              <div className="px-5 py-10 text-center text-sm text-secondary/40">
                Problems posted by the community will appear here.
              </div>
            )}
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section id="how-it-works" className="bg-white px-6 py-20 sm:px-12">
        <div className="mx-auto max-w-5xl">
          <div className="mb-4 text-xs font-semibold uppercase tracking-wide text-primary">
            How CRUX works
          </div>
          <h2 className="mb-4 font-display text-3xl font-bold text-secondary sm:text-4xl">
            Problem → People → Team → Solution
          </h2>
          <p className="mb-14 max-w-lg text-secondary/60">
            Every collaboration starts with a real-world problem. CRUX helps you find the right
            people, form a team, and build something that matters.
          </p>
          <div className="grid gap-8 md:grid-cols-4 md:gap-6">
            {STEPS.map((step, index) => (
              <div key={step.title}>
                <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary-light text-2xl">
                  {step.icon}
                </div>
                <div className="mb-1 text-xs font-bold text-primary">STEP {index + 1}</div>
                <div className="mb-2 font-bold text-secondary">{step.title}</div>
                <div className="text-sm leading-relaxed text-secondary/55">
                  {step.description}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* DOMAINS */}
      {topDomains.length > 0 && (
        <section className="px-6 py-20 sm:px-12">
          <div className="mx-auto max-w-5xl">
            <div className="mb-4 text-xs font-semibold uppercase tracking-wide text-primary">
              Problem domains
            </div>
            <h2 className="mb-4 font-display text-3xl font-bold text-secondary sm:text-4xl">
              Every sector, every scale
            </h2>
            <p className="mb-12 max-w-lg text-secondary/60">
              From local community initiatives to global research challenges — pick a domain and
              dive in.
            </p>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {topDomains.map((domain) => (
                <Link
                  key={domain.id}
                  href={`/auth/register?domain=${domain.slug}`}
                  className="rounded-xl border border-secondary/10 bg-white p-5 transition-all hover:-translate-y-0.5 hover:border-primary hover:shadow-md"
                >
                  <div className="mb-2.5 text-2xl">{domain.icon ?? "🔍"}</div>
                  <div className="mb-1 text-sm font-semibold text-secondary">{domain.name}</div>
                  <div className="text-xs text-secondary/50">
                    {domain.problem_count === 1
                      ? "1 problem"
                      : `${domain.problem_count} problems`}
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* SUCCESS STORIES */}
      {successStories.length > 0 && (
        <section className="bg-white px-6 py-20 sm:px-12">
          <div className="mx-auto max-w-5xl">
            <div className="mb-4 text-xs font-semibold uppercase tracking-wide text-primary">
              Success stories
            </div>
            <h2 className="mb-12 font-display text-3xl font-bold text-secondary sm:text-4xl">
              Problems that became solutions
            </h2>
            <div className="grid gap-5 md:grid-cols-3">
              {successStories.map((showcase) => (
                <div
                  key={showcase.id}
                  className="flex flex-col overflow-hidden rounded-xl border border-secondary/10"
                >
                  <div className="h-1.5 bg-gradient-to-r from-primary to-accent" />
                  <div className="flex flex-1 flex-col p-5">
                    <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-primary">
                      {showcase.problem?.domain?.name ?? "Project"}
                    </div>
                    <h3 className="mb-2 font-display text-base font-bold leading-snug text-secondary">
                      {showcase.title}
                    </h3>
                    <p className="mb-4 flex-1 text-sm leading-relaxed text-secondary/55 line-clamp-3">
                      {showcase.description}
                    </p>
                    {showcase.impact_metrics && (
                      <div className="flex flex-wrap gap-3 border-t border-secondary/10 pt-3.5">
                        {Object.entries(showcase.impact_metrics)
                          .slice(0, 2)
                          .map(([key, value]) => (
                            <div key={key}>
                              <div className="font-display text-base font-bold text-primary">
                                {typeof value === "number" ? formatCount(value) : String(value)}
                              </div>
                              <div className="text-[11px] capitalize text-secondary/45">
                                {key.replace(/_/g, " ")}
                              </div>
                            </div>
                          ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* CTA */}
      <div className="bg-secondary px-6 py-20 text-center sm:px-12">
        <div className="mx-auto max-w-lg">
          <h2 className="mb-4 font-display text-3xl font-bold text-white sm:text-4xl">
            The problem won&apos;t solve itself.
          </h2>
          <p className="mb-9 text-white/65">
            Find your collaborators. Build your team. Make something real.
          </p>
          <Link href="/auth/register">
            <Button variant="accent" size="lg">
              Start with a problem →
            </Button>
          </Link>
        </div>
      </div>

      {/* FOOTER */}
      <footer className="border-t border-white/10 bg-secondary px-6 py-10 text-sm text-white/50 sm:px-12">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4">
          <div>
            <div className="font-display text-lg font-bold text-white">CRUX</div>
            <div className="text-xs text-white/40">Turning Problems into Teams</div>
          </div>
          <div className="flex gap-8 text-xs text-white/40">
            <Link href="/auth/login" className="hover:text-white/70">
              Sign in
            </Link>
            <Link href="/auth/register" className="hover:text-white/70">
              Create account
            </Link>
            <a href={`${BASE_URL}/docs`} className="hover:text-white/70">
              API docs
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
