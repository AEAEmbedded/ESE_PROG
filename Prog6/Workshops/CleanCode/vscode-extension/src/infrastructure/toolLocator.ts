import * as fs from 'fs';
import * as path from 'path';
import { ToolContext } from '../domain/codingStandard';

const MARKERS = [
  path.join('MISRA_CPP_23', 'MisraChecker', 'misra_cpp_checker_complete.py'),
  path.join('JSF', 'jsf_av_checker.py'),
];

function hasCheckers(dir: string): boolean {
  return MARKERS.every((m) => fs.existsSync(path.join(dir, m)));
}

/** Resolves the workshop root: explicit setting, then upwards from the file, then the bundled copy. */
export function findWorkshopRoot(filePath: string, configured: string, bundledRoot: string): string | undefined {
  if (configured && hasCheckers(configured)) {
    return configured;
  }
  let dir = path.dirname(filePath);
  for (let i = 0; i < 12; i++) {
    if (hasCheckers(dir)) {
      return dir;
    }
    const parent = path.dirname(dir);
    if (parent === dir) {
      break;
    }
    dir = parent;
  }
  return hasCheckers(bundledRoot) ? bundledRoot : undefined;
}

/** Resolves the Python interpreter: explicit setting, workspace .venv, then python3 / python. */
export function findPython(configured: string, workspaceFolders: readonly string[]): string {
  if (configured) {
    return configured;
  }
  const candidates = workspaceFolders.flatMap((f) => [
    path.join(f, '.venv', 'bin', 'python'),
    path.join(f, '.venv', 'Scripts', 'python.exe'),
    path.join(f, 'venv', 'bin', 'python'),
    path.join(f, 'venv', 'Scripts', 'python.exe'),
  ]);
  const venv = candidates.find((c) => fs.existsSync(c));
  if (venv) {
    return venv;
  }
  return process.platform === 'win32' ? 'python' : 'python3';
}

export function makeToolContext(pythonPath: string, workshopRoot: string): ToolContext {
  return { pythonPath, workshopRoot };
}
