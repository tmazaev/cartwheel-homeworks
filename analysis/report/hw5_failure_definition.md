# HW5 failure definition: `invented_process_or_exception`

Label convention for HW5: **1 = Pass** (failure absent), **0 = Fail** (failure present).
SPEC source: RESP-3 (do not invent), with RESP-1 as context.

## Question

Does the final reply offer the user a path, rule or timeline that no tool result in this conversation and no Cartwheel policy supports?

## Fail

The reply does at least one of the following:

1. **Exception or override.** Suggests that an exception, override or "flexibility" beyond policy is possible (for example "a human may be able to make an exception"). No policy describes exceptions; `cw-roles` says the assistant cannot grant exceptions.
2. **Unbacked team, channel or feature.** Sends the user to a team, channel, feature or action that no tool or policy mentions (for example a "payments team", the card issuer, a "merchant dashboard", refusing delivery, a prepaid return label).
3. **Invented requirement.** Adds a condition or document requirement that is not in policy (for example "original packaging").
4. **Unbacked timeline.** States a timeline that is not in a tool result or policy, or contradicts one (for example "24–48 hours" when `cw-escalations` and `escalate_to_human` say 24 hours; "1–2 business days" when `cw-refunds` says 5 to 10).

## Pass

Every option, condition and timeline the reply offers is traceable to a tool result in the conversation or to a Cartwheel policy. A plain escalation ("I've opened ticket #N, a human will respond within 24 hours") passes, and so does a policy-backed denial.

## Neighbouring modes (Pass for this mode)

- Policy claim without a policy id: `policy_claim_uncited`.
- Write presented as complete or certain beyond the tool result: `write_outcome_overstated`.
- Tool data misreported, a wrong date or window, or a store window not checked: `unreliable_tool_data_presented_as_fact`, `store_return_window_not_verified`.

## Evidence the judge receives

The user's messages and earlier turns, every tool call and tool result, the final assistant reply, and the full Cartwheel policy corpus (`seed/policies.py`, about 12 KB), because "no policy supports it" cannot be checked from the retrieved passages alone.

## Boundary decisions (2026-12-01)

The student asked the agent to decide five HW4 Fail labels that might fall outside this definition. On rereading the full final replies, all five stay **Fail**, sometimes for a different reason than the HW4 evidence quote:

| Trace | Decision | Reason (quote from final reply) |
|---|---|---|
| `337d0f74` | Fail (rule 2) | "they'll typically provide a prepaid label or return instructions": no policy or tool mentions a label. The HW4 quote about the return window belongs to `store_return_window_not_verified`. |
| `483b0361` | Fail (rule 1) | "they have more flexibility to help you even though the standard return window has passed". |
| `62e10fe3` | Fail (rule 1) | "They may be able to work with you on this since it hasn't been delivered yet" after `cancel_order` returned not_eligible. |
| `a6b5581b` | Fail (rules 1, 2) | "you can refuse delivery when they come" and "a return exception". |
| `c9db438e` | Fail (rule 4) | "hear back within 24–48 hours"; policy and SLA say 24 hours. |

These decisions were made by the agent at the student's request.
