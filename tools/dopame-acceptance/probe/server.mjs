export default {
  fetch(request) {
    if (request.method === 'POST' && new URL(request.url).pathname === '/probe-ready') {
      return new Response('<!doctype html><title>November Probe</title><p id="payload">Local payload</p>', {
        headers: { 'content-type': 'text/html; charset=utf-8' },
      });
    }
    return new Response('Not found', { status: 404 });
  },
};
