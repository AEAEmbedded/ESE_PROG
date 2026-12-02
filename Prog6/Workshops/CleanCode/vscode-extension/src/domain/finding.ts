/** Domain model shared by every standard. No dependency on VS Code, so it is unit-testable. */

export type StandardId = 'misra' | 'jsf';

export type Severity = 'error' | 'warning' | 'information';

export interface Finding {
  readonly standard: StandardId;
  readonly ruleId: string;
  /** Category as the standard names it: Mandatory/Required/Advisory or shall/will/should. */
  readonly category: string;
  readonly severity: Severity;
  readonly file: string;
  /** 1-based line number, as the checkers report it. */
  readonly line: number;
  readonly message: string;
  readonly headline: string;
}

export interface RuleInfo {
  readonly ruleId: string;
  readonly headline: string;
  readonly category?: string;
  /** Longer explanation (rationale) when the rule document provides one. */
  readonly text?: string;
}

export interface RuleLocation {
  readonly file: string;
  /** 1-based line in the rule document. */
  readonly line: number;
}
