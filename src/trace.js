'use strict';

class TraceCollector {
  constructor(runId) {
    this.runId = runId;
    this.events = [];
  }

  record(event) {
    this.events.push({
      timestamp: new Date().toISOString(),
      run_id: this.runId,
      ...event
    });
  }

  toJsonLines() {
    return `${this.events.map((event) => JSON.stringify(event)).join('\n')}\n`;
  }
}

module.exports = { TraceCollector };

