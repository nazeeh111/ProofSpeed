// Exercise every generated record and UI selection without network or a browser.
import {readFileSync} from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";

const html = readFileSync(process.argv[2], "utf8");
const script = html.match(/<script>([\s\S]+)<\/script>/)?.[1];
assert(script);
class Option {
  constructor(text, value, original, selected) {
    Object.assign(this, {text, value, original, selected});
  }
}
class Control {
  constructor(view) {
    this.dataset = {view};
    this.value = "";
    this.innerHTML = "";
    this.textContent = "";
  }
  replaceChildren(...options) {
    this.options = options;
    this.length = options.length;
    this.value = options.find(o => o.selected)?.value;
  }
  setAttribute(name, value) { this[name] = value; }
  querySelectorAll() { return Array.from({length: 5}, () => ({})); }
  focus() {}
}
const ids = new Map([...html.matchAll(/\bid="([^"]+)"/g)].map(([,id])=>[id,new Control()]));
const tabs = ["time","memory","size"].map(n=>new Control(n));
const document = {
  getElementById: id => ids.get(id),
  querySelectorAll: key => {
    assert.equal(key, ".tabs button");
    return tabs;
  },
};
const context = vm.createContext({document, Option});
vm.runInContext(script, context);
assert.equal(vm.runInContext("delta(diff(209639, 209640))", context), "+0.0005%");
assert.equal(vm.runInContext("delta(diff(1000000000, 999999999))", context), "≈0%");
assert.equal(vm.runInContext("delta(diff(0, 100))", context), "—");
assert.equal(vm.runInContext("delta(diff(400, 100))", context), "−75.0%");
const rows = vm.runInContext("records", context);
for (const [n, row] of rows.entries()) {
  const click = {target: {closest: () => ({dataset:{id:n}})}};
  ids.get("comparisons").onclick(click);
  for (const [control, key] of [["project","case"],["run","revision"],["method","method"]]) {
    assert.equal(ids.get(control).value, row[key]);
    ids.get(control).onchange();
  }
  for (const tab of tabs) {
    tab.onclick();
    assert.equal(tab["aria-pressed"], "true");
    assert.equal(ids.get("name").textContent, row.module);
    const rendered = [...ids.values()].map(c => c.textContent + c.innerHTML).join("");
    assert(!/undefined|NaN|Infinity/.test(rendered), row.record);
    assert(rendered.includes(row.record));
    if(row.sourceTrace){
      const trace=row.sourceTrace;
      assert(rendered.includes("Original proof costs"));
      assert(rendered.includes(trace.record));
      for(const r of trace.rows){
        assert(rendered.includes(trace.source+(r.line?"#L"+r.line:"")));
        assert(rendered.includes(r.allocations.toLocaleString("en-US")+" allocations"));
      }
    }
    if (row.run === "49012683659") {
      assert.match(ids.get("finding").textContent, /802 of 803 modules.*withheld/);
    }
    assert(ids.get("metrics").innerHTML.includes("<tr>"));
  }
}
console.log("PASS", rows.length, "records in all three views");
