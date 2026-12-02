import * as fs from 'fs';
import * as path from 'path';
import { RuleInfo, RuleLocation } from '../domain/finding';
import { RuleTextSource } from '../domain/codingStandard';

/** JSF rule texts from JSF-AV-rules.md: one "##### AV Rule n" heading per rule. */
export class JsfRuleTextSource implements RuleTextSource {
  private rules?: Map<string, RuleInfo & { line: number }>;
  private readonly rulesMd: string;

  constructor(workshopRoot: string) {
    this.rulesMd = path.join(workshopRoot, 'JSF', 'JSF-AV-rules.md');
  }

  getRule(ruleId: string): RuleInfo | undefined {
    this.load();
    const r = this.rules?.get(ruleId);
    return r ? { ruleId: r.ruleId, headline: r.headline, category: r.category, text: r.text } : undefined;
  }

  locate(ruleId: string): RuleLocation | undefined {
    this.load();
    const r = this.rules?.get(ruleId);
    return r ? { file: this.rulesMd, line: r.line } : undefined;
  }

  private load(): void {
    if (this.rules) {
      return;
    }
    this.rules = new Map();
    if (!fs.existsSync(this.rulesMd)) {
      return;
    }
    const lines = fs.readFileSync(this.rulesMd, 'utf8').split('\n');
    const heading = /^##### AV Rule (\d+(?:\.\d+)?)/;
    for (let i = 0; i < lines.length; i++) {
      const m = heading.exec(lines[i]);
      if (!m || this.rules.has(m[1])) {
        continue;
      }
      const body: string[] = [];
      for (let j = i + 1; j < lines.length && !/^#{2,5} /.test(lines[j]) && body.join(' ').length < 1500; j++) {
        body.push(lines[j]);
      }
      const paragraphs = body.join('\n').trim().split(/\n\s*\n/);
      const headline = (paragraphs[0] ?? '').replace(/\s+/g, ' ').trim();
      const typeMatch = /\b(shall|will|should)\b/.exec(headline);
      const text = paragraphs.slice(1).join('\n\n').replace(/[ \t]+/g, ' ').trim();
      this.rules.set(m[1], {
        ruleId: m[1],
        headline,
        category: typeMatch ? typeMatch[1] : undefined,
        text: text.length > 0 ? text : undefined,
        line: i + 1,
      });
    }
  }
}
