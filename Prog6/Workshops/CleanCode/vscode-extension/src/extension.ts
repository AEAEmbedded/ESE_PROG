import * as path from 'path';
import * as vscode from 'vscode';
import { CheckService } from './application/checkService';
import { Settings } from './application/settings';
import { CodingStandard } from './domain/codingStandard';
import { StandardId } from './domain/finding';
import { ChildProcessRunner } from './infrastructure/processRunner';
import { findPython, findWorkshopRoot, makeToolContext } from './infrastructure/toolLocator';
import { DiagnosticsPublisher } from './presentation/diagnosticsPublisher';
import { RuleCodeActionProvider } from './presentation/ruleCodeActionProvider';
import { RuleHoverProvider } from './presentation/ruleHoverProvider';
import { StatusBar } from './presentation/statusBar';
import { JsfStandard } from './standards/jsfStandard';
import { MisraStandard } from './standards/misraStandard';
import { StandardRegistry } from './standards/standardRegistry';

const LANGUAGES = ['cpp', 'c'];
const SOURCE_GLOB = '**/*.{cpp,cc,cxx,c,h,hpp,hh,hxx,ino}';

/** Composition root: builds the object graph and wires VS Code events to the application layer. */
export function activate(context: vscode.ExtensionContext): void {
  const registry = new StandardRegistry().register(new MisraStandard()).register(new JsfStandard());
  const settings = new Settings();
  const service = new CheckService(new ChildProcessRunner());
  const publisher = new DiagnosticsPublisher();
  const statusBar = new StatusBar();
  const output = vscode.window.createOutputChannel('HAN Coding Standards');
  const bundledRoot = path.join(context.extensionPath, 'tools');
  let lastContextRoot: string | undefined;
  const pending = new Map<string, NodeJS.Timeout>();

  const toolContextFor = (file: string) => {
    const folders = (vscode.workspace.workspaceFolders ?? []).map((f) => f.uri.fsPath);
    const root = findWorkshopRoot(file, settings.workshopRoot, bundledRoot);
    if (!root) {
      return undefined;
    }
    lastContextRoot = root;
    return makeToolContext(findPython(settings.pythonPath, folders), root);
  };

  const ruleTextsFor = (id: StandardId) => {
    const standard = registry.get(id);
    const root = lastContextRoot ?? (findWorkshopRoot(bundledRoot, settings.workshopRoot, bundledRoot) ?? bundledRoot);
    return standard?.ruleTexts(makeToolContext('', root));
  };

  const isSource = (doc: vscode.TextDocument) =>
    doc.uri.scheme === 'file' && (LANGUAGES.includes(doc.languageId) || /\.(cpp|cc|cxx|c|h|hpp|hh|hxx|ino)$/i.test(doc.fileName));

  const checkDocument = async (document: vscode.TextDocument, quiet = false): Promise<void> => {
    if (!isSource(document)) {
      return;
    }
    const enabled = settings.enabledStandards;
    const standards: CodingStandard[] = registry.select(enabled);
    for (const s of registry.all()) {
      if (!standards.includes(s)) {
        publisher.clearStandard(s.id);
      }
    }
    if (standards.length === 0) {
      statusBar.update(enabled);
      return;
    }
    const toolContext = toolContextFor(document.uri.fsPath);
    if (!toolContext) {
      statusBar.update(enabled, undefined, 'checkers not found; set hanCodingStandards.workshopRoot');
      if (!quiet) {
        void vscode.window.showWarningMessage('HAN Coding Standards: the checker scripts were not found. Set "hanCodingStandards.workshopRoot" to the CleanCode workshop folder.');
      }
      return;
    }
    const outcomes = await service.check({
      file: document.uri.fsPath,
      standards,
      context: toolContext,
      settings: settings.standardSettings,
      ignoredRules: settings.ignoredRules,
    });
    const counts: Record<string, number> = {};
    let problem: string | undefined;
    for (const outcome of outcomes) {
      if (outcome.error) {
        problem = outcome.error;
        output.appendLine(`[${outcome.standard.displayName}] ${outcome.error}`);
        continue;
      }
      publisher.publish(document, outcome.standard, outcome.findings, outcome.standard.ruleTexts(toolContext));
      counts[outcome.standard.id] = outcome.findings.length;
      output.appendLine(`[${outcome.standard.displayName}] ${path.basename(document.fileName)}: ${outcome.findings.length} finding(s)`);
    }
    statusBar.update(enabled, counts, problem);
    if (problem && !quiet) {
      void vscode.window.showWarningMessage(`HAN Coding Standards: ${problem}`, 'Show log').then((choice) => {
        if (choice) {
          output.show();
        }
      });
    }
  };

  const scheduleCheck = (document: vscode.TextDocument) => {
    const key = document.uri.toString();
    clearTimeout(pending.get(key));
    pending.set(key, setTimeout(() => {
      pending.delete(key);
      void checkDocument(document, true);
    }, 150));
  };

  context.subscriptions.push(
    publisher,
    statusBar,
    output,
    vscode.languages.registerHoverProvider(LANGUAGES, new RuleHoverProvider(publisher, ruleTextsFor)),
    vscode.languages.registerCodeActionsProvider(LANGUAGES, new RuleCodeActionProvider(), {
      providedCodeActionKinds: RuleCodeActionProvider.kinds,
    }),
    vscode.workspace.onDidSaveTextDocument((doc) => {
      if (settings.runOn !== 'manual') {
        scheduleCheck(doc);
      }
    }),
    vscode.workspace.onDidOpenTextDocument((doc) => {
      if (settings.runOn === 'open-and-save') {
        scheduleCheck(doc);
      }
    }),
    vscode.workspace.onDidCloseTextDocument((doc) => publisher.clear(doc.uri)),
    vscode.workspace.onDidChangeConfiguration((e) => {
      if (Settings.affects(e) && vscode.window.activeTextEditor) {
        void checkDocument(vscode.window.activeTextEditor.document, true);
      }
    }),
    vscode.commands.registerCommand('hanCodingStandards.checkFile', () => {
      const editor = vscode.window.activeTextEditor;
      if (editor) {
        void checkDocument(editor.document);
      }
    }),
    vscode.commands.registerCommand('hanCodingStandards.checkFolder', async () => {
      const files = await vscode.workspace.findFiles(SOURCE_GLOB, '**/{build,node_modules,.venv,venv,.git}/**', settings.maxFilesPerFolderCheck);
      await vscode.window.withProgress(
        { location: vscode.ProgressLocation.Notification, title: 'HAN Coding Standards', cancellable: true },
        async (progress, token) => {
          let n = 0;
          for (const uri of files) {
            if (token.isCancellationRequested) {
              break;
            }
            progress.report({ message: `${++n}/${files.length} ${path.basename(uri.fsPath)}`, increment: 100 / files.length });
            const doc = await vscode.workspace.openTextDocument(uri);
            await checkDocument(doc, true);
          }
        },
      );
      void vscode.commands.executeCommand('workbench.actions.view.problems');
    }),
    vscode.commands.registerCommand('hanCodingStandards.toggleStandard', async () => {
      const enabled = new Set(settings.enabledStandards);
      const picks = await vscode.window.showQuickPick(
        registry.all().map((s) => ({ label: s.displayName, id: s.id, picked: enabled.has(s.id) })),
        { canPickMany: true, title: 'HAN Coding Standards: which standards should run?' },
      );
      if (picks) {
        await settings.setEnabledStandards(picks.map((p) => p.id));
      }
    }),
    vscode.commands.registerCommand('hanCodingStandards.clear', () => {
      publisher.clear();
      statusBar.update(settings.enabledStandards);
    }),
    vscode.commands.registerCommand('hanCodingStandards.ignoreRule', async (standard: StandardId, ruleId: string) => {
      await settings.ignoreRule(standard, ruleId);
    }),
    vscode.commands.registerCommand('hanCodingStandards.openRule', async (standard: StandardId, ruleId: string) => {
      const location = ruleTextsFor(standard)?.locate(ruleId);
      if (!location) {
        void vscode.window.showInformationMessage(`No document location known for ${standard.toUpperCase()} rule ${ruleId}.`);
        return;
      }
      const doc = await vscode.workspace.openTextDocument(location.file);
      const editor = await vscode.window.showTextDocument(doc, { preview: true });
      const pos = new vscode.Position(Math.max(0, location.line - 1), 0);
      editor.revealRange(new vscode.Range(pos, pos), vscode.TextEditorRevealType.AtTop);
      editor.selection = new vscode.Selection(pos, pos);
    }),
  );

  statusBar.update(settings.enabledStandards);
  if (settings.runOn === 'open-and-save') {
    for (const doc of vscode.workspace.textDocuments) {
      scheduleCheck(doc);
    }
  }
}

export function deactivate(): void {
  // disposables are released through context.subscriptions
}
