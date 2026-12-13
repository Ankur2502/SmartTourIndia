const {test} = require('node:test');
const assert = require('node:assert/strict');
const {requestJSON} = require('../frontend/api.js');
test('empty POST response is friendly and never retried', async () => {
  let calls=0; global.fetch=async()=>{calls++;return new Response('',{status:502});};
  await assert.rejects(requestJSON('/test',{method:'POST'}), /incomplete or non-JSON/); assert.equal(calls,1);
});
test('GET retries temporary failure', async () => {
  let calls=0; global.fetch=async()=>++calls===1?new Response('',{status:503}):new Response('{"status":"ok"}');
  assert.equal((await (await requestJSON('/test')).json()).status,'ok'); assert.equal(calls,2);
});
test('structured validation error preserved', async () => {
  global.fetch=async()=>new Response('{"detail":[{"msg":"invalid"}]}',{status:422});
  const r=await requestJSON('/test',{method:'POST'}); assert.equal(r.ok,false); assert.equal((await r.json()).detail[0].msg,'invalid');
});
test('network failure is friendly', async()=>{global.fetch=async()=>{throw new TypeError('fetch failed');}; await assert.rejects(requestJSON('/test',{method:'POST'}),/interrupted/);});
