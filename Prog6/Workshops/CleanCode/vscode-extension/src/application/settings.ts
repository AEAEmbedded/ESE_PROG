import * as vscode from 'vscode';
import { StandardSettings } from '../domain/codingStandard';
import { StandardId } from '../domain/finding';

export type RunOn = 'save' | 'open-and-save' | 'manual';

/** Typed view on the extension configuration (single place that knows the setting names). */
export class Settings {
  private static readonly SECTION = 'hanCodingStandards';

  private get cfg(): vscode.WorkspaceConfiguration {
    return vscode.workspace.getConfiguration(Settings.SECTION);
  }

  get enabledStandards(): string[] {
    return this.cfg.get<string[]>('enabledStandards', ['misra', 'jsf']);
  }

  async setEnabledStandards(ids: string[]): Promise<void> {
    await this.cfg.update('enabledStandards', ids, vscode.ConfigurationTarget.Workspace);
  }

  get runOn(): RunOn {
    return this.cfg.get<RunOn>('runOn', 'open-and-save');
  }

  get pythonPath(): string {
    return this.cfg.get<string>('pythonPath', '');
  }

  get workshopRoot(): string {
    return this.cfg.get<string>('workshopRoot', '');
  }

  get standardSettings(): StandardSettings {
    return { jsfSkipStyle: this.cfg.get<boolean>('jsf.skipStyle', true) };
  }

  get ignoredRules(): Partial<Record<StandardId, string[]>> {
    return this.cfg.get<Partial<Record<StandardId, string[]>>>('ignoredRules', {});
  }

  async ignoreRule(standard: StandardId, ruleId: string): Promise<void> {
    const current = { ...this.ignoredRules };
    const list = new Set(current[standard] ?? []);
    list.add(ruleId);
    current[standard] = [...list];
    await this.cfg.update('ignoredRules', current, vscode.ConfigurationTarget.Workspace);
  }

  get maxFilesPerFolderCheck(): number {
    return this.cfg.get<number>('maxFilesPerFolderCheck', 200);
  }

  static affects(e: vscode.ConfigurationChangeEvent): boolean {
    return e.affectsConfiguration(Settings.SECTION);
  }
}
