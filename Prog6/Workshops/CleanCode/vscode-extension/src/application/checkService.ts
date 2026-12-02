import { CodingStandard, StandardSettings, ToolContext } from '../domain/codingStandard';
import { Finding, StandardId } from '../domain/finding';
import { ProcessRunner } from '../infrastructure/processRunner';

export interface CheckOutcome {
  readonly standard: CodingStandard;
  readonly findings: Finding[];
  /** Human readable problem when the checker could not run (missing Python, script error). */
  readonly error?: string;
}

export interface CheckRequest {
  readonly file: string;
  readonly standards: readonly CodingStandard[];
  readonly context: ToolContext;
  readonly settings: StandardSettings;
  readonly ignoredRules: Readonly<Partial<Record<StandardId, readonly string[]>>>;
}

/**
 * Runs the selected strategies for one file and returns their findings. Knows nothing about
 * VS Code; the presentation layer turns the outcome into diagnostics.
 */
export class CheckService {
  constructor(private readonly runner: ProcessRunner) {}

  async check(request: CheckRequest): Promise<CheckOutcome[]> {
    return Promise.all(request.standards.map((standard) => this.runOne(standard, request)));
  }

  private async runOne(standard: CodingStandard, request: CheckRequest): Promise<CheckOutcome> {
    const command = standard.buildCommand(request.file, request.context, request.settings);
    const result = await this.runner.run(command);
    if (result.exitCode === 127) {
      return { standard, findings: [], error: result.stderr.trim() };
    }
    const findings = standard.parseOutput(result.stdout, request.file);
    if (findings.length === 0 && result.exitCode !== 0 && !result.stdout.includes('"findings"')) {
      const detail = (result.stderr || result.stdout).trim().split('\n').slice(-3).join(' ');
      return { standard, findings: [], error: `${standard.displayName} checker failed (exit ${result.exitCode}): ${detail}` };
    }
    const ignored = new Set(request.ignoredRules[standard.id] ?? []);
    return { standard, findings: findings.filter((f) => !ignored.has(f.ruleId)) };
  }
}
