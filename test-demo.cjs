'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const nodes = {};
function element() { return { textContent:'', value:'', children:[], handlers:{}, disabled:false, classList:{toggle(){},add(){},remove(){}}, setAttribute(){}, append(...x){this.children.push(...x)}, replaceChildren(){this.children=[]}, addEventListener(k,f){this.handlers[k]=f}, focus(){}, reset(){nodes.title.value='';nodes.description.value=''} }; }
const document = { getElementById(id) { return nodes[id] ||= element(); }, createElement(){return element()} };
let stored = null;
const localStorage = {getItem(){return stored},setItem(key,v){stored=v}};
const ctx={document,localStorage,confirm:()=>true,Date,Math,JSON,Array,String};
vm.runInNewContext(fs.readFileSync(__dirname+'/app.js','utf8'),ctx);
assert.equal(nodes['request-list'].children.length,1);
document.getElementById('title').value='Freigabe'; document.getElementById('description').value='Beschreiben';
nodes['request-form'].handlers.submit({preventDefault(){},target:nodes['request-form']});
assert.equal(JSON.parse(stored).length,2);
assert.equal(nodes['detail-title'].textContent,'Freigabe');
nodes.review.handlers.click(); assert.equal(JSON.parse(stored)[0].status,'Prüfung vorgemerkt · Demo');
assert(nodes.feedback.textContent.includes('nicht benachrichtigt'));
nodes.reset.handlers.click(); assert.equal(JSON.parse(stored).length,1);
console.log('Demo geprüft: Anfrage speichern, auswählen, Prüfung vormerken, zurücksetzen.');
