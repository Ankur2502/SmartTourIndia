'use strict';
const status = document.getElementById('status');
const city = document.getElementById('city');
const retry = document.getElementById('retry');
async function getJSON(path) {
  const response = await requestJSON(path, {headers: {Accept: 'application/json'}});
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
async function connect() {
  ++locationRequest; ++experienceRequest; resetCityState();
  retry.hidden = true; city.disabled = true; status.dataset.error = 'false';
  status.textContent = 'Connecting to the planning service…';
  city.replaceChildren(new Option('Loading…', ''));
  try {
    const health = await getJSON('/api/v1/health');
    if (health.status !== 'ok') throw new Error('Service unavailable');
    const data = await getJSON('/api/v1/cities');
    if (!Array.isArray(data.cities) || !data.cities.length) throw new Error('No destinations');
    city.replaceChildren(...data.cities.map(item => new Option(`${item.name}, ${item.state}`, item.id)));
    city.disabled = false; await loadCity(); status.textContent = 'Planning service connected. Choose an available destination.';
  } catch (error) {
    city.replaceChildren(new Option('Unavailable', '')); status.dataset.error = 'true';
    status.textContent = 'Could not load destinations. Check the backend and retry.'; retry.hidden = false;
  }
}

const byId = id => document.getElementById(id);
const form = byId('trip-form'), fields = byId('trip-fields'), tripStatus = byId('trip-status'), summary = byId('trip-summary');
let catalogueLocations = [];
let locationsReady = false, experiencesReady = false;
function cityLabel() { return city.selectedOptions[0]?.textContent || city.value; }
function syncCityReady() { fields.disabled = !(locationsReady && experiencesReady); }
function resetCityState() {
  locationsReady = experiencesReady = false; syncCityReady();
  catalogueLocations = []; experiences = []; selection.clear(); renderSelection();
  experienceGrid.replaceChildren();
  for (const id of ['hotel','arrival-location','departure-location']) byId(id).replaceChildren();
  byId('experience-kind').value = ''; byId('experience-search').value = '';
  invalidate();
}
async function loadCity() {
  resetCityState();
  byId('destination-label').textContent = cityLabel();
  await Promise.all([loadLocations(), loadExperiences()]);
}
let revision = 0, locationRequest = 0, validatedTrip = null;
function invalidate() { revision++; validatedTrip = null; summary.replaceChildren(); tripStatus.textContent = ''; resetItinerary(); }
async function loadLocations() {
  const request = ++locationRequest; locationsReady = false; invalidate(); syncCityReady();
  try {
    const data = await getJSON(`/api/v1/cities/${encodeURIComponent(city.value)}/locations`);
    if (request !== locationRequest) return;
    if (!Array.isArray(data.locations) || !data.locations.length) throw new Error('No locations');
    catalogueLocations = data.locations;
    for (const id of ['hotel','arrival-location','departure-location']) {
      const options = data.locations.map(l => new Option(l.name,l.id));
      byId(id).replaceChildren(new Option(id === 'hotel' ? 'Choose reference point' : 'Same as accommodation',''), ...options);
    }
    locationsReady = true; syncCityReady();
  } catch (error) { if (request === locationRequest) { tripStatus.textContent = 'Unable to load locations. Retry connection.'; retry.hidden = false; } }
}
function minutes(value) { const [h,m] = value.split(':').map(Number); return h*60+m; }
function buildTrip() {
  const value = id => byId(id).value;
  const trip = {city:city.value, arrival_date:value('arrival-date'), departure_date:value('departure-date'), arrival_minute:minutes(value('arrival-time')), departure_minute:minutes(value('departure-time')), daily:{start:minutes(value('daily-start')),end:minutes(value('daily-end'))},hotel_id:value('hotel'),arrival_location:value('arrival-location')||null,departure_location:value('departure-location')||null,mode:value('mode'),pace:value('pace'),selected:Object.fromEntries(selection),food_budget:Number(value('food-budget')),diet:value('diet'),allergies:[...new Set(value('allergies').split(',').map(x=>x.trim().toLowerCase()).filter(Boolean))],allow_shortening:byId('allow-shortening').checked,comfort:{enabled:byId('comfort-enabled').checked,enforce_rest:byId('comfort-enabled').checked && byId('enforce-rest').checked,enforce_workload:byId('comfort-enabled').checked && byId('enforce-workload').checked}};
  const span = (Date.parse(trip.departure_date)-Date.parse(trip.arrival_date))/86400000;
  if (!Number.isFinite(span) || span<0 || span>6) throw new Error('Choose a trip spanning one to seven calendar days.');
  if (span===0 && trip.departure_minute<=trip.arrival_minute) throw new Error('Departure must follow arrival.');
  if (trip.daily.end<=trip.daily.start) throw new Error('Daily end must follow daily start.');
  return trip;
}
function clock(m) { return `${String(Math.floor(m/60)).padStart(2,'0')}:${String(m%60).padStart(2,'0')}`; }
form.addEventListener('input', invalidate);
city.addEventListener('change', loadCity);
form.addEventListener('submit', async event => {
  event.preventDefault(); invalidate(); const request = revision;
  tripStatus.dataset.error = 'false';
  try {
    if(fields.disabled) throw new Error('Wait for city locations and experiences to load.');
    const trip = buildTrip(); tripStatus.textContent = 'Validating trip…';
    const response = await requestJSON('/api/v1/trips/validate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(trip)});
    const data = await response.json(); if (request !== revision) return;
    if (!response.ok || !data.valid) throw new Error(typeof data.detail==='string'?data.detail:'Trip validation failed. Check your inputs.');
    validatedTrip = data.trip; byId('generate-itinerary').disabled = false; tripStatus.textContent = 'Trip configuration validated. Preferences validated; feasibility has not been checked.';
    for (const day of data.days) { const p = document.createElement('p'); p.textContent = `${day.date}: ${day.available_minutes ? clock(day.start)+' – '+clock(day.end) : 'No sightseeing time'} (${day.available_minutes} minutes)`; summary.append(p); }
  } catch(error) { if(request===revision){tripStatus.dataset.error='true';tripStatus.textContent=error.message;} }
});
const today = new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());
const datePart = type => today.find(p=>p.type===type).value;
byId('arrival-date').value = byId('departure-date').value = `${datePart('year')}-${datePart('month')}-${datePart('day')}`;


const experienceGrid = byId('experience-grid'), experienceStatus = byId('experience-status');
let experiences = [], experienceRequest = 0;
const selection = new Map();
const priorities = [['','Not selected'],['must','Must visit'],['preferred','Preferred'],['optional','Optional']];
function renderSelection() {
  byId('selection-count').textContent = `${selection.size} selected`;
  const list = byId('selection-summary'); list.replaceChildren();
  for (const [id,priority] of selection) {
    const item = document.createElement('li');
    item.textContent = `${experiences.find(a=>a.id===id)?.name || id} — ${priorities.find(p=>p[0]===priority)[1]}`;
    list.append(item);
  }
}
byId('clear-selection').addEventListener('click',()=>{selection.clear(); invalidate(); renderSelection(); renderExperiences();});
for (const id of ['food-budget','diet','allergies','comfort-enabled','enforce-rest','enforce-workload','allow-shortening']) byId(id).addEventListener('input',invalidate);
function syncComfort(){for(const id of ['enforce-rest','enforce-workload']) byId(id).disabled=!byId('comfort-enabled').checked;}
byId('comfort-enabled').addEventListener('change',syncComfort); syncComfort();
const categoryNames = {sightseeing:'Attraction',event:'Cultural event',food:'Local food'};
function renderExperiences() {
  const kind = byId('experience-kind').value, search = byId('experience-search').value.trim().toLowerCase();
  const visible = experiences.filter(a => (!kind || a.kind === kind) && `${a.name} ${a.metadata?.description || ''}`.toLowerCase().includes(search));
  experienceGrid.replaceChildren();
  for (const a of visible) {
    const card = document.createElement('article'); card.className = 'experience-card';
    const visual = document.createElement('div'); visual.className = `experience-visual ${a.kind}`; visual.setAttribute('aria-hidden','true'); visual.textContent = ({sightseeing:'🏛️',event:'🪔',food:'🍲'})[a.kind] || '•';
    const body = document.createElement('div'); body.className = 'experience-body';
    const add = (tag, text) => { const el = document.createElement(tag); el.textContent = text; body.append(el); };
    add('small', categoryNames[a.kind] || a.kind); add('h3',a.name); add('p',a.metadata?.description || 'Description unavailable.');
    add('p',`Suggested duration: ${a.recommended_duration} min`);
    if(a.kind==='food' && Number.isFinite(a.estimated_cost_inr)) add('p',`Estimated cost: ₹${a.estimated_cost_inr}`);
    const months = a.available_months || [];
    add('p', months.length === 12 ? 'Catalogue season: year-round' : `Catalogue months: ${months.map(m => new Intl.DateTimeFormat('en',{month:'short',timeZone:'UTC'}).format(new Date(Date.UTC(2026,m-1,1)))).join(', ') || 'Unknown'}`);
    const label = document.createElement('label'); label.textContent = 'Priority';
    const select = document.createElement('select'); select.setAttribute('aria-label',`Priority for ${a.name}`);
    select.replaceChildren(...priorities.map(([v,t])=>new Option(t,v))); select.value=selection.get(a.id)||'';
    select.addEventListener('change',()=>{if(select.value) selection.set(a.id,select.value); else selection.delete(a.id); invalidate(); renderSelection();});
    label.append(select); body.append(label); card.append(visual,body); experienceGrid.append(card);
  }
  experienceStatus.textContent = visible.length ? `${visible.length} of ${experiences.length} experiences shown in ${cityLabel()}.` : (kind && !experiences.some(a=>a.kind===kind) ? `No ${categoryNames[kind].toLowerCase()} entries in this city catalogue.` : 'No matching experiences. Try another filter.');
}
async function loadExperiences() {
  const request = ++experienceRequest; experiencesReady = false; syncCityReady(); invalidate(); experiences = []; experienceGrid.replaceChildren();
  byId('experience-retry').hidden = true; experienceStatus.textContent = 'Loading experiences…';
  try {
    const data = await getJSON(`/api/v1/cities/${encodeURIComponent(city.value)}/activities`);
    if (request !== experienceRequest) return;
    if (!Array.isArray(data.activities)) throw new Error('Invalid catalogue');
    experiences = data.activities; experiencesReady = true; syncCityReady(); for(const id of selection.keys()) if(!experiences.some(a=>a.id===id)){selection.delete(id);invalidate();} renderSelection(); renderExperiences();
  } catch(error) { if(request === experienceRequest){ experienceStatus.textContent = 'Unable to load experiences. Please retry.'; byId('experience-retry').hidden = false; } }
}
byId('experience-kind').addEventListener('change',renderExperiences);
byId('experience-search').addEventListener('input',renderExperiences);
byId('experience-retry').addEventListener('click',loadExperiences);
let generationRequest = 0;
function resetItinerary() {
  clearEnrichment();
  clearRouteMap();
  generationRequest++;
  byId('generate-itinerary').disabled = !validatedTrip;
  byId('generation-status').textContent = '';
  byId('itinerary-result').replaceChildren();
}
function activityLabel(id) {
  if(id.startsWith("MEAL:")) { const meal=id.split(":").pop(); return meal.charAt(0).toUpperCase()+meal.slice(1); }
  if(id.startsWith("REST:")) return "Rest break";
  return experiences.find(a=>a.id===id)?.name || id;
}
function renderItinerary(data, trip) {
  const root = byId('itinerary-result'); root.replaceChildren();
  const add = (parent, tag, value) => { const el = document.createElement(tag); el.textContent = value; parent.append(el); return el; };
  const name = activityLabel;
  const labels = {complete:'All selected experiences scheduled',partial:'Some selected experiences omitted',infeasible:'No feasible schedule under these constraints',undetermined:'Solver could not determine feasibility',validation_failed:'Schedule failed independent validation',invalid_input:'Invalid planning input',model_invalid:'Optimization model invalid'};
  add(root,'p',`Destination: ${cityLabel()}`);
  add(root,'h3',labels[data.status] || 'Planning outcome unavailable');
  add(root,'p',`Solver: ${data.diagnosis?.solver_status || 'Unknown'} · Optimal: ${data.diagnosis?.optimal === true ? 'Yes' : 'Not established'}`);
  if (data.diagnosis?.validated === true && data.validation?.valid === true && ['complete','partial'].includes(data.status)) {
    add(root,'p','Independent validation passed.');
    const metrics = data.metrics || {};
    for (const [key,label] of [['travel_minutes','Estimated travel (min)'],['waiting_minutes','Waiting (min)'],['weighted_coverage','Weighted coverage'],['experience_points','Experience points']]) if(Number.isFinite(metrics[key])) add(root,'p',`${label}: ${metrics[key]}`);
    if(Number.isFinite(data.validation.food_cost_inr)) add(root,'p',`Estimated food cost: ₹${data.validation.food_cost_inr}`);
    const visits = Array.isArray(data.itinerary) ? data.itinerary : [];
    for(let day = new Date(trip.arrival_date+'T00:00:00Z'); day.toISOString().slice(0,10)<=trip.departure_date; day.setUTCDate(day.getUTCDate()+1)) {
      const date = day.toISOString().slice(0,10), section = add(root,'article',''); section.className='timeline-day'; add(section,'h3',date);
      const entries = visits.filter(v=>v.day===date).sort((a,b)=>a.start-b.start);
      if(!entries.length) add(section,'p','No scheduled activities.');
      for(const v of entries) { const row=add(section,'div',''); row.className='timeline-entry'; add(row,'strong',`${clock(v.start)} – ${clock(v.end)} · ${name(v.activity_id)}`); const location=[...byId('hotel').options].find(o=>o.value===v.location_id); add(row,'p',(v.activity_id.startsWith('MEAL:') || v.activity_id.startsWith('REST:') ? 'Approximate area near ' : '') + (location?.textContent || v.location_id)); }
    }
  } else add(root,'p','No validated itinerary is available.');
  const missing = data.diagnosis?.missing || Object.keys(data.omitted || {});
  if(missing.length) add(root,'p',`Unscheduled: ${missing.map(name).join(', ')}`);
  add(root,'p',`Routing: ${data.routing_source || 'Unknown'} · Weather: ${data.weather_status || 'Unknown'}`);
  for(const warning of [...(data.warnings || []),...(data.validation?.warnings || [])]) add(root,'p',typeof warning==='string'?warning:JSON.stringify(warning));
  if(data.alternatives_needed) renderAlternatives(root,trip,generationRequest,data);
  else if(data.status==='undetermined') add(root,'p','The solver did not establish feasibility. Retry generation or adjust your preferences.');
}
byId('online-weather').addEventListener('change',resetItinerary);
byId('generate-itinerary').addEventListener('click',async()=>{
  if(!validatedTrip) return;
  const trip=validatedTrip, request=++generationRequest, button=byId('generate-itinerary'), message=byId('generation-status');
  button.disabled=true; clearEnrichment(); clearRouteMap(); byId('itinerary-result').replaceChildren(); message.textContent='Optimizing your itinerary…';
  try {
    const response=await requestJSON(`/api/v1/itineraries/generate?time_limit=30&online_weather=${byId('online-weather').checked}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(trip)});
    const data=await response.json(); if(request!==generationRequest) return;
    if(!response.ok) throw new Error(typeof data.detail==='string'?data.detail:`Planning request failed (HTTP ${response.status}).`);
    renderItinerary(data,trip); try { showRouteMap(data,trip); } catch(mapError) { clearRouteMap(); byId("route-panel").hidden=false; byId("route-status").textContent="Map unavailable; itinerary remains valid."; } message.textContent=data.status==='undetermined'?'No feasible solution was found within the search limit. This does not prove infeasibility.':'Planning request completed.';
    if(!data.alternatives_needed && data.diagnosis?.validated === true && data.validation?.valid === true && ['complete','partial'].includes(data.status)) loadEnrichment(data,trip,request);
  } catch(error) { if(request===generationRequest) { byId('itinerary-result').replaceChildren(); message.textContent=error.message; } }
  finally { if(request===generationRequest) button.disabled=!validatedTrip; }
});
retry.addEventListener('click', connect); connect();

function clearEnrichment() {
  byId('enrichment-panel').hidden=true;
  byId('enrichment-results').replaceChildren();
  byId('enrichment-status').textContent='';
}
async function loadEnrichment(data,trip,request) {
  const panel=byId('enrichment-panel'), root=byId('enrichment-results'), status=byId('enrichment-status');
  panel.hidden=false; status.textContent='Checking nearby experiences…';
  try {
    const response=await requestJSON(`/api/v1/itineraries/enrichment?online_weather=${byId('online-weather').checked}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({trip,visits:data.itinerary})});
    const result=await response.json();
    if(request!==generationRequest) return;
    if(!response.ok) throw new Error('Recommendation preview unavailable.');
    const add=(parent,tag,text)=>{const el=document.createElement(tag);el.textContent=text;parent.append(el);return el;};
    status.textContent=`${result.total_slack_minutes} min of eligible slack · Weather: ${result.weather_status} · Routing: ${result.routing_source}`;
    let count=0;
    for(const group of result.groups) {
      const slot=group.slot, section=add(root,'article','');section.className='timeline-day';
      add(section,'h3',`${slot.day} · ${clock(slot.start)} – ${clock(slot.end)} · ${slot.slack_minutes} min slack`);
      if(!group.recommendations.length) add(section,'p','No individually feasible additional experiences found.');
      for(const row of group.recommendations) {
        count++; const card=add(section,'div','');card.className='timeline-entry enrichment-card';
        add(card,'h4',row.name);add(card,'p',row.metadata?.description || 'Description unavailable.');
        const image=row.metadata?.image_url;
        if(typeof image==='string' && /^https:\/\//i.test(image)){const img=document.createElement('img');img.src=image;img.alt=row.name;img.loading='lazy';card.append(img);}
        add(card,'p',`${clock(row.visit.start)} – ${clock(row.visit.end)} · Score ${row.score.toFixed(1)}/100`);
        add(card,'p',`${row.candidate.duration} min visit · ${row.candidate.additional_travel_minutes} min extra travel · ${row.candidate.remaining_slack_minutes} min remaining slack · ₹${row.additional_food_cost} extra food cost`);
        add(card,'p',row.reason);
        const label=add(card,'label','');const check=document.createElement('input');check.type='checkbox';check.dataset.activityId=row.visit.activity_id;label.append(check,document.createTextNode(' Shortlist for preview'));
        const dismiss=add(card,'button','Dismiss');dismiss.type='button';dismiss.addEventListener('click',()=>card.remove());
      }
    }
    if(!count) add(root,'p','No additional experiences recommended. Enjoy your free time.');
    else {
      const button=add(root,'button','Preview enriched itinerary'); button.type='button';
      const comparison=add(root,'div','');
      button.addEventListener('click',async()=>{
        const additions=[...new Set([...root.querySelectorAll('input[data-activity-id]:checked')].map(x=>x.dataset.activityId))];
        comparison.replaceChildren();
        if(!additions.length){add(comparison,'p','Select at least one experience.');return;}
        button.disabled=true; add(comparison,'p','Checking joint feasibility…');
        try {
          const response=await requestJSON(`/api/v1/itineraries/enrichment/apply?online_weather=${byId('online-weather').checked}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({trip,visits:data.itinerary,additions})});
          const result=await response.json(); if(request!==generationRequest)return;
          comparison.replaceChildren();
          if(!response.ok || result.status!=='preview') {add(comparison,'p',result.reason || (typeof result.detail==='string'?result.detail:'Unable to validate combined recommendations.'));return;}
          add(comparison,'h3','Original → enriched itinerary');
          for(const [key,label] of [['experiences','Experiences'],['waiting_minutes','Free / waiting minutes'],['travel_minutes','Travel minutes'],['food_cost_inr','Food cost (₹)']]) add(comparison,'p',`${label}: ${result.before[key]} → ${result.after[key]}`);
          const accept=add(comparison,'button','Accept enriched itinerary');accept.type='button';
          const reject=add(comparison,'button','Keep original');reject.type='button';
          reject.onclick=()=>comparison.replaceChildren();
          accept.onclick=()=>{if(request!==generationRequest)return;const next=++generationRequest;clearEnrichment();renderItinerary(result.plan,result.trip);try{showRouteMap(result.plan,result.trip);}catch(e){clearRouteMap();}loadEnrichment(result.plan,result.trip,next);};
        } catch(e){if(request===generationRequest){comparison.replaceChildren();add(comparison,'p','Preview failed; original itinerary unchanged.');}}
        finally{button.disabled=false;}
      });
    }
  } catch(error) {if(request===generationRequest) status.textContent='Recommendations unavailable; your original itinerary is unchanged.';}
}


function renderAlternatives(root,trip,request,data) {
  const add=(parent,tag,text)=>{const el=document.createElement(tag);el.textContent=text;parent.append(el);return el;};
  const panel=add(root,'section',''); panel.className='timeline-day';
  add(panel,'h3','Compare alternative itineraries');
  add(panel,'p','Mandatory experiences are protected. Search is bounded; results are not guaranteed to be globally optimal. Alternatives currently use offline weather.');
  const search=add(panel,'button','Find alternatives'); search.type='button';
  const results=add(panel,'div','');
  const post=async(path,body)=>{const r=await requestJSON(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const d=await r.json();if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:`Request failed (HTTP ${r.status})`);return d;};
  search.onclick=async()=>{
    search.disabled=true;results.replaceChildren();add(results,'p','Searching for validated alternatives…');
    try {
      const output=data.status==='partial' && data.validation?.valid===true ? await post('/api/v1/itineraries/alternatives/from-incumbent',{trip,visits:data.itinerary}) : await post('/api/v1/itineraries/alternatives',trip);
      if(request!==generationRequest)return;
      results.replaceChildren();
      const candidates=(output.alternatives||[]).filter(a=>a.validation?.valid===true && a.result?.validation?.valid===true);
      if(!candidates.length){add(results,'p','No validated alternative found within the search limits. This does not prove that no alternative exists.');return;}
      for(const a of candidates){
        const card=add(results,'article','');card.className='timeline-entry';
        const proposed=a.trip, visits=a.result.visits, m=a.ranking_metrics||{};
        const covered=new Set(visits.map(v=>v.activity_id));
        const missing=Object.keys(trip.selected).filter(id=>!covered.has(id));
        add(card,'h4',`Alternative ${a.rank} — ${a.source==='reduction'?'Reduce selected experiences':'Adjust trip constraints'}`);
        add(card,'p',`${Object.keys(trip.selected).length-missing.length}/${Object.keys(trip.selected).length} original experiences · ${m.travel_minutes??'Unknown'} min travel · ₹${m.food_cost_inr??'Unknown'} estimated food cost`);
        add(card,'p',`Removed: ${missing.map(activityLabel).join(', ')||'None'}`);
        for(const [key,label,format] of [['departure_date','Departure date',String],['daily','Daily hours',v=>`${clock(v.start)}–${clock(v.end)}`],['pace','Pace',String],['food_budget','Food budget',v=>`₹${v}`],['allow_shortening','Flexible shortening',v=>v?'Allowed':'Not allowed']]){
          if(format(trip[key])!==format(proposed[key]))add(card,'p',`${label}: ${format(trip[key])} → ${format(proposed[key])}`);
        }
        const details=add(card,'details','');add(details,'summary','Preview schedule');
        for(const v of [...visits].sort((x,y)=>x.day.localeCompare(y.day)||x.start-y.start))add(details,'p',`${v.day} · ${clock(v.start)}–${clock(v.end)} · ${activityLabel(v.activity_id)}`);
        const accept=add(card,'button','Approve this alternative');accept.type='button';
        const message=add(card,'p','');
        accept.onclick=async()=>{
          if(request!==generationRequest)return;
          const buttons=[...panel.querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);message.textContent='Revalidating your approved alternative…';
          try{
            const approved=await post('/api/v1/itineraries/approve',{original_trip:trip,proposed_trip:proposed,visits,approved:true});
            if(request!==generationRequest)return;
            if(approved.status!=='approved'||approved.validation?.valid!==true)throw new Error('Approval validation failed.');
            const nextTrip=approved.trip;
            const next=++generationRequest;
            validatedTrip=nextTrip;
            byId('departure-date').value=nextTrip.departure_date;byId('daily-start').value=clock(nextTrip.daily.start);byId('daily-end').value=clock(nextTrip.daily.end);byId('pace').value=nextTrip.pace;byId('food-budget').value=nextTrip.food_budget;byId('allow-shortening').checked=nextTrip.allow_shortening;
            selection.clear();for(const [id,priority] of Object.entries(nextTrip.selected))selection.set(id,priority);renderSelection();renderExperiences();
            summary.replaceChildren();tripStatus.textContent='Approved alternative configuration.';
            byId('online-weather').checked=false;
            const plan={status:'complete',diagnosis:{validated:true,solver_status:a.result.status,optimal:a.result.status==='OPTIMAL',missing:[]},validation:approved.validation,itinerary:approved.itinerary,metrics:a.result,routing_source:approved.validation.routing_source,weather_status:'offline_requested',alternatives_needed:false};
            clearEnrichment();renderItinerary(plan,nextTrip);try{showRouteMap(plan,nextTrip);}catch(e){clearRouteMap();}loadEnrichment(plan,nextTrip,next);
            byId('generation-status').textContent='Alternative approved and independently validated. Online weather disabled for this alternative.';
          }catch(e){if(request===generationRequest){message.textContent=e.message+' Original itinerary unchanged.';buttons.forEach(b=>b.disabled=false);}}
        };
      }
      const keep=add(results,'button','Keep original configuration');keep.type='button';keep.onclick=()=>results.replaceChildren();
    }catch(e){if(request===generationRequest){results.replaceChildren();add(results,'p',e.message+' Original itinerary unchanged.');}}
    finally{if(request===generationRequest)search.disabled=false;}
  };
}
