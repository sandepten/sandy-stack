// Single source of truth for which model a delegate runs on, by role.
//
// `delegate_task` accepts the roles research, implementation, review,
// design, test, and general. Every role below names its primary target here
// and nowhere else: `rules/t3-subagents.mdc`, hubs, skills, and the delegation
// guard refer to roles and read the target from this file instead of repeating
// a model id. To change a delegate's model, edit only this file, then confirm
// the id against `orchestrator_capabilities` at call time.
//
// Every role runs Muse Ember 1.1 at `max`. No distinct fallback
// model is currently configured; `DELEGATE_FALLBACK_MODELS` aliases the same
// target until a separate fallback is chosen. Do not retry a down primary as
// if the fallback were a different model.

export interface DelegateModelTarget {
  providerInstanceId: string;
  model: string;
  name: string;
  variant: string;
}

const MUSE_EMBER_1_1_MAX: DelegateModelTarget = {
  providerInstanceId: "opencode",
  model: "opencode-go/muse-ember-1.1",
  name: "Muse Ember 1.1",
  variant: "max",
};

export const DELEGATE_MODELS = {
  research: MUSE_EMBER_1_1_MAX,
  implementation: MUSE_EMBER_1_1_MAX,
  review: MUSE_EMBER_1_1_MAX,
  design: MUSE_EMBER_1_1_MAX,
  test: MUSE_EMBER_1_1_MAX,
  general: MUSE_EMBER_1_1_MAX,
} as const satisfies Record<string, DelegateModelTarget>;

export type DelegateRole = keyof typeof DELEGATE_MODELS;

export const DELEGATE_FALLBACK_MODELS = {
  research: MUSE_EMBER_1_1_MAX,
  implementation: MUSE_EMBER_1_1_MAX,
  review: MUSE_EMBER_1_1_MAX,
  design: MUSE_EMBER_1_1_MAX,
  test: MUSE_EMBER_1_1_MAX,
  general: MUSE_EMBER_1_1_MAX,
} as const satisfies Record<DelegateRole, DelegateModelTarget>;

// The `delegate_task` target for a role, in the object options shape the
// T3 tools take: `options: { variant: "..." }`, never the array shape.
export function delegateTarget(role: DelegateRole) {
  const entry = DELEGATE_MODELS[role];
  return {
    providerInstanceId: entry.providerInstanceId,
    model: entry.model,
    options: { variant: entry.variant },
  };
}

export function delegateFallbackTarget(role: DelegateRole) {
  const entry = DELEGATE_FALLBACK_MODELS[role];
  return {
    providerInstanceId: entry.providerInstanceId,
    model: entry.model,
    options: { variant: entry.variant },
  };
}

export function targetJson(role: DelegateRole): string {
  return JSON.stringify(delegateTarget(role));
}

export function fallbackTargetJson(role: DelegateRole): string {
  return JSON.stringify(delegateFallbackTarget(role));
}
