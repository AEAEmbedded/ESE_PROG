import * as vscode from 'vscode';
import { StandardDiagnostic } from './diagnosticsPublisher';

/** Quick actions on a finding: open the rule text, or hide this rule in the workspace. */
export class RuleCodeActionProvider implements vscode.CodeActionProvider {
  static readonly kinds = [vscode.CodeActionKind.QuickFix];

  provideCodeActions(_document: vscode.TextDocument, _range: vscode.Range, context: vscode.CodeActionContext): vscode.CodeAction[] {
    const actions: vscode.CodeAction[] = [];
    for (const d of context.diagnostics as StandardDiagnostic[]) {
      const f = d.finding;
      if (!f) {
        continue;
      }
      const label = f.standard === 'jsf' ? `AV Rule ${f.ruleId}` : `MISRA Rule ${f.ruleId}`;
      const open = new vscode.CodeAction(`Open ${label} in the standard document`, vscode.CodeActionKind.QuickFix);
      open.command = { command: 'hanCodingStandards.openRule', title: 'Open rule', arguments: [f.standard, f.ruleId] };
      open.diagnostics = [d];
      actions.push(open);
      const ignore = new vscode.CodeAction(`Hide ${label} in this workspace`, vscode.CodeActionKind.QuickFix);
      ignore.command = { command: 'hanCodingStandards.ignoreRule', title: 'Hide rule', arguments: [f.standard, f.ruleId] };
      ignore.diagnostics = [d];
      actions.push(ignore);
    }
    return actions;
  }
}
