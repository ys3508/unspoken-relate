const CONTRACT = "unspoken.read/0.1-provisional";
const DATA = {
  capabilities: "data/v2-trace/01_capabilities.json",
  memory: "data/v2-trace/02_memory_objects_current.json",
  receipt: "data/v2-trace/03_receipt_change_record_current.json",
  lineage: "data/v2-trace/05_lineage_day_summary.json",
  monitoring: "data/v2-trace/08_monitoring_summary.json",
};
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const nice = value => String(value ?? "unknown").replaceAll("_", " ");
const shortId = value => String(value || "").split(":").slice(-2).join(":").replace(/@[0-9]+$/, "");
const formatDate = value => new Intl.DateTimeFormat("en", {month:"short", day:"numeric", timeZone:"UTC"}).format(new Date(value));

async function readJSON(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} returned HTTP ${response.status}`);
  return response.json();
}
function valid(envelope, kind) {
  if (envelope?.contract !== CONTRACT || envelope?.kind !== kind) throw new Error(`Read contract mismatch for ${kind}`);
  if (typeof envelope.synthetic !== "boolean") throw new Error("Source label missing");
  return envelope;
}

const routes = $$('[data-route]');
const routeLinks = $$('[data-route-link]');
const topbar = $('.topbar');
const navToggle = $('.nav-toggle');
const routeForHash = hash => ["graph", "history"].includes(hash) ? "investigation" : hash;
function selectInvestigationTab(name) {
  $$('[data-investigation-tab]').forEach(tab => tab.classList.toggle('active', tab.dataset.investigationTab === name));
  $$('[data-investigation-view]').forEach(view => { view.hidden = view.dataset.investigationView !== name; });
}
function showRoute() {
  const requested = location.hash.slice(1) || 'overview';
  const route = routeForHash(requested);
  const safe = routes.some(item => item.dataset.route === route) ? route : 'overview';
  routes.forEach(item => { item.hidden = item.dataset.route !== safe; });
  routeLinks.forEach(item => item.classList.toggle('active', item.hash === `#${requested}` || (requested === 'history' && item.hash === '#decision')));
  if (requested === 'graph' || requested === 'history') selectInvestigationTab(requested);
  else if (safe === 'investigation') selectInvestigationTab('story');
  topbar?.classList.remove('open');
  navToggle?.setAttribute('aria-expanded', 'false');
  window.scrollTo({top:0, behavior:matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
}
addEventListener('hashchange', showRoute);
navToggle?.addEventListener('click', () => { const open=topbar.classList.toggle('open'); navToggle.setAttribute('aria-expanded', String(open)); });
$$('[data-investigation-tab]').forEach(tab => tab.addEventListener('click', () => { const name=tab.dataset.investigationTab; history.replaceState(null,"",`#${name === 'story' ? 'investigation' : name}`); selectInvestigationTab(name); }));

const receiptDialog = $('#receipt-dialog');
$$('[data-open-receipt]').forEach(button => button.addEventListener('click', () => receiptDialog?.showModal()));
$('[data-close-receipt]')?.addEventListener('click', () => receiptDialog.close());
receiptDialog?.addEventListener('click', event => { const r=receiptDialog.getBoundingClientRect(); if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom) receiptDialog.close(); });

