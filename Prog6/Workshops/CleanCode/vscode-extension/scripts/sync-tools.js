// Copies the Python checkers and rule documents from the workshop into tools/ so the .vsix is
// self-contained. Run from the extension directory; the workshop root is ../ (CleanCode) unless
// HAN_WORKSHOP_ROOT is set.
const fs = require('fs');
const path = require('path');

const root = process.env.HAN_WORKSHOP_ROOT || path.resolve(__dirname, '..', '..');
const target = path.resolve(__dirname, '..', 'tools');
const files = [
  ['MISRA_CPP_23/MisraChecker/misra_cpp_checker_complete.py', 'MISRA_CPP_23/MisraChecker/misra_cpp_checker_complete.py'],
  ['MISRA_CPP_23/MisraChecker/misra_rules.txt', 'MISRA_CPP_23/MisraChecker/misra_rules.txt'],
  ['MISRA_CPP_23/MISRA Rules/MISRA_CPP_2023.md', 'MISRA_CPP_23/MISRA Rules/MISRA_CPP_2023.md'],
  ['JSF/jsf_av_checker.py', 'JSF/jsf_av_checker.py'],
  ['JSF/JSF-AV-rules.md', 'JSF/JSF-AV-rules.md'],
];
let copied = 0;
for (const [src, dst] of files) {
  const from = path.join(root, src);
  if (!fs.existsSync(from)) {
    console.warn(`sync-tools: missing ${from}`);
    continue;
  }
  const to = path.join(target, dst);
  fs.mkdirSync(path.dirname(to), { recursive: true });
  fs.copyFileSync(from, to);
  copied++;
}
console.log(`sync-tools: copied ${copied}/${files.length} files from ${root} to ${target}`);
