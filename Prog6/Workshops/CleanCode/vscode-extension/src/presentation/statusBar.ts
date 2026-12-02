import * as vscode from 'vscode';

/** One status bar item: which standards are on and the finding count of the active file. */
export class StatusBar implements vscode.Disposable {
  private readonly item: vscode.StatusBarItem;

  constructor() {
    this.item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 50);
    this.item.command = 'hanCodingStandards.toggleStandard';
    this.item.show();
  }

  update(enabled: readonly string[], counts?: Record<string, number>, problem?: string): void {
    const names = enabled.map((e) => e.toUpperCase()).join('+') || 'none';
    const total = counts ? Object.values(counts).reduce((a, b) => a + b, 0) : undefined;
    this.item.text = problem ? `$(warning) ${names}` : total === undefined ? `$(checklist) ${names}` : `$(checklist) ${names}: ${total}`;
    this.item.tooltip = problem
      ? `HAN Coding Standards: ${problem}`
      : counts
        ? `HAN Coding Standards: ${Object.entries(counts).map(([k, v]) => `${k.toUpperCase()} ${v}`).join(', ')} (click to choose standards)`
        : 'HAN Coding Standards (click to choose standards)';
    this.item.backgroundColor = problem ? new vscode.ThemeColor('statusBarItem.warningBackground') : undefined;
  }

  dispose(): void {
    this.item.dispose();
  }
}
