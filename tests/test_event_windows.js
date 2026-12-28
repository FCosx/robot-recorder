const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
for (const file of ['../index.html', '../lora/remote.html']) {
  const page = path.join(__dirname,file);
  if (!fs.existsSync(page)) continue; // Public client repository ships only the remote.
  const html = fs.readFileSync(page,'utf8');
  const nodes = {};
  const el = id => nodes[id] ??= {style:{setProperty(){}},dataset:{}};
  for (const side of ['before','after']) {
    const select = html.split('<select id="event-'+side+'"')[1].split('</select>')[0];
    const options = [...select.matchAll(/<option value="(\d+)"( selected)?>/g)];
    assert.deepEqual(options.map(m=>Number(m[1])),[5,10,15,20,30,40]);
    assert.deepEqual(options.filter(m=>m[2]).map(m=>m[1]),[side==='before'?'5':'10']);
  }
  const render = vm.runInNewContext('('+html.match(/function renderEventWindow\(\) \{[^]*?\n    \}/)[0]+')',{el,$:el});
  for(const n of [30,40,20,15,10,5]) {
    el('event-before').value=n;
    el('event-after').value=40;
    render();
    assert.equal(el('event-duration').textContent,(n+40)+' s total');
    const warning=el('event-rate-warning');
    assert.equal(warning.hidden,n<30);
    if(n>=30)assert.ok(warning.textContent.includes((n===30?68:51)+' MiB/s'));
  }
}
