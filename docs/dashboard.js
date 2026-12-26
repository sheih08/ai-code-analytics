'use strict';
const $ = id => document.getElementById(id);
const pages = ['Обзор','AI-агенты','Проекты','Релизы','Детализация'];
const icons = [
  'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  'M4 7h16v13H4z M12 7V3h2 M1 12v4 M23 12v4 M9 12v2 M15 12v2 M9 17h6',
  'M2 5h8l2 3h10v12H2z',
  'M3 3h9l10 10-9 9L3 12z M8 8h1v1H8z',
  'M3 4h18v16H3z M3 9h18 M3 15h18 M9 4v16'
];
const labels = {ai:'AI-агенты', human:'Люди', unknown:'Неизвестно'};
const keys = Object.keys(labels);
const colors = {ai:'var(--violet)', human:'var(--human)', unknown:'var(--unknown)'};
const pct = n => n == null ? '—' : n.toLocaleString('ru-RU')+' %';
const dot = k => `<i class="dot" style="--c:${colors[k]}"></i>${labels[k]}`;
const author = id => (reports.all.agents.filter(a => a.author_id === id).map(a=>a.name+' · ').join(''))+'ID '+id;
const dateText = value => value.slice(0,10).split('-').reverse().join('.');
const table = (heads, rows) => `<div class="scroll"><table><thead><tr>${heads.map(h=>'<th>'+h+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
const track = (k,width) => `<div class="track"><div style="width:${width}%;--c:${colors[k]}"></div></div>`;
let page = 0, report = reports.all, url;
const nav = document.querySelector('nav');
nav.innerHTML = pages.map((p,i)=>`<button data-page="${i}"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[i]}"/></svg>${p}</button>`).join('');

function showFilters() {
  $('version').hidden = $('mode').value !== 'release';
  $('dates').hidden = $('mode').value !== 'dates';
  $('start').disabled = $('end').disabled = $('dates').hidden;
  if (!$('version').hidden) $('scope').value = 'project';
  $('start').setCustomValidity('');
}

// All eight demo MRs were merged on the same UTC day. Each date range
// selects either the full snapshot or the empty report produced by the service.
function filterDates(csv, project, start, end) {
  const next = new Date(end+'T00:00:00Z');
  next.setUTCDate(next.getUTCDate()+1);
  const filters = {project_id: project ? 7 : null, group_id:null, release_tag:null,
                   start:start+'T00:00:00Z',end:next.toISOString().slice(0,10)+'T00:00:00Z'};
  return csv.replace(/,"\{""project_id"".*?\}"(?=\r?\n|$)/g, ',"'+JSON.stringify(filters).replaceAll('"','""')+'"');
}

function apply() {
  const project = $('scope').value === 'project';
  const start = $('start').value, end = $('end').value;
  let mode = $('mode').value, interval = 'Вся история';
  let key = project ? 'project' : 'all';
  if (mode === 'release') {
    key = $('tag').value;
    interval = 'Релиз '+key;
  } else if (mode === 'dates') {
    if (start > end) {
      $('start').setCustomValidity('Начало периода должно быть не позже конца.');
      $('start').reportValidity();
      return;
    }
    interval = dateText(start)+' – '+dateText(end);
    if (start > '2026-12-14' || end < '2026-12-14') key = 'empty';
  }
  report = reports[key];
  const csv = mode === 'dates' ? filterDates(report.csv,project,start,end) : report.csv;
  if (url) URL.revokeObjectURL(url);
  url = URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
  $('download').href = url;
  $('context').innerHTML = `<b>${project?'UC4 Demo':'Все проекты'}</b>  ·  ${interval}  ·  Снимок 24.12.2026 17:30 UTC  ·  Учебные роли`;
  render(0);
}
function choose(tag) {
  $('scope').value = 'all';
  $('mode').value = 'history';
  $('tag').value = 'v1';
  $('start').value = $('end').value = '2026-12-14';
  if (tag) {
    $('scope').value = 'project';
    if (tag !== 'project') {
      $('mode').value = 'release';
      $('tag').value = tag;
    }
  }
  showFilters();
  apply();
}

