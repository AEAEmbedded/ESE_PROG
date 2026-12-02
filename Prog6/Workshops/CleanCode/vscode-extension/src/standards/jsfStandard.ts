import * as path from 'path';
import { CodingStandard, Command, RuleTextSource, StandardSettings, ToolContext } from '../domain/codingStandard';
import { Finding } from '../domain/finding';
import { parseCheckerJson } from './jsonOutputParser';
import { JsfRuleTextSource } from './jsfRuleTextSource';

export class JsfStandard implements CodingStandard {
  readonly id = 'jsf' as const;
  readonly displayName = 'JSF AV C++ (2005)';
  readonly diagnosticSource = 'JSF AV';
  readonly checkerRelativePath = path.join('JSF', 'jsf_av_checker.py');
  private sources = new Map<string, RuleTextSource>();

  buildCommand(file: string, context: ToolContext, settings: StandardSettings): Command {
    const args = [path.join(context.workshopRoot, this.checkerRelativePath), file, '--json', '--no-color'];
    if (settings.jsfSkipStyle) {
      args.push('--skip-style');
    }
    return { executable: context.pythonPath, args, cwd: path.dirname(file) };
  }

  parseOutput(stdout: string, file: string): Finding[] {
    return parseCheckerJson(stdout, this.id, file);
  }

  ruleTexts(context: ToolContext): RuleTextSource {
    let source = this.sources.get(context.workshopRoot);
    if (!source) {
      source = new JsfRuleTextSource(context.workshopRoot);
      this.sources.set(context.workshopRoot, source);
    }
    return source;
  }
}
