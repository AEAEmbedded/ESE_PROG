import { execFile } from 'child_process';
import { Command } from '../domain/codingStandard';

export interface ProcessResult {
  readonly stdout: string;
  readonly stderr: string;
  readonly exitCode: number | null;
}

/** Abstraction over child processes so CheckService can be tested with a fake runner. */
export interface ProcessRunner {
  run(command: Command, timeoutMs?: number): Promise<ProcessResult>;
}

export class ChildProcessRunner implements ProcessRunner {
  run(command: Command, timeoutMs = 30000): Promise<ProcessResult> {
    return new Promise((resolve) => {
      execFile(
        command.executable,
        [...command.args],
        { cwd: command.cwd, timeout: timeoutMs, maxBuffer: 16 * 1024 * 1024, windowsHide: true },
        (error, stdout, stderr) => {
          const code = error && typeof (error as NodeJS.ErrnoException).code === 'number'
            ? ((error as NodeJS.ErrnoException).code as unknown as number)
            : error ? 1 : 0;
          if (error && (error as NodeJS.ErrnoException).code === 'ENOENT') {
            resolve({ stdout: '', stderr: `cannot start ${command.executable}: ${error.message}`, exitCode: 127 });
            return;
          }
          resolve({ stdout: String(stdout ?? ''), stderr: String(stderr ?? ''), exitCode: code });
        },
      );
    });
  }
}
