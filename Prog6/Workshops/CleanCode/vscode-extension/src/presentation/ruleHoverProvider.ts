import * as vscode from 'vscode';
import { RuleTextSource } from '../domain/codingStandard';
import { StandardId } from '../domain/finding';
import { DiagnosticsPublisher } from './diagnosticsPublisher';

/** Shows the rule headline and rationale when hovering a flagged line. */
export class RuleHoverProvider implements vscode.HoverProvider {
  constructor(
    private readonly publisher: DiagnosticsPublisher,
    private readonly ruleTexts: (standard: StandardId) => RuleTextSource | undefined,
  ) {}

  provideHover(document: vscode.TextDocument, position: vscode.Position): vscode.Hover | undefined {
    const hits = this.publisher.findingsAt(document.uri, position);
    if (hits.length === 0) {
      return undefined;
    }
    const md = new vscode.MarkdownString(undefined, true);
    md.isTrusted = true;
    const seen = new Set<string>();
    for (const d of hits) {
      const f = d.finding;
      if (!f || seen.has(`${f.standard}:${f.ruleId}:${f.message}`)) {
        continue;
      }
      seen.add(`${f.standard}:${f.ruleId}:${f.message}`);
      const source = this.ruleTexts(f.standard);
      const rule = source?.getRule(f.ruleId);
      const label = f.standard === 'jsf' ? `JSF AV Rule ${f.ruleId}` : `MISRA C++:2023 Rule ${f.ruleId}`;
      md.appendMarkdown(`**${label}** · ${f.category}\n\n`);
      md.appendMarkdown(`${f.message}\n\n`);
      const headline = rule?.headline || f.headline;
      if (headline) {
        md.appendMarkdown(`> ${headline}\n\n`);
      }
      if (rule?.text) {
        md.appendMarkdown(`${rule.text.slice(0, 900)}${rule.text.length > 900 ? ' …' : ''}\n\n`);
      }
      const location = source?.locate(f.ruleId);
      if (location) {
        const args = encodeURIComponent(JSON.stringify([f.standard, f.ruleId]));
        md.appendMarkdown(`[Open rule in the standard document](command:hanCodingStandards.openRule?${args})\n\n---\n\n`);
      }
    }
    return new vscode.Hover(md, hits[0].range);
  }
}
