import { Finding, RuleInfo, RuleLocation, StandardId } from './finding';

/** Where the checker scripts and rule documents live, and which Python runs them. */
export interface ToolContext {
  readonly pythonPath: string;
  /** Folder containing MISRA_CPP_23/ and JSF/ (workshop checkout or the bundled copy). */
  readonly workshopRoot: string;
}

export interface Command {
  readonly executable: string;
  readonly args: readonly string[];
  readonly cwd?: string;
}

/** Settings a strategy may consult; keeps the strategies free of the VS Code configuration API. */
export interface StandardSettings {
  readonly jsfSkipStyle: boolean;
}

/** Read access to the rule document(s) of one standard (Interface Segregation: hover and
 *  code actions need only this, not the whole strategy). */
export interface RuleTextSource {
  getRule(ruleId: string): RuleInfo | undefined;
  locate(ruleId: string): RuleLocation | undefined;
}

/**
 * Strategy: one coding standard = one checker invocation + one way of reading its output + one
 * rule document. The engine (CheckService) only knows this interface (Dependency Inversion);
 * adding a standard means adding a class and registering it (Open/Closed).
 */
export interface CodingStandard {
  readonly id: StandardId;
  readonly displayName: string;
  /** Short label used as the diagnostic source in the Problems panel. */
  readonly diagnosticSource: string;
  /** Path of the checker script, relative to the workshop root. */
  readonly checkerRelativePath: string;
  buildCommand(file: string, context: ToolContext, settings: StandardSettings): Command;
  parseOutput(stdout: string, file: string): Finding[];
  ruleTexts(context: ToolContext): RuleTextSource;
}
