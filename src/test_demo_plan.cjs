const test = require('node:test');
const assert = require('node:assert/strict');
const { trafficEstimate } = require('./static/demo-plan.js');

test('traffic estimate reports packet receipt ratio without inventing application payload', () => {
  const result = trafficEstimate('100', '95', '10', '');
  assert.equal(result.deliveryPercent, 95);
  assert.equal(result.payloadBytesPerSecond, null);
});

test('traffic estimate reports a defined payload rate and rejects impossible counts', () => {
  const result = trafficEstimate('100', '95', '10', '6');
  assert.equal(result.deliveryPercent, 95);
  assert.equal(result.payloadBytesPerSecond, 57);
  assert.equal(trafficEstimate('10', '11', '1', '6'), null);
  assert.equal(trafficEstimate('0', '0', '1', '6'), null);
});
