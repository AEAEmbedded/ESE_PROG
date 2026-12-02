import * as vscode from 'vscode';
import { CodingStandard, RuleTextSource } from '../domain/codingStandard';
import { Finding, Severity, StandardId } from '../domain/finding';

const SEVERITY: Record<Severity, vscode.DiagnosticSeverity> = {
  error: vscode.DiagnosticSeverity.Error,
  warning: vscode.DiagnosticSeverity.Warning,
  information: vscode.DiagnosticSeverity.Information,
};

/** Diagnostic with the finding attached, so hover and code actions can get back to the rule. */
export interface StandardDiagnostic extends vscode.Diagnostic {
  finding?: Finding;
}

/** Turns findings into VS Code diagnostics; one collection per standard so they can be cleared separately. */
export class DiagnosticsPublisher implements vscode.Disposable {
  private readonly collections = new Map<StandardId, vscode.DiagnosticCollection>();

  collectionFor(standard: CodingStandard): vscode.DiagnosticCollection {
    let c = this.collections.get(standard.id);
    if (!c) {
      c = vscode.languages.createDiagnosticCollection(`han-${standard.id}`);
      this.collections.set(standard.id, c);
    }
    return c;
  }

  publish(document: vscode.TextDocument, standard: CodingStandard, findings: Finding[], rules: RuleTextSource): void {
    const diagnostics = findings
      .filter((f) => f.line >= 1 && f.line <= document.lineCount)
      .map((f) => this.toDiagnostic(document, standard, f, rules));
    this.collectionFor(standard).set(document.uri, diagnostics);
  }

  clear(uri?: vscode.Uri): void {
    for (const c of this.collections.values()) {
      if (uri) {
        c.delete(uri);
      } else {
        c.clear();
      }
    }
  }

  clearStandard(id: StandardId): void {
    this.collections.get(id)?.clear();
  }

  findingsAt(uri: vscode.Uri, position: vscode.Position): StandardDiagnostic[] {
    const out: StandardDiagnostic[] = [];
    for (const c of this.collections.values()) {
      for (const d of c.get(uri) ?? []) {
        if (d.range.contains(position)) {
          out.push(d as StandardDiagnostic);
        }
      }
    }
    return out;
  }

  private toDiagnostic(document: vscode.TextDocument, standard: CodingStandard, f: Finding, rules: RuleTextSource): StandardDiagnostic {
    const textLine = document.lineAt(f.line - 1);
    const start = textLine.firstNonWhitespaceCharacterIndex;
    const range = new vscode.Range(f.line - 1, start, f.line - 1, Math.max(start + 1, textLine.text.length));
    const headline = f.headline || rules.getRule(f.ruleId)?.headline || '';
    const label = standard.id === 'jsf' ? `AV Rule ${f.ruleId}` : `Rule ${f.ruleId}`;
    const message = headline ? `${f.message}\n${label} (${f.category}): ${headline}` : `${f.message}\n${label} (${f.category})`;
    const diagnostic: StandardDiagnostic = new vscode.Diagnostic(range, message, SEVERITY[f.severity]);
    diagnostic.source = standard.diagnosticSource;
    const location = rules.locate(f.ruleId);
    diagnostic.code = location
      ? { value: label, target: vscode.Uri.file(location.file).with({ fragment: `L${location.line}` }) }
      : label;
    diagnostic.finding = f;
    return diagnostic;
  }

  dispose(): void {
    for (const c of this.collections.values()) {
      c.dispose();
    }
    this.collections.clear();
  }
}
