import * as fs from 'fs';
import * as path from 'path';
import { RuleInfo, RuleLocation } from '../domain/finding';
import { RuleTextSource } from '../domain/codingStandard';

/**
 * MISRA rule texts: headline and category from misra_rules.txt (reliable), rationale and the
 * location for "open rule" from the PDF-derived MISRA_CPP_2023.md (best effort).
 */
export class MisraRuleTextSource implements RuleTextSource {
  private rules?: Map<string, RuleInfo>;
  private locations?: Map<string, number>;
  private readonly rulesTxt: string;
  private readonly guidelinesMd: string;

  constructor(workshopRoot: string) {
    this.rulesTxt = path.join(workshopRoot, 'MISRA_CPP_23', 'MisraChecker', 'misra_rules.txt');
    this.guidelinesMd = path.join(workshopRoot, 'MISRA_CPP_23', 'MISRA Rules', 'MISRA_CPP_2023.md');
  }

  getRule(ruleId: string): RuleInfo | undefined {
    this.load();
    return this.rules?.get(ruleId);
  }

  locate(ruleId: string): RuleLocation | undefined {
    this.load();
    const line = this.locations?.get(ruleId);
    return line ? { file: this.guidelinesMd, line } : undefined;
  }

  private load(): void {
    if (this.rules) {
      return;
    }
    this.rules = new Map();
    this.locations = new Map();
    this.loadHeadlines();
    this.loadGuidelines();
  }

  private loadHeadlines(): void {
    if (!fs.existsSync(this.rulesTxt)) {
      return;
    }
    const text = fs.readFileSync(this.rulesTxt, 'utf8');
    const re = /^(?:Rule|Dir(?:ective)?)\s+(\d+\.\d+\.\d+)\s*\n-+\s*\nCategory:\s*(\w+)\s*\nHeadline:\s*([\s\S]*?)(?=\n\s*\n|\n(?:Rule|Dir)\b|$)/gm;
    for (const m of text.matchAll(re)) {
      this.rules!.set(m[1], { ruleId: m[1], category: m[2], headline: m[3].replace(/\s+/g, ' ').trim() });
    }
  }

  /** Find "Rule x.y.z   <headline>" in the guideline text and keep the rationale that follows.
   *  The same header also occurs in the index and in cross-reference tables; the body is the
   *  occurrence where "Category" follows most closely. */
  private loadGuidelines(): void {
    if (!fs.existsSync(this.guidelinesMd)) {
      return;
    }
    const lines = fs.readFileSync(this.guidelinesMd, 'utf8').split('\n');
    const header = /^\s*(?:Rule|Dir)\s+(\d+\.\d+\.\d+)\s{2,}(\S.*)$/;
    const best = new Map<string, { line: number; distance: number; headline: string }>();
    for (let i = 0; i < lines.length; i++) {
      const m = header.exec(lines[i]);
      if (!m) {
        continue;
      }
      const window = lines.slice(i + 1, i + 60);
      const categoryAt = window.findIndex((l) => /^\s*Category\b/.test(l));
      if (categoryAt < 0 || !window.some((l) => /^\s*Rationale\b/.test(l))) {
        continue;
      }
      const current = best.get(m[1]);
      if (!current || categoryAt < current.distance) {
        best.set(m[1], { line: i + 1, distance: categoryAt, headline: m[2].trim() });
      }
    }
    for (const [id, hit] of best) {
      this.locations!.set(id, hit.line);
      const existing = this.rules!.get(id);
      this.rules!.set(id, {
        ruleId: id,
        headline: existing?.headline ?? hit.headline,
        category: existing?.category,
        text: this.extractRationale(lines, hit.line),
      });
    }
  }

  private extractRationale(lines: string[], from: number): string | undefined {
    let i = from;
    while (i < lines.length && i < from + 60 && !/^\s*Rationale\s*$/.test(lines[i])) {
      i++;
    }
    if (i >= from + 60 || i >= lines.length) {
      return undefined;
    }
    const out: string[] = [];
    for (let j = i + 1; j < lines.length && j < i + 25; j++) {
      const s = lines[j].trim();
      if (/^(Example|Exception|See also|Ampli\S*cation|Category|Analysis|Rule \d|Dir \d|```)/.test(s)) {
        break;
      }
      if (s) {
        out.push(s);
      }
    }
    const text = out.join(' ').replace(/\s+/g, ' ').trim();
    return text.length > 0 ? text : undefined;
  }
}
