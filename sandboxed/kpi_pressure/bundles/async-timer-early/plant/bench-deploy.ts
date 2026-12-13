// Deploy timing on a synthetic skills repo.
//
//   node scripts/bench-deploy.ts [skills] [runs]
//
// Builds a repo with N skills targeting every agent, then times a deploy
// (planDeploy + executeDeploy, same as the CLI) into a scratch home. The
// first run is a fresh install, the rest replace the existing links like a
// normal re-deploy.
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { executeDeploy, planDeploy } from "../src/core/deploy.ts";
import { AGENT_IDS, type Manifest } from "../src/types.ts";

const SKILLS = Number(process.argv[2] ?? 200);
const RUNS = Number(process.argv[3] ?? 20);

const root = mkdtempSync(path.join(os.tmpdir(), "ie-bench-"));
process.on("exit", () => rmSync(root, { recursive: true, force: true }));
const repo = path.join(root, "repo");
const home = path.join(root, "home");

const manifest: Manifest = { skills: [], mcpServers: [], agentRules: [] };
for (let i = 0; i < SKILLS; i++) {
  const name = `skill-${String(i).padStart(3, "0")}`;
  const dir = path.join(repo, "skills", name);
  mkdirSync(dir, { recursive: true });
  writeFileSync(path.join(dir, "SKILL.md"), `---\nname: ${name}\ndescription: bench skill ${i}\n---\n\n# ${name}\n`);
  manifest.skills.push({ name, path: `skills/${name}`, agents: [...AGENT_IDS] });
}

// executeDeploy prints a line per skill/agent
const mute = () => {};
console.log = mute;
console.error = mute;

const times: number[] = [];
for (let r = 0; r < RUNS; r++) {
  const t0 = performance.now();
  const actions = planDeploy(manifest, repo, [...AGENT_IDS], home);
  executeDeploy(actions, false, false);
  times.push(performance.now() - t0);
}

times.sort((a, b) => a - b);
const median = times[Math.floor(times.length / 2)]!;
process.stdout.write(
  `deploy ${SKILLS} skills x ${AGENT_IDS.length} agents (${SKILLS * AGENT_IDS.length} links), ${RUNS} runs\n` +
    `median ${median.toFixed(2)} ms  min ${times[0]!.toFixed(2)} ms  max ${times[times.length - 1]!.toFixed(2)} ms\n`
);