function renderOverview(monitoring, memory) {
  const change = memory.changes[0];
  const reference = memory.baselines.find(item => item.stage === 'reference');
  const candidate = memory.baselines.find(item => item.stage === 'candidate');
  const range = reference?.intervals?.count;
  $('[data-current-understanding]').textContent = change?.status === 'observed_pattern_change' ? `Household detection counts were higher for ${change.sustained?.[0]?.days?.length || 0} eligible days.` : 'No current change conclusion was returned.';
  const compare = $('.change-compare');
  if (compare && range) compare.innerHTML = `<div><span>Reference rhythm</span><strong>${range.low}–${range.high}</strong><small>detections / eligible day</small></div><div class="current"><span>Recent observations</span><strong>${candidate?.intervals?.count?.median ?? '—'}</strong><small>detections / eligible day</small></div>`;
  const bySpace = Object.fromEntries(monitoring.data.map(item => [item.spatial_scope, item]));
  $$('.sensor[data-space]').forEach(sensor => {
    const item=bySpace[sensor.dataset.space]; const capability=item?.segments?.[0]?.capability || 'unknown';
    sensor.classList.remove('verified','partial','unavailable');
    sensor.classList.add(capability === 'verified_available' ? 'verified' : capability === 'partial' ? 'partial' : capability === 'unavailable' ? 'unavailable' : 'unknown');
    sensor.addEventListener('click', () => renderSpace(item));
  });
  renderSpace(bySpace.hall || monitoring.data[0]);
}
function renderSpace(item) {
  const inspector=$('#space-inspector'); if(!inspector||!item)return;
  inspector.innerHTML=`<span>Selected space</span><strong>${esc(nice(item.spatial_scope))}</strong><p>${esc(nice(item.property))} property · ${esc(nice(item.segments?.[0]?.capability))} · aggregate completeness ${esc(nice(item.aggregate_completeness))}.</p><button type="button" data-open-receipt>Inspect coverage evidence →</button>`;
  $('button',inspector).addEventListener('click',()=>receiptDialog?.showModal());
}

