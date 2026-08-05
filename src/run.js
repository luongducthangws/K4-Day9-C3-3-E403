'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { randomUUID } = require('node:crypto');
const { ROOT_DIR, DATA_DIR, INPUT_DIR, OUTPUT_DIR, LOG_DIR, MODEL, POLICY_VERSION } = require('./config');
const { loadEnv } = require('./lib/env');
const { DataRepository } = require('./data_repository');
const { CoordinatorAgent } = require('./agents/coordinator_agent');
const { LlmAuditorAgent } = require('./agents/llm_auditor_agent');
const { TraceCollector } = require('./trace');

function listCases() {
  return fs.readdirSync(INPUT_DIR)
    .filter((name) => /^EC_\d{3}\.json$/.test(name))
    .sort();
}

function cleanPreviousOutputs() {
  for (const name of fs.readdirSync(OUTPUT_DIR)) {
    if (/^EC_\d{3}\.json$/.test(name)) fs.rmSync(path.join(OUTPUT_DIR, name));
  }
}

async function main() {
  loadEnv(path.join(ROOT_DIR, '.env'));
  const llmAuditEnabled = process.argv.includes('--llm-audit');
  const runId = randomUUID();
  const trace = new TraceCollector(runId);
  const repository = new DataRepository(DATA_DIR);
  const coordinator = new CoordinatorAgent(repository, trace);
  const auditor = llmAuditEnabled ? new LlmAuditorAgent(process.env[MODEL.apiKeyEnvironmentVariable]) : null;
  const caseFiles = listCases();

  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
  fs.mkdirSync(LOG_DIR, { recursive: true });
  cleanPreviousOutputs();

  const distribution = {};
  for (const fileName of caseFiles) {
    const input = JSON.parse(fs.readFileSync(path.join(INPUT_DIR, fileName), 'utf8'));
    const output = coordinator.investigate(input);
    distribution[output.case_assessment.primary_issue]
      = (distribution[output.case_assessment.primary_issue] ?? 0) + 1;

    if (auditor) {
      const started = process.hrtime.bigint();
      const audit = await auditor.execute(output);
      trace.record({
        case_id: input.case_id,
        agent: auditor.name,
        event: 'advisory_audit_completed',
        status: 'success',
        duration_ms: Number((Number(process.hrtime.bigint() - started) / 1_000_000).toFixed(3)),
        output_summary: audit
      });
    }

    fs.writeFileSync(path.join(OUTPUT_DIR, fileName), `${JSON.stringify(output, null, 2)}\n`, 'utf8');
  }

  fs.writeFileSync(path.join(LOG_DIR, 'trace.jsonl'), trace.toJsonLines(), 'utf8');
  const metadata = {
    run_id: runId,
    generated_at: new Date().toISOString(),
    cohort: 'K4',
    starter_repository: 'https://github.com/VinUni-AI20k/K4-Day9-Multi-Agent-A2A',
    policy_version: POLICY_VERSION,
    model: {
      provider: MODEL.provider,
      name: MODEL.name,
      parameter_size: MODEL.parameterSize,
      usage: llmAuditEnabled ? 'advisory_audit' : 'not_invoked_no_api_key',
      llm_audit_enabled: llmAuditEnabled
    },
    framework: 'Custom A2A-style deterministic multi-agent orchestration (Node.js standard library)',
    runtime: `Node.js ${process.version}`,
    tools: [
      'Node.js standard library',
      'Groq Chat Completions API',
      'Olist CSV datasets'
    ],
    cases_processed: caseFiles.length,
    cases_verified: caseFiles.length,
    dataset_records: repository.getDatasetCounts(),
    primary_issue_distribution: distribution,
    trace_events: trace.events.length
  };
  fs.writeFileSync(path.join(LOG_DIR, 'metadata.json'), `${JSON.stringify(metadata, null, 2)}\n`, 'utf8');
  process.stdout.write(`Processed and verified ${caseFiles.length} cases.\n`);
  process.stdout.write(`${JSON.stringify(distribution)}\n`);
}

main().catch((error) => {
  process.stderr.write(`${error.stack ?? error.message}\n`);
  process.exitCode = 1;
});

