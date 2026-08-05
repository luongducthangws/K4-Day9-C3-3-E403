'use strict';

const { MODEL } = require('../config');

class LlmAuditorAgent {
  constructor(apiKey) {
    this.name = 'LlmAuditorAgent';
    this.apiKey = apiKey;
  }

  async execute(output) {
    if (!this.apiKey) throw new Error(`${MODEL.apiKeyEnvironmentVariable} is required for --llm-audit`);
    const requestBody = JSON.stringify({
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
    });

    for (let attempt = 1; attempt <= 20; attempt += 1) {
      const response = await fetch(`${MODEL.baseUrl}/chat/completions`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${this.apiKey}`,
          'Content-Type': 'application/json'
        },
        body: requestBody
      });
      if (response.ok) {
        const payload = await response.json();
        return {
          model: payload.model ?? MODEL.name,
          audit: payload.choices?.[0]?.message?.content ?? '',
          usage: payload.usage ?? null,
          attempts: attempt
        };
      }

      const errorBody = await response.text();
      if (response.status !== 429 || attempt === 20) {
        throw new Error(`Groq API ${response.status}: ${errorBody}`);
      }
      const retryHeaderSeconds = Number(response.headers.get('retry-after'));
      const messageSeconds = Number(errorBody.match(/try again in ([\d.]+)s/i)?.[1]);
      const waitSeconds = Number.isFinite(retryHeaderSeconds)
        ? retryHeaderSeconds
        : (Number.isFinite(messageSeconds) ? messageSeconds : 10);
      await new Promise((resolve) => setTimeout(resolve, Math.ceil(waitSeconds * 1_000) + 500));
    }

    throw new Error('Groq audit retry loop ended unexpectedly');
  }
}

module.exports = { LlmAuditorAgent };
