// Failure-ladder device `project-rules-injected` (skill://failure-ladder).
// Per-repository rules live under ~/.omp/agent/rules/projects/<repo>/, which omp does not auto-load, so they only
// applied when an agent chose to read them (2026-11-27: a session skipped them and used a repo QA tool instead of
// the browser skill they require). This appends the matching rules file to the system prompt of every prompt in a
// session whose git `origin` is listed, main sessions and subagents alike, worktrees included (they share origin).
// The origin -> file map is rules/projects/origins.local.txt (`<owner>/<repo> <path relative to rules/projects>`,
// `#` comments); `*.local.*` files are never captured to the public dotfile repo, so company origins stay local.
import { spawnSync } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";

const PROJECTS = path.join(path.dirname(import.meta.path), "..", "rules", "projects");
const MAP = path.join(PROJECTS, "origins.local.txt");
const MARKER = "<project-rules ";

const originByCwd = new Map<string, string | null>();

function originSlug(cwd: string): string | null {
  if (originByCwd.has(cwd)) return originByCwd.get(cwd)!;
  const r = spawnSync("git", ["-C", cwd, "config", "--get", "remote.origin.url"], { encoding: "utf8", timeout: 3000 });
  const url = r.status === 0 ? r.stdout.trim() : "";
  // git@host:owner/repo.git, https://host/owner/repo(.git), ssh://git@host/owner/repo
  const m = url.match(/[:/]([^/:]+)\/([^/]+?)(?:\.git)?\/?$/);
  const slug = m ? `${m[1]}/${m[2]}`.toLowerCase() : null;
  originByCwd.set(cwd, slug);
  return slug;
}

// Re-read on every prompt so edits to the map or the rules apply without restarting sessions.
function rulesFileFor(slug: string): string | null {
  let text: string;
  try {
    text = fs.readFileSync(MAP, "utf8");
  } catch {
    return null;
  }
  for (const line of text.split("\n")) {
    const [origin, rel] = line.replace(/#.*/, "").trim().split(/\s+/);
    if (origin && rel && origin.toLowerCase() === slug) return path.resolve(PROJECTS, rel);
  }
  return null;
}

type StartEvent = { systemPrompt?: string | string[] };
type Pi = { on(event: "before_agent_start", fn: (event: StartEvent, ctx: { cwd?: string }) => unknown): void };

export default function (pi: Pi) {
  pi.on("before_agent_start", (event, ctx) => {
    const slug = originSlug(ctx?.cwd ?? process.cwd());
    if (!slug) return;
    const file = rulesFileFor(slug);
    if (!file) return;
    let body: string;
    try {
      body = fs.readFileSync(file, "utf8").trim();
    } catch {
      return;
    }
    const base: string[] = typeof event.systemPrompt === "string" ? [event.systemPrompt] : [...(event.systemPrompt ?? [])];
    if (base.some((part) => typeof part === "string" && part.includes(MARKER))) return;
    base.push(
      `${MARKER}repo="${slug}" path="${file}">\n` +
        `Project rules for this repository, loaded automatically. MUST follow them for all work here; ` +
        `they override generic defaults where they are more specific.\n\n${body}\n</project-rules>`,
    );
    return { systemPrompt: base };
  });
}
