// Inspect installed packages without loading any package code. npm can resolve
// different transitive versions when it installs the tarball into a fresh prefix.
const fs = require('node:fs');
const path = require('node:path');
const [prefix, destination] = process.argv.slice(2);
const packages = [];
function walk(directory) {
  if (!fs.existsSync(directory)) return;
  for (const item of fs.readdirSync(directory, { withFileTypes: true })) {
    if (item.name.startsWith('.')) continue;
    if (item.isSymbolicLink()) throw new Error('Unexpected linked installer dependency');
    if (!item.isDirectory()) continue;
    const root = path.join(directory, item.name);
    if (item.name.startsWith('@')) {
      walk(root);
      continue;
    }
    const { name, version } = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));
    if (!name || !version) throw new Error('Missing installed package identity');
    packages.push({ name, version });
    walk(path.join(root, 'node_modules'));
  }
}
walk(path.join(prefix, 'node_modules'));
if (!packages.some(pkg => pkg.name === '@tuned-tensor/cli')) throw new Error('Missing CLI');
fs.writeFileSync(destination, JSON.stringify({ node: process.versions.node, packages }));