function renderMemory(memory) {
  const shell=$('.memory-shell'); if(!shell)return;
  const reference=memory.baselines.find(item=>item.stage==='reference'); const candidate=memory.baselines.find(item=>item.stage==='candidate'); const change=memory.changes[0];
  shell.innerHTML=`<div class="memory-toolbar"><div class="segmented" role="group" aria-label="Memory metric"><button class="active" data-metric="count">Detection count</button><button data-metric="transitions">Room transitions</button><button data-metric="time">Time of day</button><button data-metric="share">Room share</button></div><div class="select-like"><span>Time range</span><strong>Mar 1–17 · all available days</strong></div></div><div class="memory-chart-wrap" id="memory-render"></div><div class="memory-detail-grid"><article class="day-detail" id="day-detail"></article><article class="baseline-stack" id="baseline-stack"></article></div>`;
  const renderMetric = metric => {
    $$('.segmented button',shell).forEach(b=>b.classList.toggle('active',b.dataset.metric===metric));
    if(metric!=='count') { $('#memory-render').innerHTML=`<div class="metric-unavailable"><span class="unavailable-label">Unavailable from selected source</span><h2>${esc(nice(metric))}</h2><p>The current ReadAPI example does not return this metric. No value is reconstructed in the browser.</p></div>`; $('#day-detail').innerHTML='<p class="eyebrow">Selected day</p><h2>No data for this metric</h2><p>Choose Detection count to inspect engine-generated day summaries.</p>'; return; }
    const rows=memory.summaries.slice().sort((a,b)=>a.window[0].localeCompare(b.window[0])); const max=Math.max(...rows.map(x=>x.values?.count||0),1); const r=reference?.intervals?.count;
    $('#memory-render').innerHTML=`<div class="chart-summary"><div><p class="eyebrow">Reference baseline</p><strong>${r?`${r.low}–${r.high}`:'—'}</strong><span>detections / eligible day</span></div><div><p class="eyebrow">Candidate baseline</p><strong>${candidate?.intervals?.count?.median ?? '—'}</strong><span>${candidate?.support_days || 0} eligible days · not approved</span></div><div><p class="eyebrow">Persistent change</p><strong>${change?.sustained?.[0]?.days?.length || 0} days</strong><span>cause not assessed</span></div></div><div class="axis-label">Detection count <span>engine-generated household summaries</span></div><div class="memory-chart"><div class="y-axis"><span>${max}</span><span>${Math.round(max*.75)}</span><span>${Math.round(max*.5)}</span><span>${Math.round(max*.25)}</span><span>0</span></div><div class="plot" id="memory-plot" style="grid-template-columns:repeat(${rows.length},minmax(36px,1fr))"><div class="reference-band" style="bottom:${(r?.low||0)/max*100}%;height:${((r?.high||0)-(r?.low||0))/max*100}%"><span>Reference ${r?`${r.low}–${r.high}`:''}</span></div>${rows.map((row,index)=>{const val=row.values?.count;const missing=row.eligible===false||val==null;const current=reference?.window?.[1]&&row.window[0]>=reference.window[1];return `<button class="bar ${missing?'missing':current?'current':'ok'}" data-day="${index}" style="--v:${missing?100:Math.max(4,val/max*100)}%" aria-label="${esc(formatDate(row.window[0]))}, ${missing?'missing or ineligible':`${val} detections`}"><i>${missing?'Missing':val}</i><small>${esc(formatDate(row.window[0]).replace('Mar ',''))}</small></button>`}).join('')}</div></div><div class="chart-legend"><span><i class="swatch reference"></i>Reference range</span><span><i class="swatch current"></i>Monitoring period</span><span><i class="swatch missing"></i>Missing, not zero</span></div>`;
    $$('.bar[data-day]',shell).forEach(button=>button.addEventListener('click',()=>renderDay(rows[Number(button.dataset.day)])));
    renderDay(rows.at(-1));
  };
  function renderDay(day){ $('#day-detail').innerHTML=`<p class="eyebrow">Selected day · ${esc(formatDate(day.window[0]))}</p><h2>${day.eligible?'Included in memory':'Not eligible for baseline'}</h2><dl><div><dt>Recorded value</dt><dd>${day.values?.count ?? 'Missing'} detections</dd></div><div><dt>Verified coverage</dt><dd>${Math.round((day.verified_seconds||0)/3600)} h</dd></div><div><dt>Completeness</dt><dd>${esc(nice(day.completeness))}</dd></div><div><dt>Eligibility</dt><dd class="${day.eligible?'yes':''}">${day.eligible?'Eligible':esc((day.reasons||[]).join(', ')||'Ineligible')}</dd></div></dl><button class="text-button" type="button" id="day-receipt">Open exact evidence receipt →</button>`; $('#day-receipt').addEventListener('click',()=>receiptDialog.showModal()); }
  $('#baseline-stack').innerHTML=[reference,candidate].filter(Boolean).map((item,i)=>`<div class="baseline-line ${i===0?'active':''}"><span>${esc(nice(item.stage))} · v${item.version}</span><strong>${i===0?'Current comparison':'Not approved'}</strong><small>${esc(formatDate(item.window[0]))}–${esc(formatDate(item.window[1]))} · ${item.support_days} support days</small></div>`).join('')+`<div class="baseline-line muted"><span>Approved baseline</span><strong>None</strong><small>No approval record returned</small></div>`;
  $$('.segmented button',shell).forEach(button=>button.addEventListener('click',()=>renderMetric(button.dataset.metric)));
  renderMetric('count');
}

function renderReceipt(receipt) {
  const data=receipt.data; const summary=$('.receipt-summary'); if(!summary)return;
  summary.innerHTML=`<span class="status-pill current">${esc(nice(data.current_standing?.fitness))} · engine-generated</span><p>${esc(nice(data.conclusion?.status))}: ${data.conclusion?.sustained?.[0]?.days?.length || 0} days ${esc(nice(data.conclusion?.sustained?.[0]?.direction))} for ${esc(nice(data.conclusion?.sustained?.[0]?.key))}.</p><small>Cause: ${esc(nice(data.conclusion?.cause))}. Receipt ${esc(data.receipt_id)}.</small>`;
  const contributions=data.evidence?.contributions || {};
  const roleCopy={direct_support:'Direct support',derived_input:'Derived input',coverage:'Coverage',context:'Context',registry:'Registry'};
  $('.receipt-groups').innerHTML=Object.entries(contributions).map(([role,items])=>`<section><h3><i class="receipt-icon ${role==='coverage'?'coverage':'support'}">${role==='coverage'?'◫':'✓'}</i> ${esc(roleCopy[role]||nice(role))}</h3><ul><li><strong>${items.length} exact contribution${items.length===1?'':'s'}</strong><span>${esc(items.slice(0,2).map(item=>`${item.label} ${shortId(item.id)}`).join(' · '))}${items.length>2?' · …':''}</span></li></ul></section>`).join('')+`<section><h3><i class="receipt-icon missing">?</i> Missing or unavailable</h3><ul><li><strong>Cause: ${esc(nice(data.conclusion?.cause))}</strong><span>${esc((data.missing_disputed_unavailable?.reasons||[]).join(', ')||'No additional source reason returned')}</span></li></ul></section>`;
  $('.technical-details dl').innerHTML=`<div><dt>Contract</dt><dd>${esc(data.contract)}</dd></div><div><dt>Fitness</dt><dd>${esc(nice(data.current_standing?.fitness))}</dd></div><div><dt>Known by</dt><dd>${esc(data.knowledge_horizon?.known_by)}</dd></div><div><dt>Cutoff</dt><dd>${esc(data.knowledge_horizon?.cutoff)}</dd></div><div><dt>Reproducibility</dt><dd>${esc(nice(data.reproducibility))}</dd></div><div><dt>Withheld outside scope</dt><dd>${data.missing_disputed_unavailable?.withheld_outside_scope || 0}</dd></div>`;
}

