/**
 * The presenter boards (site/present/index.html), made by scripts/build-site.ts.
 * One 16:9 screen each on a fixed 1600 x 900 stage that scales to the window and never scrolls. Wide side margins
 * stay empty for the pen on a shared screen. Nothing moves unless the presenter moves it.
 * Keys: → ← space · 1-9 · G overview · T theme · F full screen · H key list. The address keeps the board (#b7).
 * The logo and the "Site" button go back to the site. A board's "Open" links (bottom left) show the real file or page
 * behind it in a new tab, so closing that tab returns to the same board.
 */
import { releaseLine, uatLine, type Data } from '../build-site';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
/** A content tag on the deck's styles, so a deploy reaches a browser on its next load (the host caches files for 10 minutes). */
const tag = (p: string) => createHash('sha256').update(readFileSync(p)).digest('hex').slice(0, 10);

export type Helpers = {
  esc: (s: unknown) => string; md: (s: unknown) => string; cut: (s: unknown, n: number) => string; dm: (d: string) => string; dmy: (d: string) => string; hours: (m: number) => number;
  phone: (src: string, alt: string, o?: { w?: number; rx?: number; ry?: number; back?: string }) => string;
  runTimeline: (d: Data, o?: any) => string; stageMinutes: (d: Data, o?: any) => string; stageDefects: (d: Data, o?: any) => string; storyBars: (d: Data, o?: any) => string;
  FOOT: string; BY: string;
};
export type Board = { act: number; kicker: string; title: string; html: string; src: string; cls?: string; links?: [string, string][] };
const REPO = 'https://github.com/ezhenya22/ai-sdlc';
const ACTS = ['Product', 'System', 'One requirement', 'Program', 'Adoption'];

