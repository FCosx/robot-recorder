// Exercise the actual scan widget in both pages, including stale results.
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');

async function test(file) {
  const html = fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
  const script = html.split('<script data-shared="domain-scan">')[1].split('</script>')[0];
  const field = {value:'33', addEventListener() {}};
  const applied = [];
  const apply = {
    addEventListener(_, callback) { this.clear = callback; },
    click() { this.clear(); applied.push(field.value); }
  };
  const scan = {setAttribute() {}};
  const results = {
    children:[], replaceChildren() { this.children = []; },
    querySelectorAll() { return this.children.filter(n => n.onclick); },
    append(node) { this.children.push(node); }
  };
  const nodes = {'scan-domains':scan, 'domain-results':results, 'apply-domain':apply};
  const context = {
    document:{getElementById:id=>nodes[id], querySelector:()=>field, createElement:()=>({})},
    performance:{now:()=>0}, AbortSignal:{timeout:()=>null},
    fetch:async()=>({ok:true,json:async()=>({state:'complete',domains:[0,43]})})
  };
  vm.runInNewContext(script,context);
  const robot={connected:true,revision:4};
  context.snapDomainScan.update(robot,true,false);
  await scan.onclick();
  assert.deepEqual(applied,[]);
  const [select, stale] = results.querySelectorAll();
  select.onclick();
  assert.equal(results.hidden,true);
  stale.onclick();
  assert.deepEqual(applied,['0']);
  await scan.onclick();
  const old = results.querySelectorAll()[1];
  context.snapDomainScan.update({...robot,revision:5},true,false);
  old.onclick();
  assert.deepEqual(applied,['0']);
  await scan.onclick();
  const busy = results.querySelectorAll()[1];
  context.snapDomainScan.update(robot,false,true);
  busy.onclick();
  assert.deepEqual(applied,['0']);
}
Promise.all(['index.html','lora/remote.html'].filter(f=>fs.existsSync(path.join(__dirname,'..',f))).map(test))
  .then(()=>console.log('Available UI domain scan selection checks passed.'))
  .catch(error=>{ console.error(error); process.exitCode=1; });