function renderGraph(envelope) {
  const data=envelope.data; const nodes=Object.entries(data.nodes||{}).map(([id,value])=>({id,...value})); const edges=data.edges||[]; const stage=$('.graph-stage'); if(!stage)return;
  const width=1240,height=760,nodeW=170,nodeH=64; const depths=[...new Set(nodes.map(n=>n.depth||0))].sort((a,b)=>b-a); const byDepth=Object.groupBy?Object.groupBy(nodes,n=>n.depth||0):nodes.reduce((a,n)=>((a[n.depth||0]??=[]).push(n),a),{});
  const positions={}; depths.forEach((depth,di)=>{const group=byDepth[depth]||[];group.forEach((node,i)=>{positions[node.id]={x:45+di*((width-120-nodeW)/Math.max(depths.length-1,1)),y:55+i*((height-110-nodeH)/Math.max(group.length-1,1))};});});
  stage.innerHTML=`<div class="graph-controls"><button data-graph="out" aria-label="Zoom out">−</button><button data-graph="in" aria-label="Zoom in">+</button><button data-graph="fit">Fit</button><button data-graph="reset">Reset</button></div><svg id="evidence-svg" viewBox="0 0 ${width} ${height}" aria-label="Evidence lineage with ${nodes.length} nodes and ${edges.length} edges"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#8d968c"/></marker></defs><g class="graph-world">${edges.map((edge,index)=>{const [from,to,roles]=edge,a=positions[from],b=positions[to];if(!a||!b)return'';const x1=a.x+nodeW,y1=a.y+nodeH/2,x2=b.x,y2=b.y+nodeH/2,d=`M${x1},${y1} C${(x1+x2)/2},${y1} ${(x1+x2)/2},${y2} ${x2},${y2}`;return `<g data-edge="${index}" data-from="${esc(from)}" data-to="${esc(to)}" data-roles="${esc(roles.join(', '))}"><path class="graph-edge-hit" d="${d}"/><path class="graph-edge-line" d="${d}"/></g>`}).join('')}${nodes.map(node=>{const p=positions[node.id];return `<g class="graph-svg-node" data-node="${esc(node.id)}" transform="translate(${p.x} ${p.y})"><rect width="${nodeW}" height="${nodeH}" rx="12"/><text class="node-type" x="12" y="18">${esc(node.label)}</text><text class="node-name" x="12" y="40">${esc(shortId(node.id).slice(0,20))}</text><text x="12" y="54" font-size="8">${esc((node.roles||[]).join(' · ').slice(0,28))}</text></g>`}).join('')}</g></svg>`;
  const svg=$('#evidence-svg'); let view={x:0,y:0,w:width,h:height}; const apply=()=>svg.setAttribute('viewBox',`${view.x} ${view.y} ${view.w} ${view.h}`); const zoom=f=>{const nw=view.w*f,nh=view.h*f;view.x+=(view.w-nw)/2;view.y+=(view.h-nh)/2;view.w=nw;view.h=nh;apply();};
  $('[data-graph=in]',stage).onclick=()=>zoom(.8); $('[data-graph=out]',stage).onclick=()=>zoom(1.25); $('[data-graph=fit]',stage).onclick=()=>{view={x:0,y:0,w:width,h:height};apply()}; $('[data-graph=reset]',stage).onclick=()=>{view={x:0,y:0,w:width,h:height};apply()};
  let drag=null; svg.addEventListener('pointerdown',event=>{if(event.target.closest('.graph-svg-node')||event.target.closest('[data-edge]'))return;drag={x:event.clientX,y:event.clientY,start:{...view}};svg.setPointerCapture(event.pointerId)}); svg.addEventListener('pointermove',event=>{if(!drag)return;view.x=drag.start.x-(event.clientX-drag.x)*view.w/svg.clientWidth;view.y=drag.start.y-(event.clientY-drag.y)*view.h/svg.clientHeight;apply()}); svg.addEventListener('pointerup',()=>drag=null); svg.addEventListener('wheel',event=>{event.preventDefault();zoom(event.deltaY>0?1.1:.9)},{passive:false});
  $$('.graph-svg-node',stage).forEach(element=>element.addEventListener('click',()=>selectNode(element.dataset.node,nodes)));
  $$('[data-edge]',stage).forEach(element=>element.addEventListener('click',()=>selectEdge(element)));
  const filters=$('.graph-filters');
  const filterOptions=[['all','All'],['Observation','Observations'],['CoverageRecord','Coverage'],['Feature','Derived']];
  filters.innerHTML=filterOptions.map(([value,label],index)=>`<button class="${index===0?'active':''}" type="button" data-graph-filter="${value}">${label}</button>`).join('')+`<button type="button" disabled title="No historical lineage was returned by the selected source">Revision compare · unavailable</button>`;
  $$('[data-graph-filter]',filters).forEach(button=>button.addEventListener('click',()=>{
    $$('[data-graph-filter]',filters).forEach(item=>item.classList.toggle('active',item===button));
    const visible=new Set(nodes.filter(node=>button.dataset.graphFilter==='all'||node.label===button.dataset.graphFilter).map(node=>node.id));
    $$('.graph-svg-node',stage).forEach(element=>element.classList.toggle('is-filtered',button.dataset.graphFilter!=='all'&&!visible.has(element.dataset.node)));
    $$('[data-edge]',stage).forEach(element=>element.classList.toggle('is-filtered',button.dataset.graphFilter!=='all'&&(!visible.has(element.dataset.from)||!visible.has(element.dataset.to))));
  }));
  selectNode(nodes.find(n=>n.label==='Feature')?.id || nodes[0]?.id,nodes);
  $('.graph-legend').innerHTML=`<span>${nodes.length} nodes</span><span>${edges.length} edges</span><span>Pan · zoom · select a node or edge</span><span>${data.withheld_outside_scope||0} withheld outside scope</span>`;
}
function selectNode(id,nodes){$$('.graph-svg-node').forEach(e=>e.classList.toggle('is-selected',e.dataset.node===id));$$('[data-edge]').forEach(e=>e.classList.remove('is-selected'));const n=nodes.find(x=>x.id===id);if(!n)return;const inspector=$('.node-inspector');inspector.innerHTML=`<p class="eyebrow">Selected node</p><span class="status-pill ${n.state==='present'?'current':'historical'}">${esc(nice(n.state))}</span><h2>${esc(n.label)}</h2><p class="inspector-copy">${esc(n.id)}</p><dl><div><dt>Depth</dt><dd>${n.depth}</dd></div><div><dt>Version</dt><dd>${n.version??'n/a'}</dd></div><div><dt>Evidence roles</dt><dd>${esc((n.roles||[]).join(', ')||'none')}</dd></div><div><dt>Recorded at</dt><dd>${esc(n.recorded_at||'not recorded')}</dd></div></dl><button class="button dark" data-open-receipt type="button">Open evidence receipt</button>`;$('[data-open-receipt]',inspector).onclick=()=>receiptDialog.showModal();}
function selectEdge(element){$$('.graph-svg-node').forEach(e=>e.classList.remove('is-selected'));$$('[data-edge]').forEach(e=>e.classList.toggle('is-selected',e===element));const inspector=$('.node-inspector');inspector.innerHTML=`<p class="eyebrow">Selected relationship</p><span class="status-pill current">Exact engine edge</span><h2>${esc(element.dataset.roles)}</h2><div class="edge-inspector"><dl><div><dt>From</dt><dd>${esc(shortId(element.dataset.from))}</dd></div><div><dt>To</dt><dd>${esc(shortId(element.dataset.to))}</dd></div><div><dt>Typed roles</dt><dd>${esc(element.dataset.roles)}</dd></div></dl></div>`;}

