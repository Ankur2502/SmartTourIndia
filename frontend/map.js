'use strict';
let itineraryMap = null, mapLayer = null, mapDays = [], mapLocations = new Map();
function clearRouteMap() {
  if (itineraryMap) itineraryMap.remove();
  itineraryMap = null; mapLayer = null; mapDays = []; mapLocations.clear();
  document.getElementById('route-panel').hidden = true;
}
function routeStops(trip, visits, date) {
  const start = date === trip.arrival_date ? trip.arrival_location || trip.hotel_id : trip.hotel_id;
  const end = date === trip.departure_date ? trip.departure_location || trip.hotel_id : trip.hotel_id;
  return [{location_id:start,label:'Start reference point',kind:'endpoint'}, ...visits.filter(v=>v.day===date).sort((a,b)=>a.start-b.start).map(v=>({...v,label:activityLabel(v.activity_id),kind:v.activity_id.startsWith('MEAL:')?'meal':v.activity_id.startsWith('REST:')?'rest':experiences.find(a=>a.id===v.activity_id)?.kind || 'sightseeing'})), {location_id:end,label:'End reference point',kind:'endpoint'}];
}
function drawRouteDay() {
  const date = byId('route-day').value, day = mapDays.find(d=>d.date===date);
  if (!day || !itineraryMap) return;
  mapLayer.clearLayers();
  const bounds = [], coords = [], counts = new Map(); let missing = 0;
  for (const [i,stop] of day.stops.entries()) {
    const loc = mapLocations.get(stop.location_id);
    if (!loc || !Number.isFinite(loc.latitude) || !Number.isFinite(loc.longitude)) { coords.push(null); missing++; continue; }
    const point = [loc.latitude,loc.longitude]; coords.push(point); bounds.push(point);
    const key = point.join(','); const existing = counts.get(key);
    const line = document.createElement('p'); line.textContent = `${i+1}. ${stop.label}${Number.isFinite(stop.start)?' · '+clock(stop.start)+' – '+clock(stop.end):''} (${stop.kind})`;
    if (existing) { existing.content.append(line); existing.numbers.push(i+1); existing.marker.setIcon(routeIcon(existing.numbers, 'mixed')); continue; }
    const content = document.createElement('div'); const heading = document.createElement('strong'); heading.textContent=loc.name; content.append(heading,line);
    const marker = L.marker(point,{icon:routeIcon([i+1],stop.kind),title:loc.name}).bindPopup(content).addTo(mapLayer);
    counts.set(key,{content,marker,numbers:[i+1]});
  }
  for(let i=1;i<coords.length;i++) if(coords[i-1]&&coords[i]) L.polyline([coords[i-1],coords[i]],{color:'#356b59',dashArray:'7 8',weight:3}).addTo(mapLayer);
  if(bounds.length) itineraryMap.fitBounds(bounds,{padding:[35,35],maxZoom:15});
  byId('route-status').textContent = missing ? `${missing} stops lack coordinates; affected connections are omitted.` : 'Numbered stops follow the schedule; dashed lines are straight-line connections, not road routes.';
}
function routeIcon(numbers,kind) { return L.divIcon({className:'route-pin '+kind,html:numbers.join(' / '),iconSize:[36,36],iconAnchor:[18,18]}); }
function showRouteMap(data,trip) {
  clearRouteMap();
  if (!(data.diagnosis?.validated === true && data.validation?.valid === true && ['complete','partial'].includes(data.status))) return;
  byId('route-panel').hidden=false;
  if (!window.L) { byId('route-status').textContent='Map library unavailable. Your itinerary remains available; check internet connectivity and reload.'; return; }
  mapLocations = new Map(catalogueLocations.map(l=>[l.id,l]));
  const visits = Array.isArray(data.itinerary)?data.itinerary:[];
  for(let day=new Date(trip.arrival_date+'T00:00:00Z');day.toISOString().slice(0,10)<=trip.departure_date;day.setUTCDate(day.getUTCDate()+1)) {
    const date=day.toISOString().slice(0,10); mapDays.push({date,stops:routeStops(trip,visits,date)});
  }
  byId('route-day').replaceChildren(...mapDays.map(d=>new Option(d.date,d.date)));
  const reference = mapLocations.get(trip.hotel_id);
  const valid = l => l && Number.isFinite(l.latitude) && Number.isFinite(l.longitude);
  const center = valid(reference) ? reference : [...mapLocations.values()].find(valid);
  if (!center) { byId('route-status').textContent='No valid catalogue coordinates for this city.'; return; }
  itineraryMap=L.map('route-map').setView([center.latitude,center.longitude],12);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).on('tileerror',()=>{byId('route-status').textContent='Some map tiles unavailable. Stop markers and estimated connections remain available.';}).addTo(itineraryMap);
  mapLayer=L.layerGroup().addTo(itineraryMap); itineraryMap.invalidateSize(); drawRouteDay();
}
document.getElementById('route-day').addEventListener('change',drawRouteDay);
