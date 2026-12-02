import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as fs from 'fs';
import * as os from 'os';
import * as path from 'path';
import { parseCheckerJson } from '../standards/jsonOutputParser';
import { JsfRuleTextSource } from '../standards/jsfRuleTextSource';
import { MisraRuleTextSource } from '../standards/misraRuleTextSource';
import { CheckService } from '../application/checkService';
import { MisraStandard } from '../standards/misraStandard';
import { JsfStandard } from '../standards/jsfStandard';
import { StandardRegistry } from '../standards/standardRegistry';
import { ProcessRunner } from '../infrastructure/processRunner';

test('parseCheckerJson maps the shared schema and tolerates a noisy prefix', () => {
  const stdout = 'Loaded 146 rules\n{"tool":"misra-cpp-2023","file":"a.cpp","findings":[' +
    '{"rule":"8.2.5","category":"Required","severity":"warning","line":197,"column":1,"message":"reinterpret_cast","headline":"no reinterpret_cast"},' +
    '{"rule":"11.6.2","category":"Mandatory","severity":"error","line":3,"message":"read before set"}]}';
  const findings = parseCheckerJson(stdout, 'misra', 'fallback.cpp');
  assert.equal(findings.length, 2);
  assert.equal(findings[0].ruleId, '8.2.5');
  assert.equal(findings[0].file, 'a.cpp');
  assert.equal(findings[1].severity, 'error');
  assert.equal(findings[1].headline, '');
});

test('parseCheckerJson returns [] on garbage and unknown severities fall back to warning', () => {
  assert.deepEqual(parseCheckerJson('no json here', 'jsf', 'x.cpp'), []);
  const f = parseCheckerJson('{"findings":[{"rule":"59","category":"shall","severity":"odd","line":1,"message":"m"}]}', 'jsf', 'x.cpp');
  assert.equal(f[0].severity, 'warning');
  assert.equal(f[0].file, 'x.cpp');
});

function tempWorkshop(): string {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'han-ws-'));
  fs.mkdirSync(path.join(root, 'JSF'), { recursive: true });
  fs.mkdirSync(path.join(root, 'MISRA_CPP_23', 'MisraChecker'), { recursive: true });
  fs.mkdirSync(path.join(root, 'MISRA_CPP_23', 'MISRA Rules'), { recursive: true });
  fs.writeFileSync(path.join(root, 'JSF', 'JSF-AV-rules.md'),
    '# JSF\n\n### 4.24 Flow Control Structures\n\n##### AV Rule 189 (MISRA Rule 56)\n\nThe goto statement shall not be used.\n\n**Rationale:** Readability.\n\n##### AV Rule 190\n\nThe continue statement shall not be used.\n');
  fs.writeFileSync(path.join(root, 'MISRA_CPP_23', 'MisraChecker', 'misra_rules.txt'),
    'Rule 8.2.5\n----\nCategory: Required\nHeadline: reinterpret_cast shall not be used\n\nRule 9.6.1\n----\nCategory: Advisory\nHeadline: The goto statement should not be used\n');
  fs.writeFileSync(path.join(root, 'MISRA_CPP_23', 'MISRA Rules', 'MISRA_CPP_2023.md'),
    'index\nRule 8.2.5   reinterpret_cast shall not be used   97\n\n Rule 8.2.5       reinterpret_cast shall not be used\n Category Required\n Analysis Decidable\n Rationale\n Using reinterpret_cast is unsafe because it bypasses the type system.\n Example\n x\n');
  return root;
}

test('JsfRuleTextSource reads headline, type and location from the markdown', () => {
  const root = tempWorkshop();
  const src = new JsfRuleTextSource(root);
  const r = src.getRule('189');
  assert.ok(r);
  assert.equal(r.headline, 'The goto statement shall not be used.');
  assert.equal(r.category, 'shall');
  assert.ok(r.text?.includes('Readability'));
  assert.equal(src.locate('189')?.line, 5);
  assert.equal(src.getRule('999'), undefined);
});

test('MisraRuleTextSource combines rules.txt headline with the rationale and skips index lines', () => {
  const root = tempWorkshop();
  const src = new MisraRuleTextSource(root);
  const r = src.getRule('8.2.5');
  assert.ok(r);
  assert.equal(r.category, 'Required');
  assert.equal(r.headline, 'reinterpret_cast shall not be used');
  assert.ok(r.text?.includes('bypasses the type system'));
  assert.equal(src.locate('8.2.5')?.line, 4);
  assert.equal(src.getRule('9.6.1')?.category, 'Advisory');
});

test('CheckService runs every selected strategy, filters ignored rules and reports a missing interpreter', async () => {
  const calls: string[][] = [];
  const fakeRunner: ProcessRunner = {
    async run(command) {
      calls.push([command.executable, ...command.args]);
      if (command.args.some((a) => a.includes('jsf_av_checker'))) {
        return { stdout: '{"findings":[{"rule":"59","category":"shall","severity":"error","line":2,"message":"braces"},{"rule":"209","category":"shall","severity":"error","line":3,"message":"int"}]}', stderr: '', exitCode: 0 };
      }
      return { stdout: '', stderr: 'cannot start python3', exitCode: 127 };
    },
  };
  const registry = new StandardRegistry().register(new MisraStandard()).register(new JsfStandard());
  const service = new CheckService(fakeRunner);
  const outcomes = await service.check({
    file: '/tmp/x.cpp',
    standards: registry.select(['misra', 'jsf']),
    context: { pythonPath: 'python3', workshopRoot: '/ws' },
    settings: { jsfSkipStyle: true },
    ignoredRules: { jsf: ['209'] },
  });
  assert.equal(outcomes.length, 2);
  assert.ok(outcomes[0].error?.includes('cannot start'));
  assert.equal(outcomes[1].findings.length, 1);
  assert.equal(outcomes[1].findings[0].ruleId, '59');
  assert.ok(calls[1].includes('--skip-style'));
  assert.ok(calls[1].includes('--json'));
});

test('StandardRegistry.select ignores unknown ids and keeps order', () => {
  const registry = new StandardRegistry().register(new JsfStandard()).register(new MisraStandard());
  assert.deepEqual(registry.select(['misra', 'nope', 'jsf']).map((s) => s.id), ['misra', 'jsf']);
});