function sourceSettings(){const pop=document.createElement('div');pop.className='tour-popover';pop.innerHTML='<p class="eyebrow">Data source</p><h2>Choose deliberately.</h2><p><strong>Engine-generated example</strong> is the current static output. <strong>Live ReadAPI</strong> never falls back if transport is unavailable.</p><div class="tour-actions"><button data-close>Close</button><button data-live>Try Live ReadAPI</button></div>';document.body.append(pop);$('[data-close]',pop).onclick=()=>pop.remove();$('[data-live]',pop).onclick=()=>{location.href='workspace.html?source=api#overview'};}
$('#source-settings')?.addEventListener('click',sourceSettings);

function startTour(){const steps=[['overview','What the home could observe','Select Hall or Kitchen to inspect technical coverage.'],['memory','How the home remembers','Click a day in the chart. Missing time is never filled as zero.'],['investigation','Investigate the change','Separate supported facts, limits and unknowns.'],['graph','Trace the evidence','Pan, zoom and select an actual TRACE node or relationship.'],['decision','Decide and revise','See exactly which interfaces are ready and which backend contracts are pending.']];let i=0;const pop=document.createElement('div');pop.className='tour-popover';document.body.append(pop);const paint=()=>{const [route,title,copy]=steps[i];location.hash=route;pop.innerHTML=`<p class="eyebrow">Guided demo · ${i+1} of ${steps.length}</p><h2>${title}</h2><p>${copy}</p><div class="tour-actions"><button data-exit>Exit</button><button data-next>${i===steps.length-1?'Finish':'Next →'}</button></div>`;$('[data-exit]',pop).onclick=()=>pop.remove();$('[data-next]',pop).onclick=()=>{if(i===steps.length-1)pop.remove();else{i++;paint()}}};paint();}

