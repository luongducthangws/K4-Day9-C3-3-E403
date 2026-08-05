'use strict';

function unique(values) {
  return [...new Set(values)];
}

function roundMoney(value) {
  return Number((value + Number.EPSILON).toFixed(2));
}

function roundHours(value) {
  return Number(value.toFixed(2));
}

function hoursBetween(laterTimestamp, earlierTimestamp) {
  if (!laterTimestamp || !earlierTimestamp) return null;
  const later = Date.parse(`${laterTimestamp.replace(' ', 'T')}Z`);
  const earlier = Date.parse(`${earlierTimestamp.replace(' ', 'T')}Z`);
  if (!Number.isFinite(later) || !Number.isFinite(earlier)) return null;
  return roundHours((later - earlier) / 3_600_000);
}

function asNumber(value) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) throw new Error(`Invalid numeric value: ${value}`);
  return parsed;
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

module.exports = { unique, roundMoney, roundHours, hoursBetween, asNumber, assert };

