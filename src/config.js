'use strict';

const path = require('node:path');

const ROOT_DIR = path.resolve(__dirname, '..');

module.exports = Object.freeze({
  ROOT_DIR,
  DATA_DIR: path.join(ROOT_DIR, 'data'),
  INPUT_DIR: path.join(ROOT_DIR, 'input'),
  OUTPUT_DIR: path.join(ROOT_DIR, 'output'),
  LOG_DIR: path.join(ROOT_DIR, 'logging'),
  POLICY_VERSION: 'EC_POLICY_V2',
  MODEL: Object.freeze({
    provider: 'Groq',
    name: 'llama-3.1-8b-instant',
    parameterSize: '8B',
    apiKeyEnvironmentVariable: 'GROQ_API_KEY',
    baseUrl: 'https://api.groq.com/openai/v1'
  }),
  LIMITS: Object.freeze({
    orderIds: 5,
    itemIds: 5,
    sellerIds: 3,
    paymentIds: 5,
    relatedOrderIds: 5,
    productIds: 5,
    categoryNames: 5,
    rootCauses: 3,
    responsibleParties: 3,
    evidenceIds: 20,
    resolutionActions: 5
  })
});

