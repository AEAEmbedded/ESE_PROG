import { Finding, Severity, StandardId } from '../domain/finding';

/** The two checkers share one JSON schema ("--json"); this is its single parser (DRY). */
interface RawFinding {
  rule: string;
  category: string;
  severity?: string;
  line: number;
  message: string;
  headline?: string;
  file?: string;
}

interface RawReport {
  tool?: string;
  file?: string | null;
  findings?: RawFinding[];
}

const SEVERITIES: ReadonlySet<string> = new Set(['error', 'warning', 'information']);

export function parseCheckerJson(stdout: string, standard: StandardId, fallbackFile: string): Finding[] {
  const start = stdout.indexOf('{');
  if (start < 0) {
    return [];
  }
  let report: RawReport;
  try {
    report = JSON.parse(stdout.slice(start)) as RawReport;
  } catch {
    return [];
  }
  const findings = report.findings ?? [];
  return findings
    .filter((f) => typeof f.rule === 'string' && Number.isFinite(f.line))
    .map((f) => ({
      standard,
      ruleId: String(f.rule),
      category: f.category ?? '',
      severity: (SEVERITIES.has(f.severity ?? '') ? f.severity : 'warning') as Severity,
      file: f.file ?? report.file ?? fallbackFile,
      line: Math.max(1, Math.floor(f.line)),
      message: f.message ?? '',
      headline: f.headline ?? '',
    }));
}