function overview() {
  const s = report.summary, total = s.total_changes;
  const max = Math.max(...report.merge_requests.map(m=>m.changes));
  const split = 100*s.ai_changes/total, second = split+100*s.human_changes/total;
  const cards = keys.map(k=>`<article>
    <b>${dot(k)}</b><div class="value">${pct(s[k+'_percentage'])}</div>
    <div class="caption">${s[k+'_changes']} из ${total} операций</div>
    ${track(k,s[k+'_percentage'])}
    <button class="link" data-category="${k}">Показать MR →</button></article>`).join('');
  const bars = report.merge_requests.map(m=>`<button data-mr="${m.mr_id}" title="Открыть !${m.mr_id} · ${labels[m.category]}">
    <b>${m.changes}</b><i style="--c:${colors[m.category]};height:${125*m.changes/max}px"></i><span>!${m.mr_id}</span></button>`).join('');
  return `<div class="facts"><span><b>${total}</b> операций</span><span><b>${s.total_mr}</b> MR</span>
    <span>AI-агенты · <b>${report.agents.length}</b></span><span>Операции = добавленные + удалённые строки</span></div>
    <div class="cards">${cards}</div>
    <div class="plots"><article><h2>Распределение операций</h2><div class="row">
    <div class="ring" style="background:conic-gradient(var(--violet) 0 ${split}%,var(--human) ${split}% ${second}%,var(--unknown) ${second}% 100%)">
    <div><b>${total}</b><span class="caption">операций</span></div></div>
    <div class="legend">${keys.map(k=>`<p><span>${dot(k)}</span><b>${s[k+'_changes']}</b></p>`).join('')}</div></div></article>
    <article><h2>Операции по MR</h2><div class="bars">${bars}</div><small>Нажмите на столбец, чтобы открыть файлы MR.</small></article></div>
    <p class="caption">Категория зависит от метки автора при создании MR. В «Неизвестно» попадают авторы без однозначной метки.</p>`;
}

function agents() {
  return report.agents.map(a=>`<article><div class="row"><b>${author(a.author_id)}</b>
    <button class="link" data-category="ai" data-author="${a.author_id}">Показать MR →</button></div>
    ${track('ai',a.share_of_total)}${a.changes} операций · ${a.total_mr} MR · ${pct(a.share_of_total)} всех изменений</article>`).join('');
}
function compare(releases) {
  const versions = releases ? ['v1','v2'] : ['project'];
  const rows = versions.map(key=>{
    const s = reports[key].summary, name = releases ? key : 'UC4 Demo · 7';
    return [name,s.total_mr,s.total_changes,...keys.map(k=>pct(s[k+'_percentage'])),
            `<button class="link" data-open="${key}">Открыть ${name} →</button>`];
  });
  return `<article><h2>${releases?'Сравнение версий · UC4 Demo':'Все проекты снимка'}</h2>
    ${table([releases?'Релиз':'Проект','MR','Операции',...Object.values(labels),''],rows)}
    <small>Здесь показана вся история. Открытие строки заменит текущие фильтры.</small></article>
    <button data-open="all">Показать всю историю</button>`;
}

