'use strict';

const { MODEL } = require('../config');

class LlmAuditorAgent {
  constructor(apiKey) {
    this.name = 'LlmAuditorAgent';
    this.apiKey = apiKey;
  }

  async execute(output) {
    if (!this.apiKey) throw new Error(`${MODEL.apiKeyEnvironmentVariable} is required for --llm-audit`);
    const response = await fetch(`${MODEL.baseUrl}/chat/completions`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${this.apiKey}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        model: MODEL.name,
        temperature: 0.01,
        max_completion_tokens: 120,
        messages: [
          {
            role: 'system',
            content: 'You audit an EC_POLICY_V2 result. Return compact JSON only: {"verdict":"pass|review","note":"..."}. Never invent evidence.'
          },
          { role: 'user', content: JSON.stringify(output) }
        ]
      })
    });
    if (!response.ok) throw new Error(`Groq API ${response.status}: ${await response.text()}`);
    const payload = await response.json();
    return {
      model: payload.model ?? MODEL.name,
      audit: payload.choices?.[0]?.message?.content ?? '',
      usage: payload.usage ?? null
    };
  }
}

module.exports = { LlmAuditorAgent };