export function boards(d: Data, h: Helpers): Board[] {
  const { esc, md, cut, dm, hours, phone } = h;
  const n = d.numbers, t = d.thread, sk = d.scope.skills as any[], s = d.showcase.steps as any[];
  const shot = (i: number) => '../../' + (s[i]?.file ?? '');
  const row = (i: number, html: string) => `<div class="row"><span class="num">${i}</span><div>${html}</div></div>`;
  const flat = (i: number, label: string, line: string) => `<figure class="flat"><div class="fr"><img src="${shot(i)}" alt="${esc(label)}"></div><figcaption><b>${esc(label)}</b>${esc(line)}</figcaption></figure>`;
  const names = (k: string) => sk.filter((x) => x.kind === k).map((x) => `<code>${esc(x.name)}</code>`).join(' ');
  const ab = t.arch_board ?? { browser: [], backend: [], flows: [] };
  const abox = (c: any) => `<div class="box"><h3>${md(c.name)} <span class="chip">${esc(c.adr)}</span></h3><p>${md(c.what)}</p></div>`;
  const doors = (d.adrs.adrs as any[]).filter((x) => /one/i.test(x.door)).length, adrN = (d.adrs.adrs as any[]).length;
  const rc = (d.g5.criteria ?? []) as any[], cr = d.snapshot.change_requests ?? {}, ro = t.rollout_short ?? {};
  const build = d.byStage.get('5 Build');
  const B: Board[] = [];

  B.push({ act: 0, kicker: 'AI-SDLC · The walkthrough', cls: 'title', title: 'AI drafts, code checks, people decide.', src: 'eugenetarasov.com/ai-sdlc', html:
    `<div class="split"><div><p class="lead">I used six stages, five human decisions, and twelve reusable AI skills to take a business travel demo from requirements to release.</p>
<div class="kpis k3"><div class="kpi hero"><span>Stories traced</span><b>${d.trace.covered} of ${d.trace.total}</b><i>every acceptance criterion links to a passing automated test</i></div><div class="kpi"><span>Review findings</span><b>${n.defects}</b><i>in ${n.checkerRuns} checker runs</i></div><div class="kpi"><span>Agent time</span><b>${hours(n.minutes)} h</b><i>timing available for ${n.timedRuns} of ${n.runs} runs</i></div></div></div>
<div>${phone(shot(5), 'A trip with its policy flag', { w: 232, ry: -24, rx: 6 })}</div></div>` });

  B.push({ act: 0, kicker: 'Act 1 · The product, live', title: 'Join from your own device', src: 'The live app, on demo data', html:
    `<div class="split"><div>${row(1, '<b>Scan the code</b> on my next screen, or use the link in the chat.')}${row(2, '<b>Pick a seat:</b> Traveler or Manager. No sign-up, nothing to install.')}${row(3, '<b>Traveler:</b> ask for a trip. Try Business class with an 8-hour flight.')}${row(4, '<b>Manager:</b> watch the request appear on your screen without reloading. Approve or decline it.')}</div>
<div>${phone(shot(2), 'Pick a seat', { w: 270, ry: 22, rx: 5 })}</div></div>` });

  B.push({ act: 0, kicker: 'Act 1 · The product, live', title: 'One trip, from request to confirmation', src: `Screens captured on the live app, ${dm(d.showcase._meta?.captured_on ?? d.asof)}`, html:
    `<div class="strip">${flat(3, 'Request', 'One form, every field checked.')}${flat(5, 'Check policy', 'The guideline and its section.')}${flat(7, 'Decide', 'The manager approves or declines. Declining requires a reason.')}${flat(8, 'Hand off', 'A summary for the agency.')}${flat(10, 'Record booking', 'The agency\'s confirmation closes it.')}${flat(11, 'Measure', 'Median business days to a decision.')}</div>` });

  B.push({ act: 1, kicker: 'Act 2 · The system', title: 'Six stages, five human decisions', src: 'sdlc/LIFECYCLE.md', html:
    `<table><tr><th></th><th>Stage</th><th>Maker</th><th>Checker</th><th>A person decides</th></tr>${d.lifecycle.filter((r) => /^\d$/.test(r['#'])).map((r) => `<tr><td class="n"><span class="num">${esc(r['#'])}</span></td><td><b>${md(r['Stage'])}</b></td><td>${md(r['Maker skill'])}</td><td>${md(r['Checker'])}</td><td>${md(r['Gate (a person decides)'])}</td></tr>`).join('')}</table>
<div class="cols c3 rules"><div class="box navy"><h3>A maker never grades its own work.</h3></div><div class="box navy"><h3>Scripts measure and verify. People approve.</h3></div><div class="box navy"><h3>Nothing is done until it is read back.</h3></div></div>` });

  B.push({ act: 1, kicker: 'Act 2 · The system', title: `${sk.length} skills power the stages`, src: '.claude/skills/', html:
    `<div class="cols c2"><div class="box"><h3>${sk.filter((x) => x.kind === 'maker').length} makers draft</h3><p class="codes">${names('maker')}</p></div><div class="box"><h3>${sk.filter((x) => x.kind === 'checker').length} checkers grade, in a fresh context</h3><p class="codes">${names('checker')}</p></div></div>
<div class="gap">${row(1, '<b>A skill is a folder:</b> the recipe, the scripts that must be exactly right, two examples.')}${row(2, '<b>One passing and one failing example</b> are its test. The checker passes one and fails the other.')}${row(3, `<b>${n.corrections} corrections logged.</b> A repeat becomes a rule in the skill that should have caught it.`)}</div>` });

  B.push({ act: 1, kicker: 'Act 2 · The system', title: 'Three weeks on one calendar', src: `metrics/run_metrics.json and the gate records · ${n.runs} runs, to ${dm(n.metricsTo)}`, html:
    `<figure class="viz">${h.runTimeline(d, { width: 1300, fs: 19, rowH: 50, left: 250 })}</figure>
<p class="legend"><span><i style="background:var(--c1)"></i>Documents and design</span><span><i style="background:var(--c2)"></i>Build</span><span><i style="background:var(--c4)"></i>Gate: a person decided</span><span><i style="background:var(--green)"></i>Demo deployed</span><span>Bars are logged work, not formal stages</span></p>
<div class="kpis k4 gap"><div class="kpi hero"><span>From first run to demo deployment</span><b>${Math.round((Date.parse(t.live_on) - Date.parse(d.metrics.map((r: any) => r.date).sort()[0])) / 86400000)} days</b><i>${dm(d.metrics.map((r: any) => r.date).sort()[0])} to ${dm(t.live_on)}</i></div><div class="kpi"><span>Gates</span><b>${Object.keys(d.snapshot.gates ?? {}).length} of 5</b><i>decided by a person</i></div><div class="kpi"><span>Build</span><b>${hours(build?.minutes ?? 0)} h</b><i>${d.stories.size} stories, one at a time</i></div><div class="kpi"><span>Runs recorded</span><b>${n.runs}</b><i>timing available for ${n.timedRuns}</i></div></div>` });

  B.push({ act: 2, kicker: 'Act 3 · One requirement, start to finish', title: `${esc(t.story ?? 'ST-04')}: from a policy sentence to a tested screen`, src: 'policy/rules.yaml → docs/travel → app → the trace', html:
    `<div class="cols c4 stops">${(t.stops ?? []).map((x: any, i: number) => `<div class="box${i === 0 ? ' navy' : ''}"><h3><span class="num sm">${i + 1}</span>${esc(x.name)}</h3><p>${md(x.what)}</p></div>`).join('')}</div>` });

  B.push({ act: 2, kicker: 'Act 3 · One requirement, start to finish', title: 'The rule is data, with its source', src: 'policy/rules.yaml · scripts/check-sources.ts · ADR-006', html:
    `<div class="split w"><div><blockquote>“${esc(t.quote ?? '')}”<cite>${esc(t.quote_source ?? '')}</cite></blockquote>
${row(1, '<b>Every rule carries its source:</b> address, section and exact quote, or the label <code>SAMPLE</code>.')}${row(2, '<b>The build fails</b> when a quote is not found word for word in the guidelines.')}${row(3, '<b>The database computes the flags.</b> The app only shows them.')}<div class="cmd"><span>Live check, in a terminal</span><code>npm run check-sources</code><button type="button" class="copy" data-copy="npm run check-sources">Copy</button></div></div>
<div>${phone(shot(5), 'The flag on a trip', { w: 250, ry: -20, rx: 5 })}</div></div>` });

  B.push({ act: 2, kicker: 'Act 3 · One requirement, start to finish', title: 'What the AI drafted, what the checkers caught, what I decided', src: 'Run reports of 30 Nov · sdlc/corrections.jsonl · gate records', html:
    `<div class="cols c3"><div class="box"><h3>The AI drafted</h3><ul>${(t.drafted ?? []).map((x: string) => `<li>${md(x)}</li>`).join('')}</ul></div><div class="box"><h3>The checkers caught</h3><ul>${(t.caught ?? []).map((x: string) => `<li>${md(x)}</li>`).join('')}</ul></div><div class="box"><h3>I decided</h3><ul>${(t.decided ?? []).map((x: string) => `<li>${md(x)}</li>`).join('')}</ul></div></div>
<div class="box navy gap"><h3>Where the AI was wrong</h3><p>${md(t.wrong ?? '')}</p></div>` });

  B.push({ act: 2, kicker: 'Design and architecture', title: 'The database enforces access and trip rules', src: 'docs/travel/adr/', html:
    `<div class="arch"><div class="side">${ab.browser.map(abox).join('')}</div><div class="mid">${ab.flows.map((f: string) => `<div><span class="arrow">→</span>${md(f)}</div>`).join('')}</div>
<div class="back"><div class="kick sm">Supabase: access and trip rules</div><div class="cols c2">${ab.backend.map(abox).join('')}</div></div></div>` });

  B.push({ act: 2, kicker: 'Decision-making', title: 'A person decides at every gate', src: 'docs/travel/gates/ · docs/travel/adr/', html:
    `<table><tr><th></th><th>Gate</th><th>Decided</th><th>One thing I decided or overturned</th></tr>${(d.gates.gates as any[]).map((g) => `<tr><td class="n"><span class="chip gate">${esc(g.id)}</span></td><td><b>${md(g.name)}</b></td><td class="nw">${esc(dm(g.decisions?.[0]?.date ?? g.final_date))}</td><td>${md(t.gate_lines?.[g.id] ?? g.owner_decided?.[0]?.what ?? '')}</td></tr>`).join('')}${(d.gates.gates as any[]).some((g) => g.id === 'G5') ? '' : '<tr><td class="n"><span class="chip gate">G5</span></td><td><b>go / no-go</b></td><td class="nw">open</td><td>Decided on the release evidence, with every gap listed as it is.</td></tr>'}</table>
<div class="cols c3 gap"><div class="box soft"><h3>${adrN} design decisions</h3><p>Each with its options and its tradeoff.</p></div><div class="box soft"><h3>${adrN - doors} two-way doors</h3><p>Cheap to reverse. Decide fast.</p></div><div class="box soft"><h3>${doors} one-way doors</h3><p>Costly to reverse. Decide slowly, on evidence.</p></div></div>` });

  B.push({ act: 3, kicker: 'Act 4 · Running it as a program', title: 'One plan, with status calculated from the records', src: 'program/plan.yaml · program/dashboard/', html:
    `<div class="kpis k4"><div class="kpi hero"><span>Status, computed</span><b>${esc(d.snapshot.status ?? '')}</b><i>from the plan and the lifecycle's records</i></div><div class="kpi"><span>Milestones</span><b>${Object.keys(d.snapshot.milestones ?? {}).length}</b><i>in one plan file</i></div><div class="kpi"><span>Dependencies</span><b>${Object.keys(d.snapshot.dependencies ?? {}).length}</b><i>who owes what, by when</i></div><div class="kpi"><span>Change requests</span><b>${Object.keys(cr).length}</b><i>after the scope gate</i></div></div>
<div class="gap">${row(1, '<b>After the scope gate, a new requirement is a change request.</b> A script computes its cost on the critical path.')}${row(2, `<b>A real one.</b> ${md(t.change_request ?? '')}`)}${row(3, '<b>One board, three readers:</b> executive, engineering lead, owner. Nudges are drafted, never sent without a go.')}</div>` });

  B.push({ act: 3, kicker: 'Act 4 · Running it as a program', title: 'The release check lists every gap as it is', src: 'docs/travel/release/', html:
    `<table class="tight"><tr><th></th><th>Release criterion</th><th>Verdict</th></tr>${rc.map((c) => `<tr><td class="n"><span class="num sm">${esc(String(c.id).replace('RC-', ''))}</span></td><td>${md(cut(c.text, 165))}</td><td class="nw"><span class="chip ${/^met/.test(c.verdict) ? 'ok' : c.verdict === 'gap' ? 'gap' : ''}">${esc(c.verdict)}</span></td></tr>`).join('')}</table>
<p class="note">${esc(releaseLine(d))} ${esc(uatLine(d))}</p>` });

  B.push({ act: 4, kicker: 'Act 5 · Adopting it', title: 'What this run cost, and what it caught', src: `metrics/run_metrics.json, to ${dm(n.metricsTo)} · release run of ${dm(n.browser.on)} · sdlc/corrections.jsonl`, html:
    `<div class="kpis k4"><div class="kpi hero"><span>Review findings</span><b>${n.defects}</b><i>in ${n.checkerRuns} checker runs</i></div><div class="kpi"><span>Agent time</span><b>${hours(n.minutes)} h</b><i>${n.runs} runs. Build: ${hours(build?.minutes ?? 0)} h</i></div><div class="kpi"><span>Automated tests</span><b>${n.unit.total + n.browser.passed}</b><i>${n.unit.total} unit · ${n.browser.passed} browser</i></div><div class="kpi"><span>Accessibility</span><b>${n.axe.violations}</b><i>violations in ${n.axe.pages} automated scans covering ${n.axeUrls} pages</i></div></div>
<div class="cols c2 gap"><div class="box"><h3>Where the agent time went</h3><figure class="viz">${h.stageMinutes(d, { width: 620, fs: 18, rowH: 34, left: 220 })}</figure></div><div class="box"><h3>Where the reviews found problems</h3><figure class="viz">${h.stageDefects(d, { width: 620, fs: 18, rowH: 42, left: 220 })}</figure>${n.uncounted ? `<p class="fine">Checker runs only. ${n.uncounted} more findings, from design and plan reviews logged under another skill name, are not counted.</p>` : ''}</div></div>` });

  B.push({ act: 4, kicker: 'Act 5 · Adopting it', title: 'Bringing it to a team', src: 'docs/travel/05-rollout.md', html:
    `${row(1, `<b>Pilot.</b> ${md(ro.pilot ?? '')}`)}${row(2, `<b>Comms and training.</b> ${md(ro.comms ?? '')} ${md(ro.training ?? '')}`)}${row(3, `<b>Requirements for the next wave.</b> ${(ro.go_no_go ?? []).slice(0, 4).map((x: string) => md(x)).join(' · ')}.`)}${row(4, `<b>Rollback and scale.</b> ${md(ro.rollback ?? '')} ${md(ro.wave2 ?? '')}`)}` });

  B.push({ act: 4, kicker: 'Tradeoffs', title: `${d.scope.stories_in.length} stories shipped, ${d.scope.stories_out.length} deferred, each with a reason`, src: 'docs/travel/03-mvp-slice.md, approved at gate G4', html:
    `<table class="tight"><tr><th>Deferred</th><th>Why</th></tr>${(d.scope.stories_out as any[]).map((x) => `<tr><td class="nw"><b>${esc(x.id)}</b> ${md(x.title)}</td><td>${md(t.cut_short?.[x.id] ?? cut(x.reason, 108))}</td></tr>`).join('')}</table>` });

  B.push({ act: 4, kicker: 'Questions', cls: 'title', title: 'What would you test next?', src: 'github.com/ezhenya22/ai-sdlc', html:
    `<p class="lead">Everything shown is in one public repository: the lifecycle, the skills, every gate record, the prompts, the app and its tests.</p>
<div class="cols c3"><div class="box soft"><h3>The product</h3><p>eugenetarasov.com/ai-sdlc/app/</p></div><div class="box soft"><h3>The lifecycle</h3><p>eugenetarasov.com/ai-sdlc/</p></div><div class="box soft"><h3>The program</h3><p>eugenetarasov.com/ai-sdlc/program/dashboard/</p></div></div>` });
  // The real thing behind a board, one click away: [label, address]. Addresses are relative to site/present/.
  const open: Record<number, [string, string][]> = {
    4: [['The lifecycle document', '../docs/lifecycle.html'], ['Lifecycle: timeline and charts', '../lifecycle.html']],
    5: [['The 12 skills', '../skills.html'], ['A real review: ST-04', `${REPO}/blob/main/docs/travel/reviews/code/ST-04.review.md`]],
    6: [['The gates and what I decided', '../how-i-decide.html']],
    7: [['The PRD in plain English', '../docs/prd-plain.html'], ['ST-04 in the full PRD', '../docs/prd.html#ST-04'], ['The one-page brief', '../docs/brief.html']],
    8: [['rules.yaml, rule PF-01', `${REPO}/blob/main/policy/rules.yaml#L14-L23`], ['The check script', `${REPO}/blob/main/scripts/check-sources.ts`]],
    9: [['Gate G2 record', '../docs/gate-g2.html'], ['The withdrawn diagnosis', `${REPO}/blob/main/sdlc/corrections.jsonl#L101`], ['The fix: 137, not 301', `${REPO}/commit/0b59cd4`]],
    10: [['Architecture', '../architecture.html'], ['ADR-010: test project', '../docs/adr-010.html'], ['Test pipeline', `${REPO}/blob/main/.github/workflows/app.yml#L1-L5`]],
    11: [['Gate records and decisions', '../how-i-decide.html']],
    12: [['The live dashboard', '../../program/dashboard/index.html'], ['plan.yaml', `${REPO}/blob/main/program/plan.yaml`]],
    13: [['Release evidence', '../docs/g5-evidence.html'], ['UAT record', '../docs/uat-record.html'], ['Scripted run', `${REPO}/blob/main/docs/travel/release/checks/README.md`]],
    15: [['The rollout plan', '../docs/rollout.html']],
    16: [['The MVP 1 scope', '../docs/mvp-slice.html']],
  };
  B.forEach((b, i) => { b.links = open[i + 1]; });
  return B;
}

