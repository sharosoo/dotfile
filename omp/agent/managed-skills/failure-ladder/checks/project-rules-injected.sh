#!/usr/bin/env bash
# Project rules must reach every session in a mapped repository without an agent choosing to read them (2026-11-27:
# a session skipped rules/projects/<repo>/workflow.md and used a repo QA tool its browser section forbids). The device
# is the omp extension extensions/project-rules.ts plus the map rules/projects/origins.local.txt. For every mapped
# origin this builds a temporary repository and a linked worktree with that origin, binds the extension found in the
# agent dir to a stub `pi`, and asserts the before_agent_start result carries the rules file's first heading; an
# unmapped origin must stay untouched. Then each omp binary loads the agent dir offline and fails on a load error.
# --negative runs the same assertion against a pristine agent dir holding the map and rules but not the extension,
# and must fail. No model is called and output never names a mapped origin.
set -euo pipefail
live=$HOME/.omp/agent
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
agent=$live
if [[ ${1:-} == --negative ]]; then
  agent=$tmp/agent
  mkdir -p "$agent/extensions" "$agent/rules"
  cp -r "$live/rules/projects" "$agent/rules/"
fi
map=$agent/rules/projects/origins.local.txt
[[ -r $map ]] || { echo "no rules/projects/origins.local.txt"; exit 1; }

n=0
while read -r origin rel; do
  [[ -n $origin && -n $rel ]] || continue
  n=$((n + 1))
  repo=$tmp/repo$n
  git init -q "$repo"
  git -C "$repo" -c user.name=probe -c user.email=probe@localhost commit -q --allow-empty -m probe
  git -C "$repo" remote add origin "git@github.com:$origin.git"
  git -C "$repo" worktree add -q "$tmp/wt$n" -b probe$n
  echo "$repo $tmp/wt$n $agent/rules/projects/$rel" >>"$tmp/cases"
done < <(sed -e 's/#.*//' "$map")
((n)) || { echo "origins.local.txt maps no repository"; exit 1; }
git init -q "$tmp/other"
git -C "$tmp/other" remote add origin "git@github.com:probe/unmapped.git"

cat >"$tmp/harness.ts" <<'EOF'
import * as fs from "node:fs";
const [ext, casesFile, other] = process.argv.slice(2);
if (!fs.existsSync(ext)) {
  console.log("no project-rules.ts in the agent dir's extensions/");
  process.exit(1);
}
const handlers: Function[] = [];
(await import(ext)).default({ on: (event: string, fn: Function) => event === "before_agent_start" && handlers.push(fn) });
const run = async (cwd: string) => {
  let sp: string[] = ["BASE"];
  for (const h of handlers) {
    const r = await h({ type: "before_agent_start", reason: "prompt", prompt: "x", systemPrompt: sp }, { cwd });
    if (r?.systemPrompt) sp = typeof r.systemPrompt === "string" ? [r.systemPrompt] : r.systemPrompt;
  }
  return sp.join("\n");
};
let checked = 0;
for (const line of fs.readFileSync(casesFile, "utf8").trim().split("\n")) {
  const [repo, wt, rules] = line.split(" ");
  const heading = fs.readFileSync(rules, "utf8").split("\n").find((l) => l.startsWith("#"));
  if (!heading) { console.log(`mapped rules file ${checked + 1} has no heading`); process.exit(1); }
  for (const [label, cwd] of [["checkout", repo], ["worktree", wt]]) {
    const sp = await run(cwd);
    if (!sp.startsWith("BASE") || !sp.includes(heading)) {
      console.log(`mapped repository ${checked + 1} ${label}: rules not injected into the system prompt`);
      process.exit(1);
    }
  }
  checked++;
}
if ((await run(other)) !== "BASE") { console.log("an unmapped repository got project rules"); process.exit(1); }
console.log(`rules injected for ${checked} mapped repositories (checkout and worktree), none for an unmapped one`);
EOF
summary=$(BUN_BE_BUN=1 omp run "$tmp/harness.ts" "$agent/extensions/project-rules.ts" "$tmp/cases" "$tmp/other" 2>"$tmp/harness.err") || {
  echo "${summary:-harness failed: $(tail -n1 "$tmp/harness.err")}"
  exit 1
}

bins=()
for b in ~/.local/bin/omp ~/.local/share/mise/installs/github-can1357-oh-my-pi/latest/omp; do
  [[ -x $b ]] && bins+=("$b")
done
((${#bins[@]})) || { echo "no omp binary found"; exit 1; }
for b in "${bins[@]}"; do
  (cd "$tmp/wt1" && unshare --user --net --map-current-user env PI_CODING_AGENT_DIR="$agent" \
    "$b" --mode rpc --no-ui --no-session </dev/null >/dev/null 2>"$tmp/load.err") || true
  if grep -q 'Failed to load extension.*project-rules' "$tmp/load.err"; then
    echo "${b/#$HOME/\~} fails to load extensions/project-rules.ts"
    exit 1
  fi
done
echo "$summary; ${#bins[@]} omp binaries load it"