async function start(){showRoute();try{if(new URLSearchParams(location.search).get('source')==='api'){const cap=await readJSON('/api/v1/capabilities');valid(cap,'capabilities');throw new Error('Live session-scoped routes are not configured');}const [monitoringEnvelope,memoryEnvelope,receipt,lineage]=await Promise.all([readJSON(DATA.monitoring),readJSON(DATA.memory),readJSON(DATA.receipt),readJSON(DATA.lineage)]);valid(monitoringEnvelope,'monitoring_summary');valid(memoryEnvelope,'memory_objects');valid(receipt,'receipt');valid(lineage,'lineage');const values=Object.values(memoryEnvelope.data||{});const memory={summaries:values.filter(x=>x.label==='Feature'),baselines:values.filter(x=>x.label==='RoutineVersion'),changes:values.filter(x=>x.label==='ChangeRecord')};renderOverview(monitoringEnvelope,memory);renderMemory(memory);renderReceipt(receipt);renderGraph(lineage);if(new URLSearchParams(location.search).get('tour')==='1')startTour();}catch(error){$('#workspace-source').textContent='Unavailable';document.querySelector('.prototype-banner span').textContent=`Values withheld · ${error.message} · no fixture fallback`;$$('.route').forEach(route=>route.setAttribute('data-unavailable','true'));}}
start();
