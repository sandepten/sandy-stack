// Rejects the native subagent tool in a T3 session, where delegate_task exists.
// A native child inherits this thread's model and spends the orchestrator
// budget, so the call is never the right one there. Outside T3 the guard does
// nothing, because a harness without orchestration has no other lane.
//
// Delegate targets come from ./models.ts, the single source of truth for
// the model each role runs on. This file names roles only.

import { highIntelligenceTargetJson, targetJson } from "./models.ts";

const T3_SESSION = Boolean(process.env.T3CODE_CLI_PATH);

const BLOCKED = "subagent";

const MESSAGE = [
  "Use delegate_task, not the native subagent tool.",
  "A native subagent inherits this thread's model and spends the orchestrator budget.",
  `Pass target ${targetJson("research")} for research, ${targetJson("implementation")} for implementation, and ${targetJson("test")} for tests.`,
  `Use target ${targetJson("review")} for exactly one review per PR.`,
  `Use target ${highIntelligenceTargetJson()} for tasks that need more thinking (architecture, hard root-cause bugs, a worker that failed twice).`,
  "If the primary target is unavailable, check DELEGATE_FALLBACK_MODELS in tools/opencode/delegation-guard/models.ts; if it matches the primary, report the outage instead of retrying the same model.",
  "Role targets are defined in tools/opencode/delegation-guard/models.ts.",
].join(" ");

class DelegationGuardError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "DelegationGuardError";
  }
}

const guard = {
  id: "hub.delegation-guard",
  async setup(ctx: any) {
    if (!T3_SESSION) return;
    await ctx.tool.hook("execute.before", (event: any) => {
      // Only a recognised blocked name throws. Anything unexpected passes, so a
      // shape change in the event cannot take unrelated tools away.
      if (typeof event?.tool !== "string") return;
      if (event.tool.toLowerCase() !== BLOCKED) return;
      throw new DelegationGuardError(MESSAGE);
    });
  },
};

export default guard;
