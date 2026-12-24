export type Decision = 'confirmed' | 'discarded';
export type ReviewState = Decision | 'unverified';

/** The only place that decides what a reader sees (AD-35): the last local decision, if it judged this rule version. */
export function reviewState(
  decision: { decision: Decision; ruleVersion: number } | null | undefined,
  publishedRuleVersion: number,
): ReviewState {
  return decision && decision.ruleVersion === publishedRuleVersion ? decision.decision : 'unverified';
}
