import * as path from 'path';
import { CodingStandard, Command, RuleTextSource, StandardSettings, ToolContext } from '../domain/codingStandard';
import { Finding } from '../domain/finding';
import { parseCheckerJson } from './jsonOutputParser';
import { MisraRuleTextSource } from './misraRuleTextSource';

export class MisraStandard implements CodingStandard {
  readonly id = 'misra' as const;
  readonly displayName = 'MISRA C++:2023';
  readonly diagnosticSource = 'MISRA C++';
  readonly checkerRelativePath = path.join('MISRA_CPP_23', 'MisraChecker', 'misra_cpp_checker_complete.py');
  private sources = new Map<string, RuleTextSource>();

  buildCommand(file: string, context: ToolContext, _settings: StandardSettings): Command {
    return {
      executable: context.pythonPath,
      args: [path.join(context.workshopRoot, this.checkerRelativePath), file, '--json'],
      cwd: path.dirname(file),
    };
  }

  parseOutput(stdout: string, file: string): Finding[] {
    return parseCheckerJson(stdout, this.id, file);
  }

  ruleTexts(context: ToolContext): RuleTextSource {
    let source = this.sources.get(context.workshopRoot);
    if (!source) {
      source = new MisraRuleTextSource(context.workshopRoot);
      this.sources.set(context.workshopRoot, source);
    }
    return source;
  }
}
