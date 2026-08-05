'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { DATA_DIR, INPUT_DIR, OUTPUT_DIR } = require('./config');
const { DataRepository } = require('./data_repository');
const { VerifierAgent } = require('./agents/verifier_agent');

function main() {
  const repository = new DataRepository(DATA_DIR);
  const verifier = new VerifierAgent(repository);
  const expected = fs.readdirSync(INPUT_DIR).filter((name) => /^EC_\d{3}\.json$/.test(name)).sort();
  const actual = fs.readdirSync(OUTPUT_DIR).filter((name) => /^EC_\d{3}\.json$/.test(name)).sort();
  if (JSON.stringify(expected) !== JSON.stringify(actual)) {
    throw new Error(`Output file set mismatch: expected ${expected.length}, found ${actual.length}`);
  }
  for (const name of expected) {
    const input = JSON.parse(fs.readFileSync(path.join(INPUT_DIR, name), 'utf8'));
    const output = JSON.parse(fs.readFileSync(path.join(OUTPUT_DIR, name), 'utf8'));
    verifier.execute({ input, output });
  }
  process.stdout.write(`Validation passed for ${actual.length} output files.\n`);
}

try {
  main();
} catch (error) {
  process.stderr.write(`${error.stack ?? error.message}\n`);
  process.exitCode = 1;
}

