'use strict';
// Retry read-only discovery calls, never automatically repeat planning POSTs.
async function requestJSON(path, options = {}) {
  const readOnly = !options.method || options.method.toUpperCase() === 'GET';
  const attempts = readOnly ? 3 : 1;
  for (let attempt = 0; attempt < attempts; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), readOnly ? 45000 : 180000);
    let retryable = true;
    try {
      const response = await fetch(path, {...options, signal: controller.signal});
      retryable = [429, 502, 503, 504].includes(response.status);
      let raw;
      try { raw = await response.text(); } catch (error) { retryable = true; throw error; }
      let data;
      try { data = JSON.parse(raw); } catch (_) {
        retryable = retryable || response.ok;
        throw new Error(`Server returned an incomplete or non-JSON response (HTTP ${response.status}). Please retry shortly.`);
      }
      if (!data || typeof data !== 'object' || Array.isArray(data)) {
        retryable = response.ok || retryable;
        throw new Error('Server returned an unexpected response. Please retry shortly.');
      }
      if (retryable && attempt + 1 < attempts) throw new Error(`Service temporarily unavailable (HTTP ${response.status}).`);
      return {ok: response.ok, status: response.status, json: async () => data};
    } catch (error) {
      if (!retryable || attempt + 1 === attempts) {
        if (error.name === 'AbortError') throw new Error('The server took too long to respond. Please retry shortly.');
        if (error instanceof TypeError) throw new Error('Connection to the planning service was interrupted. Please retry shortly.');
        throw error;
      }
    } finally { clearTimeout(timer); }
    await new Promise(resolve => setTimeout(resolve, 500 * (attempt + 1)));
  }
}
if (typeof module !== 'undefined') module.exports = {requestJSON};
