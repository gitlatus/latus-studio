'use strict';
const storageKey = 'latus-studio-demo-v1';
const example = { id: 'example', title: 'Projektbudget im Blick behalten', description: 'Wir möchten frühzeitig sehen, wenn ein Projekt sein Stundenbudget erreicht und zusätzlicher Aufwand durch neue Anforderungen entsteht.', status: 'Entwurf · Demo' };
const el = id => document.getElementById(id);
let requests;
try { const parsed = JSON.parse(localStorage.getItem(storageKey)); requests = Array.isArray(parsed) ? parsed : [example]; } catch { requests = [example]; }
let selected = requests.length ? requests[0].id : null;
function save() { try { localStorage.setItem(storageKey, JSON.stringify(requests)); return true; } catch { el('feedback').textContent = 'Speichern ist in diesem Browser nicht möglich. Die Daten bleiben nur bis zum Schliessen erhalten.'; return false; } }
function render() {
  const list = el('request-list'); list.replaceChildren();
  el('count').textContent = requests.length + (requests.length === 1 ? ' Anfrage' : ' Anfragen');
  for (const request of requests) {
    const button = document.createElement('button'); button.type = 'button'; button.className = 'request'; button.setAttribute('aria-pressed', String(request.id === selected));
    const title = document.createElement('b'); title.textContent = request.title; const status = document.createElement('small'); status.textContent = request.status;
    button.append(title, status); button.addEventListener('click', () => { selected = request.id; el('feedback').textContent = ''; render(); }); list.append(button);
  }
  const current = requests.find(request => request.id === selected);
  el('detail').classList.toggle('hidden', !current); el('detail-empty').classList.toggle('hidden', !!current);
  if (!current) return;
  el('detail-title').textContent = current.title; el('detail-description').textContent = current.description; el('status').textContent = current.status;
  el('review').disabled = current.status === 'Prüfung vorgemerkt · Demo';
}
el('show-form').addEventListener('click', () => { el('form-panel').classList.remove('hidden'); el('title').focus(); });
el('close-form').addEventListener('click', () => el('form-panel').classList.add('hidden'));
el('request-form').addEventListener('submit', event => { event.preventDefault(); const title = el('title').value.trim(), description = el('description').value.trim(); if (!title || !description) return; const request = {id: String(Date.now()) + '-' + Math.random().toString(36).slice(2), title, description, status:'Entwurf · Demo'}; requests.unshift(request); selected = request.id; event.target.reset(); el('form-panel').classList.add('hidden'); el('feedback').textContent = ''; save(); render(); });
el('review').addEventListener('click', () => { const request = requests.find(item => item.id === selected); if (!request) return; request.status = 'Prüfung vorgemerkt · Demo'; el('feedback').textContent = 'Nur lokal vorgemerkt – Latus wurde nicht benachrichtigt.'; save(); render(); });
el('reset').addEventListener('click', () => { if (!confirm('Alle in diesem Browser gespeicherten Demo-Anfragen löschen und das Beispiel wiederherstellen?')) return; requests = [{...example}]; selected = example.id; el('feedback').textContent = ''; save(); render(); });
render();