function details(category='', id='', selected='') {
  const ids = [...new Set(report.merge_requests.map(m=>m.author_id))].sort();
  $('view').innerHTML = `<article><div class="row">
    <label>Категория<select id="cat"><option value="">Все категории</option>${keys.map(k=>`<option value="${k}">${labels[k]}</option>`).join('')}</select></label>
    <label>Автор<select id="who"><option value="">Все авторы</option>${ids.map(i=>`<option value="${i}">${author(i)}</option>`).join('')}</select></label>
    <label>Путь к файлу<input type="search" id="path" placeholder="Например, src/"></label>
    <button id="clear">Сбросить поиск</button></div><div id="list"></div></article><div id="files"></div>`;
  $('cat').value = category;
  $('who').value = id;
  function update() {
    const cat = $('cat').value, who = $('who').value, query = $('path').value.trim().toLowerCase();
    const files = report.files.filter(f=>f.path.toLowerCase().includes(query));
    const matches = report.merge_requests.filter(m=>(!cat || m.category===cat) &&
      (!who || String(m.author_id)===who) && files.some(f=>f.mr_id===m.mr_id));
    if (!matches.length) {
      $('list').textContent = 'По этим условиям MR не найдены.';
      $('files').innerHTML = '';
      return;
    }
    const current = matches.find(m=>m.mr_id===Number(selected)) || matches[0];
    const rows = matches.map(m=>[`<button class="link" data-select="${m.mr_id}">!${m.mr_id}</button>`,
      author(m.author_id),dot(m.category),dateText(m.merged_at)+' '+m.merged_at.slice(11,16),m.release_tags.join(', '),m.changes]);
    $('list').innerHTML = `<h2>Запросы на слияние · ${rows.length}</h2>${table(['MR','Автор','Категория','Слияние, UTC','Релиз','Операции'],rows)}`;
    $('list').querySelectorAll('button').forEach(button=>{
      if (+button.dataset.select===current.mr_id) button.closest('tr').classList.add('selected');
      button.onclick = ()=>{selected=button.dataset.select;update();};
    });
    const data = f=>[f.path,'+'+f.additions,'−'+f.deletions,f.additions+f.deletions];
    const paths = files.filter(f=>f.mr_id===current.mr_id).map(data);
    const totals = new Map();
    for (const f of files) {
      if (!matches.some(m=>m.mr_id===f.mr_id && m.category==='ai')) continue;
      const item = totals.get(f.path) || {path:f.path, additions:0, deletions:0};
      item.additions+=f.additions;
      item.deletions+=f.deletions;
      totals.set(f.path,item);
    }
    const ranked = [...totals.values()].map(data).sort((a,b)=>b[3]-a[3]);
    const cols = ['Файл','Добавлено','Удалено','Операции'];
    $('files').innerHTML = `<article class="section"><h2>Файлы !${current.mr_id} · ${author(current.author_id)}</h2>${table(cols,paths)}</article>`+
      (ranked.length ? `<article><h2>Файлы по объёму изменений AI</h2>${table(cols,ranked)}</article>` : '');
  }
  $('cat').onchange = $('who').onchange = $('path').oninput = update;
  $('clear').onclick = ()=>details();
  update();
}
function render(index,opts={}) {
  page=index;
  [...nav.children].forEach((el,i)=>i===page ? el.setAttribute('aria-current','page') : el.removeAttribute('aria-current'));
  document.querySelector('h1').textContent = page ? pages[page] : 'Обзор изменений';
  if (!report.summary.total_mr && page!==2 && page!==3) {
    $('view').innerHTML = '<article>В этом периоде нет MR. Все слияния в учебном снимке датированы 14.12.2026. <button class="link" data-open="all">Сбросить фильтры</button></article>';
  } else if (page===4) {
    details(opts.category,opts.author,opts.mr);
  } else {
    $('view').innerHTML = [overview,agents,()=>compare(false),()=>compare(true)][page]();
  }
}
document.addEventListener('click',event=>{
  const button = event.target.closest('button');
  if (!button) return;
  const d=button.dataset;
  if ('page' in d) render(+d.page);
  else if (d.category || d.mr) render(4,d);
  else if (d.open) choose(d.open==='all'?'':d.open);
  else return;
  const target = d.mr ? $('files') : document.querySelector('main');
  if (target.getBoundingClientRect().top<0 || window.innerWidth<=880 || d.mr)
    target.scrollIntoView({block:'start'});
});
$('mode').onchange = showFilters;
$('scope').onchange = ()=>{
  if ($('scope').value==='all' && $('mode').value==='release') $('mode').value='history';
  showFilters();
};
$('start').oninput = $('end').oninput = showFilters;
$('filters').onsubmit = e=>{e.preventDefault();apply();};
$('reset').onclick = ()=>choose();
choose();