export function deckPage(d: Data, h: Helpers): string {
  const B = boards(d, h), { esc } = h;
  const rail = (act: number) => `<div class="rail" aria-hidden="true">${ACTS.map((a, i) => `<span class="${i === act ? 'on' : i < act ? 'done' : ''}">${i + 1} ${esc(a)}</span>`).join('')}</div>`;
  return `<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The walkthrough · AI-SDLC</title><link rel="stylesheet" href="present.css?v=${tag('site/present/present.css')}"><link rel="stylesheet" href="../phone.css?v=${tag('site/phone.css')}"></head><body>
<div id="stage">${B.map((b, i) => `<section class="board${b.cls ? ' ' + b.cls : ''}${i === 0 ? ' on' : ''}" id="b${i + 1}" data-title="${esc(b.title)}" data-kick="${esc(b.kicker)}" aria-label="Board ${i + 1}: ${esc(b.title)}">
<header><a class="logo" href="../../index.html" title="Back to the site"><i></i>AI-SDLC</a><span class="rule"></span><span class="kick">${esc(b.kicker)}</span>${rail(b.act)}</header>
<div class="body"><h1>${b.title}</h1>${b.html}</div>
<footer>${b.links?.length ? `<span class="open">Open:${b.links.map(([label, href]) => `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(label)} ↗</a>`).join('')}</span>` : ''}<span class="src">${esc(b.src)}</span><span class="foot">· as of ${esc(h.dm(d.asof))} · ${h.FOOT}</span></footer></section>`).join('\n')}</div>
<div id="ov" hidden><div class="in"></div></div>
<nav id="nav" aria-label="Boards"><a id="home" href="../../index.html" title="Back to the site">‹ Site</a><button id="grid" type="button" aria-label="All boards" title="All boards (G)">▦</button><button id="prev" type="button" aria-label="Previous board">←</button><span id="count"></span><button id="next" type="button" aria-label="Next board">→</button></nav>
<div id="help" hidden>→ ← or space: boards · 1–9: jump · G: all boards · T: day or night · F: full screen · H: this line · "‹ Site" goes back to the website · an "Open" link shows the real file in a new tab</div>
<script src="../phone.js"></script>
<script>
const boards=[...document.querySelectorAll('.board')],ov=document.getElementById('ov'),root=document.documentElement;
let at=Math.max(0,Math.min(boards.length-1,(parseInt(location.hash.slice(2))||1)-1));
function show(i){at=Math.max(0,Math.min(boards.length-1,i));boards.forEach((b,k)=>b.classList.toggle('on',k===at));history.replaceState(null,'','#b'+(at+1));document.getElementById('count').textContent=(at+1)+' / '+boards.length;document.getElementById('prev').disabled=at===0;document.getElementById('next').disabled=at===boards.length-1;ov.hidden=true}
function fit(){const s=Math.min(innerWidth/1600,innerHeight/900);document.getElementById('stage').style.transform='translate(-50%,-50%) scale('+s+')'}
function overview(){if(!ov.hidden){ov.hidden=true;return}ov.querySelector('.in').innerHTML=boards.map((b,i)=>'<button type="button" data-i="'+i+'"'+(i===at?' aria-current="true"':'')+'><span>'+(i+1)+'</span><small>'+b.dataset.kick+'</small><b>'+b.dataset.title+'</b></button>').join('');ov.hidden=false;const c=ov.querySelector('[aria-current]');if(c)c.focus()}
ov.addEventListener('click',e=>{const b=e.target.closest('button');if(b)show(+b.dataset.i)});
function theme(){const m=root.dataset.theme==='dark'?'light':'dark';root.dataset.theme=m;try{localStorage.setItem('aisdlc.theme',m)}catch(e){}}
try{const m=localStorage.getItem('aisdlc.theme');if(m==='dark'||m==='light')root.dataset.theme=m}catch(e){}
document.addEventListener('click',e=>{const b=e.target.closest('.copy');if(!b)return;const done=t=>{b.textContent=t;b.blur();setTimeout(()=>{b.textContent='Copy'},1600)};(navigator.clipboard?navigator.clipboard.writeText(b.dataset.copy):Promise.reject()).then(()=>done('Copied'),()=>done('Select it and copy'))});
addEventListener('resize',fit);
addEventListener('keydown',e=>{if(e.target.closest&&e.target.closest('.phone'))return;const k=e.key;if(['ArrowRight','PageDown',' '].includes(k)){e.preventDefault();show(at+1)}else if(['ArrowLeft','PageUp'].includes(k)){e.preventDefault();show(at-1)}else if(k==='Home')show(0);else if(k==='End')show(boards.length-1);else if(/^[1-9]$/.test(k))show(+k-1);else if(k==='g'||k==='G')overview();else if(k==='Escape')ov.hidden=true;else if(k==='t'||k==='T')theme();else if(k==='f'||k==='F'){document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen()}else if(k==='h'||k==='H'){const x=document.getElementById('help');x.hidden=!x.hidden}});
document.getElementById('prev').onclick=()=>show(at-1);document.getElementById('next').onclick=()=>show(at+1);document.getElementById('grid').onclick=overview;
fit();show(at);
</script></body></html>
`;
}
