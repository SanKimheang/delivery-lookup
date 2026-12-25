// Deploy as a web app with access restricted to Only myself.
const SHEET_ID = '1JJxxZ06tx7MaiIGUTdv3hbM0vqiXiJR7rVPkrQEuqUs';
const TAB_NAME = ''; // Optional exact tab name. Defaults to the first tab.

function getDeliveries() {
  const book = SpreadsheetApp.openById(SHEET_ID);
  const tab = TAB_NAME ? book.getSheetByName(TAB_NAME) : book.getSheets()[0];
  if (!tab) throw new Error('Check TAB_NAME in Code.gs.');
  const [header, ...data] = tab.getDataRange().getDisplayValues();
  const fields = ['LocationType','CustomerName','Address','PaymentStatus','CustomerPhone','PageNumber','Timestamp'];
  const normalize = value => value.toLowerCase().replace(/[\s_-]/g, '');
  const names = header.map(normalize);
  const indexes = fields.map(field => {
    const name = normalize(field);
    const i = names.indexOf(name);
    if (i < 0 || i !== names.lastIndexOf(name)) throw new Error('Missing or duplicate header in row 1: ' + field);
    return i;
  });
  const rows = data.map(row => Object.fromEntries(fields.map((field,i) => [field,row[indexes[i]] || ''])))
    .filter(row => Object.values(row).some(value => value.trim()));
  return {fields, rows, source: tab.getName()};
}

function doGet() {
  return HtmlService.createHtmlOutput(`
<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Delivery lookup</title>
<style>
*{box-sizing:border-box}body{margin:6vh auto;padding:0 4%;max-width:1550px;background:#f3f6f8;color:#162e40;font:15px system-ui}
h1{letter-spacing:-1px;font-size:34px}section,footer{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
input,button,select{font:inherit;border:1px solid #cad6dd;border-radius:8px;padding:12px;background:white;color:inherit}
input{flex:1;min-width:200px}button{cursor:pointer}button:disabled{opacity:.45;cursor:default}#refresh{background:#00685c;color:white}
div{overflow:auto;border-radius:10px;background:white;max-height:62vh}table{border-collapse:collapse;width:100%;text-align:left}
td,th{padding:16px;border-bottom:1px solid #e5ebef;white-space:pre-wrap;min-width:120px;overflow-wrap:anywhere}
th{background:#183649;color:white;position:sticky;top:0;white-space:nowrap;font-size:13px}td:nth-child(3){min-width:220px}
footer{justify-content:flex-end;margin-top:16px}p{color:#506679}
</style>
<h1>Delivery lookup</h1>
<section><input id="search" type="search" placeholder="Search all seven fields" aria-label="Search deliveries">
<select id="status" aria-label="Payment status"><option value="">All payment statuses</option></select>
<button id="refresh">Refresh</button></section>
<p id="summary" role="status"></p>
<div><table><thead></thead><tbody></tbody></table></div>
<footer><button id="prev">Previous</button><span id="page"></span><button id="next">Next</button></footer>
<script>
const get = id => document.getElementById(id)
let data, page = 0
function row(values, tag) {
  const tr = document.createElement('tr')
  for (const value of values) {
    const cell = document.createElement(tag)
    cell.textContent = value
    tr.append(cell)
  }
  return tr
}
function render() {
  const term = get('search').value.trim().toLowerCase()
  const status = get('status').value
  const rows = data.rows.filter(r => (!status || r.PaymentStatus === status) &&
    Object.values(r).some(v => v.toLowerCase().includes(term)))
  const pages = Math.ceil(rows.length / 50)
  get('summary').textContent = data.source + ' · ' + rows.length + ' matching deliveries'
  document.querySelector('tbody').replaceChildren(...rows.slice(page*50,page*50+50).map(r => row(data.fields.map(f => r[f]),'td')))
  get('page').textContent = pages ? (page+1)+' / '+pages : ''
  get('prev').disabled = !page
  get('next').disabled = page+1 >= pages
}
async function refresh() {
  get('refresh').disabled = true
  get('summary').textContent = 'Loading deliveries…'
  document.querySelector('footer').style.display = 'none'
  document.querySelector('table').hidden = true
  data = null
  try {
    const result = await new Promise((resolve, reject) => {
      google.script.run.withSuccessHandler(resolve).withFailureHandler(reject).getDeliveries()
    })
    data = result
    const status = get('status'), saved = status.value
    status.length = 1
    for (const value of new Set(data.rows.map(r => r.PaymentStatus).filter(Boolean))) status.add(new Option(value,value))
    status.value = saved
    if (status.selectedIndex < 0) status.selectedIndex = 0
    document.querySelector('thead').replaceChildren(row(data.fields,'th'))
    page = 0
    render()
    document.querySelector('table').hidden = false
    document.querySelector('footer').style.display = 'flex'
  } catch (error) { get('summary').textContent = error.message }
  finally { get('refresh').disabled = false }
}
get('search').oninput = get('status').onchange = () => { page = 0; if(data) render() }
get('prev').onclick = () => { page--; render() }
get('next').onclick = () => { page++; render() }
get('refresh').onclick = refresh
refresh()
</script></html>
    `).setTitle('Delivery lookup').addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
