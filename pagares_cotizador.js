/* ============================================================
   COTIZADOR — pestaña PAGARÉS (reemplaza a Validar)
   Detecta las facturas FINANCIADAS de VENTAS (desde la N° PG_DESDE) que todavía no tienen
   pagaré, arma el pagaré con cliente, RUC, monto y vencimiento, lo guarda en Supabase y
   genera el link para que el cliente lo firme en el portal (validar.html).
   Usa: pagare_doc.js, sbRpc(), getAdminKey() y los datos de la app.
   ============================================================ */
var PG_DESDE = 774;     // primera factura con pagaré automático (de aquí en adelante)
var PG_PORTAL = 'https://dgbenedettini.github.io/Cotizador/validar.html?token=';
var _pg = {lista: [], sel: {}, filtro: ''};

function pgDatos(){ return window.__LS_DATA__ || (typeof APP_DATA !== 'undefined' ? APP_DATA : {}); }
function pgEsc(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
function pgUSD(n){ return 'USD ' + Number(n || 0).toLocaleString('es-PY', {maximumFractionDigits: 2}); }
function pgIso(ddmm){ var p = String(ddmm || '').split('/'); return p.length === 3 ? p[2] + '-' + ('0'+p[1]).slice(-2) + '-' + ('0'+p[0]).slice(-2) : ''; }
function pgDdmm(iso){ var p = String(iso || '').slice(0,10).split('-'); return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : ''; }
function pgNorm(s){ return String(s || '').toUpperCase().replace(/S\.\s*A\.?/g, 'SA').replace(/E\.\s*A\.\s*S\.?/g, 'EAS').replace(/[^A-Z0-9]/g, ''); }

/* RUC y razón social según FACTURACION HISTORICA (hoja CONFIG) */
function pgRuc(cliente){
  var R = pgDatos().rucs || {}, k = pgNorm(cliente);
  for(var nombre in R){ if(pgNorm(nombre) === k) return {ruc: R[nombre], nombre: nombre.trim()}; }
  return null;
}

/* Facturas financiadas de VENTAS, agrupadas por N° de factura */
function pgFacturas(){
  var V = pgDatos().ventas || {}, F = {};
  Object.keys(V).forEach(function(cli){
    (V[cli] || []).forEach(function(v){
      if(String(v.condicion || '').trim().toUpperCase() !== 'FINANCIADO') return;
      var f = String(v.factura || '').trim(); if(!f) return;
      var n = parseInt(pagareNumeroFactura(f), 10); if(!(n >= PG_DESDE)) return;
      var o = F[f] || (F[f] = {factura: f, num: n, clientes: {}, lineas: [], total: 0, vtos: {}, fechas: {}});
      o.clientes[cli] = 1;
      o.lineas.push({producto: v.producto, lab: v.lab, volumen: v.volumen, precio: v.precio, total: v.total, factura: f});
      o.total += v.total || 0;
      if(v.vto) o.vtos[v.vto] = 1;
      if(v.fecha_fact) o.fechas[v.fecha_fact] = 1;
    });
  });
  return Object.keys(F).map(function(k){
    var o = F[k]; o.cliente = Object.keys(o.clientes)[0]; o.total = Math.round(o.total * 100) / 100;
    var avisos = [];
    if(Object.keys(o.clientes).length > 1) avisos.push('tiene ' + Object.keys(o.clientes).length + ' clientes distintos');
    if(Object.keys(o.vtos).length > 1) avisos.push('vencimientos distintos');
    if(!Object.keys(o.vtos).length) avisos.push('sin vencimiento');
    if(!pgRuc(o.cliente)) avisos.push('cliente sin RUC en FACTURACION HISTORICA');
    if(o.total <= 0) avisos.push('total en cero o negativo');
    o.avisos = avisos;
    return o;
  }).sort(function(a, b){ return b.num - a.num; });
}

async function cargarPagares(){
  var el = document.getElementById('pg-cuerpo'); if(!el) return;
  var hayCampos = Object.keys(pgDatos().ventas || {}).some(function(c){ return (pgDatos().ventas[c] || []).some(function(v){ return 'factura' in v; }); });
  var k = getAdminKey(); if(!k){ el.innerHTML = '<div class="empty">Falta la clave interna.</div>'; return; }
  el.innerHTML = '<div class="empty">Cargando&hellip;</div>';
  try{ _pg.lista = await sbRpc('admin_listar_pagares', {p_admin_key: k}) || []; }
  catch(e){ el.innerHTML = '<div class="empty">No se pudo cargar: ' + pgEsc(e.message) + '</div>'; return; }
  _pg.sel = {};
  _pg.hayCampos = hayCampos;
  pgRender();
}

function pgRender(){
  var el = document.getElementById('pg-cuerpo'); if(!el) return;
  var usadas = {};
  _pg.lista.forEach(function(p){ if(p.estado !== 'anulado') (p.facturas || []).forEach(function(f){ usadas[f] = p.numero; }); });
  var q = pgNorm(_pg.filtro);
  var ok = function(nombre){ return !q || pgNorm(nombre).indexOf(q) >= 0; };
  var sinPg = pgFacturas().filter(function(f){ return !usadas[f.factura] && ok(f.cliente); });
  var pend = _pg.lista.filter(function(p){ return p.estado === 'pendiente' && ok(p.razon_social); });
  var firm = _pg.lista.filter(function(p){ return p.estado === 'firmado' && ok(p.razon_social); });
  var anul = _pg.lista.filter(function(p){ return p.estado === 'anulado' && ok(p.razon_social); });
  var h = '';

  h += '<div class="pg-tt">Facturas financiadas sin pagar&eacute; <span>desde la N&deg; ' + PG_DESDE + '</span></div>';
  if(!_pg.hayCampos) h += '<div class="pg-nota">Los datos todav&iacute;a no traen el N&deg; de factura: aparecen despu&eacute;s de la pr&oacute;xima actualizaci&oacute;n autom&aacute;tica.</div>';
  else if(!sinPg.length) h += '<div class="pg-nota">No hay facturas financiadas nuevas pendientes de pagar&eacute;.</div>';
  sinPg.forEach(function(f){
    var vto = Object.keys(f.vtos)[0] || '';
    h += '<div class="pg-it' + (f.avisos.length ? ' pg-warn' : '') + '">'
      + '<div class="pg-r"><label class="pg-chk"><input type="checkbox" ' + (_pg.sel[f.factura] ? 'checked ' : '') + 'onchange="pgSel(\'' + f.factura + '\',this.checked)"></label>'
      + '<div style="flex:1;min-width:0"><div class="pg-nm">' + pgEsc(f.cliente) + '</div>'
      + '<div class="pg-sb">Fc ' + pgEsc(f.factura) + ' &middot; ' + pgEsc(Object.keys(f.fechas)[0] || '') + ' &middot; <b>' + pgUSD(f.total) + '</b>' + (vto ? ' &middot; vence ' + pgEsc(vto) : '') + '</div>'
      + (f.avisos.length ? '<div class="pg-av">Revisar: ' + pgEsc(f.avisos.join(' · ')) + '</div>' : '')
      + '</div><span class="pg-ch pg-c1">SIN PAGAR&Eacute;</span></div>'
      + '<div class="pg-bt"><button class="pg-g" onclick="pgAbrirGenerar([\'' + f.factura + '\'])">Generar pagar&eacute;</button></div></div>';
  });
  var nSel = Object.keys(_pg.sel).length;
  if(nSel > 1) h += '<div class="pg-union"><span>' + nSel + ' facturas elegidas</span><button onclick="pgAbrirGenerar(Object.keys(_pg.sel))">Unir en un pagar&eacute;</button></div>';

  h += '<div class="pg-tt">Pendientes de firma</div>';
  if(!pend.length) h += '<div class="pg-nota">Ninguno.</div>';
  pend.forEach(function(p){
    h += '<div class="pg-it"><div class="pg-r"><div style="flex:1;min-width:0"><div class="pg-nm">' + pgEsc(p.razon_social) + '</div>'
      + '<div class="pg-sb">Pagar&eacute; N&deg; ' + pgEsc(p.numero) + ' &middot; <b>' + pgUSD(p.monto) + '</b> &middot; vence ' + pgDdmm(p.vencimiento) + '</div>'
      + '<div class="pg-sb">' + (p.enviado_en ? 'Enviado el ' + new Date(p.enviado_en).toLocaleDateString('es-PY') : 'Generado el ' + new Date(p.creado_en).toLocaleDateString('es-PY') + ', todav&iacute;a sin enviar') + '</div></div>'
      + '<span class="pg-ch ' + (p.enviado_en ? 'pg-c2">ENVIADO' : 'pg-c1">SIN ENVIAR') + '</span></div>'
      + '<div class="pg-bt"><button class="pg-g" onclick="pgWhatsApp(\'' + p.id + '\')">Enviar WhatsApp</button>'
      + '<button onclick="pgCopiar(\'' + p.id + '\')">Copiar link</button><button onclick="pgPdf(\'' + p.id + '\')">Ver PDF</button>'
      + '<button class="pg-x" onclick="pgAnular(\'' + p.id + '\')">Anular</button></div></div>';
  });

  h += '<div class="pg-tt">Firmados</div>';
  if(!firm.length) h += '<div class="pg-nota">Ninguno todav&iacute;a.</div>';
  firm.forEach(function(p){
    h += '<div class="pg-it"><div class="pg-r"><div style="flex:1;min-width:0"><div class="pg-nm">' + pgEsc(p.razon_social) + '</div>'
      + '<div class="pg-sb">Pagar&eacute; N&deg; ' + pgEsc(p.numero) + ' &middot; <b>' + pgUSD(p.monto) + '</b> &middot; vence ' + pgDdmm(p.vencimiento) + '</div>'
      + '<div class="pg-sb">Firmado el ' + new Date(p.firmado_en).toLocaleString('es-PY', {day:'2-digit', month:'2-digit', year:'numeric', hour:'2-digit', minute:'2-digit'}) + ' por ' + pgEsc(p.firma_aclaracion || '') + '</div></div>'
      + '<span class="pg-ch pg-c3">FIRMADO</span></div>'
      + '<div class="pg-bt"><button class="pg-g" onclick="pgPdf(\'' + p.id + '\')">&#11015; PDF firmado</button></div></div>';
  });
  if(anul.length) h += '<div class="pg-tt">Anulados</div>' + anul.map(function(p){
    return '<div class="pg-it pg-anul"><div class="pg-sb">' + pgEsc(p.razon_social) + ' &middot; N&deg; ' + pgEsc(p.numero) + ' &middot; ' + pgUSD(p.monto) + '</div></div>';
  }).join('');
  el.innerHTML = h;
}

function pgSel(f, on){ if(on) _pg.sel[f] = 1; else delete _pg.sel[f]; pgRender(); }
function pgBuscar(v){ _pg.filtro = v; pgRender(); }
function pgItem(id){ return _pg.lista.filter(function(p){ return p.id === id; })[0]; }

/* ---------- Generar (revisar datos + vista previa) ---------- */
function pgAbrirGenerar(facturas){
  var todas = pgFacturas(), fs = todas.filter(function(f){ return facturas.indexOf(f.factura) >= 0; });
  if(!fs.length) return;
  var clientes = {}; fs.forEach(function(f){ Object.keys(f.clientes).forEach(function(c){ clientes[c] = 1; }); });
  if(Object.keys(clientes).length > 1 && !confirm('Las facturas elegidas son de clientes distintos (' + Object.keys(clientes).join(', ') + '). ¿Seguir igual?')) return;
  fs.sort(function(a, b){ return a.num - b.num; });
  var cli = fs[0].cliente, r = pgRuc(cli);
  var vtos = {}, fechas = [];
  fs.forEach(function(f){ Object.keys(f.vtos).forEach(function(v){ vtos[v] = 1; }); Object.keys(f.fechas).forEach(function(x){ fechas.push(pgIso(x)); }); });
  var vto = Object.keys(vtos).map(pgIso).sort().pop() || '';
  var emision = fechas.sort().pop() || new Date().toISOString().slice(0,10);
  var monto = Math.round(fs.reduce(function(s, f){ return s + f.total; }, 0) * 100) / 100;
  var avisos = []; fs.forEach(function(f){ f.avisos.forEach(function(a){ avisos.push('Fc ' + f.factura + ': ' + a); }); });
  if(Object.keys(vtos).length > 1) avisos.push('Las facturas tienen vencimientos distintos (' + Object.keys(vtos).join(', ') + '): se propone el último, revisalo.');
  _pg.gen = {facturas: fs.map(function(f){ return f.factura; }), lineas: [].concat.apply([], fs.map(function(f){ return f.lineas; }))};

  var ov = pgOverlay();
  ov.innerHTML = '<div class="pg-box"><div class="pg-hd"><b>Pagar&eacute; N&deg; ' + pagareNumero(_pg.gen.facturas) + '</b><span onclick="pgCerrar()">&times;</span></div>'
    + (avisos.length ? '<div class="pg-av" style="margin-bottom:10px">' + avisos.map(pgEsc).join('<br>') + '</div>' : '')
    + '<div class="pg-f"><label>Deudor (raz&oacute;n social)</label><input type="text" id="pg-deudor" value="' + pgEsc(r ? r.nombre : cli) + '" oninput="pgPrevia()"></div>'
    + '<div class="pg-f"><label>RUC</label><input type="text" id="pg-ruc" value="' + pgEsc(r ? r.ruc : '') + '" placeholder="Falta en FACTURACION HISTORICA" oninput="pgPrevia()"></div>'
    + '<div class="pg-f2"><div class="pg-f"><label>Monto USD</label><input type="number" step="0.01" id="pg-monto" value="' + monto + '" oninput="pgPrevia()"></div>'
    + '<div class="pg-f"><label>Vencimiento</label><input type="date" id="pg-vto" value="' + vto + '" oninput="pgPrevia()"></div></div>'
    + '<div class="pg-f"><label>Fecha del pagar&eacute;</label><input type="date" id="pg-emision" value="' + emision + '" oninput="pgPrevia()"></div>'
    + '<div class="pg-f"><label>Facturas (' + fs.length + ') &middot; total en VENTAS ' + pgUSD(monto) + '</label><div class="pg-lin">'
    + _pg.gen.lineas.map(function(l){ return '<div><span>' + pgEsc(l.factura.replace(/^\d+-/, '')) + ' &middot; ' + pgEsc(l.producto) + ' &middot; ' + (l.volumen != null ? Number(l.volumen).toLocaleString('es-PY') + ' u' : '') + '</span><span>' + pgUSD(l.total) + '</span></div>'; }).join('')
    + '</div></div>'
    + '<div class="pg-f"><label>As&iacute; lo va a ver el cliente</label><div id="pg-previa"></div></div>'
    + '<div id="pg-err"></div>'
    + '<div class="pg-bt"><button onclick="pgCerrar()">Cancelar</button><button class="pg-g" id="pg-btn-gen" onclick="pgGenerar()">Generar pagar&eacute;</button></div></div>';
  pgPrevia();
}
function pgDatosForm(){
  return {facturas: _pg.gen.facturas, deudor: document.getElementById('pg-deudor').value.trim(), ruc: document.getElementById('pg-ruc').value.trim(),
          monto: parseFloat(document.getElementById('pg-monto').value), vencimiento: document.getElementById('pg-vto').value,
          fecha_emision: document.getElementById('pg-emision').value, lugar: 'Filadelfia'};
}
function pgPrevia(){
  var d = pgDatosForm(), el = document.getElementById('pg-previa'); if(!el) return;
  if(!(d.monto > 0) || !d.vencimiento || !d.fecha_emision){ el.innerHTML = '<div class="pg-nota">Complet&aacute; monto, vencimiento y fecha.</div>'; return; }
  el.innerHTML = pagareVistaHtml(pagareArmarDocumento(d), null);
}
async function pgGenerar(){
  var d = pgDatosForm(), err = document.getElementById('pg-err'), msg = '';
  if(!d.deudor) msg = 'Falta el deudor.'; else if(!d.ruc) msg = 'Falta el RUC.'; else if(!(d.monto > 0)) msg = 'Monto inválido.';
  else if(!d.vencimiento) msg = 'Falta el vencimiento.'; else if(!d.fecha_emision) msg = 'Falta la fecha del pagaré.';
  if(msg){ err.innerHTML = '<div class="pg-av">' + msg + '</div>'; return; }
  var btn = document.getElementById('pg-btn-gen'); btn.disabled = true; btn.textContent = 'Generando...';
  try{
    var res = await sbRpc('admin_crear_pagare', {p_admin_key: getAdminKey(), p_ruc: d.ruc, p_razon_social: d.deudor, p_facturas: d.facturas,
      p_numero: pagareNumero(d.facturas), p_monto: d.monto, p_vencimiento: d.vencimiento, p_fecha_emision: d.fecha_emision,
      p_detalle: _pg.gen.lineas, p_documento: pagareArmarDocumento(d), p_lugar: d.lugar});
    await cargarPagares();
    var p = _pg.lista.filter(function(x){ return x.token === res.token; })[0];
    var ov = pgOverlay();
    ov.innerHTML = '<div class="pg-box"><div class="pg-hd"><b>&#10003; Pagar&eacute; generado</b><span onclick="pgCerrar()">&times;</span></div>'
      + '<div class="pg-sb" style="margin-bottom:14px">N&deg; ' + pgEsc(p.numero) + ' &middot; ' + pgEsc(p.razon_social) + ' &middot; ' + pgUSD(p.monto) + '. Envi&aacute;selo al cliente para que lo firme.</div>'
      + '<div class="pg-bt"><button class="pg-g" onclick="pgWhatsApp(\'' + p.id + '\')">Enviar por WhatsApp</button><button onclick="pgCopiar(\'' + p.id + '\')">Copiar link</button></div></div>';
  }catch(e){
    err.innerHTML = '<div class="pg-av">' + pgEsc(e.message) + '</div>'; btn.disabled = false; btn.textContent = 'Generar pagaré';
  }
}

/* ---------- Enviar / copiar / PDF / anular ---------- */
function pgLink(p){ return PG_PORTAL + p.token; }
function pgMensaje(p){
  return 'Hola! Te enviamos el pagaré N° ' + p.numero + ' por ' + pgUSD(p.monto) + ' (vence ' + pgDdmm(p.vencimiento) + ') correspondiente a la factura '
    + (p.facturas || []).join(' / ') + ', para que lo firmes desde este link:\n' + pgLink(p) + '\n\nLatitud Sur';
}
async function pgMarcarEnviado(p){
  if(p.enviado_en) return;
  try{ await sbRpc('admin_marcar_pagare_enviado', {p_admin_key: getAdminKey(), p_id: p.id}); p.enviado_en = new Date().toISOString(); pgRender(); }catch(e){}
}
function pgWhatsApp(id){
  var p = pgItem(id); if(!p) return;
  window.open('https://wa.me/?text=' + encodeURIComponent(pgMensaje(p)), '_blank');
  pgMarcarEnviado(p);
}
function pgCopiar(id){
  var p = pgItem(id); if(!p) return;
  var t = pgMensaje(p);
  (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function(){ alert('Mensaje con el link copiado.'); }).catch(function(){ prompt('Copiá este link:', pgLink(p)); });
  pgMarcarEnviado(p);
}
async function pgPdf(id){
  try{
    var r = await sbRpc('admin_ver_pagare', {p_admin_key: getAdminKey(), p_id: id});
    var firma = r.estado === 'firmado' ? {png: r.firma_png, aclaracion: r.firma_aclaracion, ci: r.firma_ci, firmado_en: r.firmado_en, ip: r.ip, user_agent: r.user_agent, hash: r.hash} : null;
    await pagareDescargar(r.documento, firma);
  }catch(e){ alert('No se pudo generar el PDF: ' + e.message); }
}
async function pgAnular(id){
  var p = pgItem(id); if(!p) return;
  if(!confirm('¿Anular el pagaré N° ' + p.numero + ' de ' + p.razon_social + '? El cliente ya no lo va a ver y la(s) factura(s) vuelven a quedar sin pagaré.')) return;
  try{ await sbRpc('admin_anular_pagare', {p_admin_key: getAdminKey(), p_id: id}); await cargarPagares(); }
  catch(e){ alert('Error: ' + e.message); }
}
function pgOverlay(){
  var ov = document.getElementById('pg-ov');
  if(!ov){ ov = document.createElement('div'); ov.id = 'pg-ov'; ov.className = 'pg-ov'; ov.onclick = function(e){ if(e.target === ov) pgCerrar(); }; document.body.appendChild(ov); }
  ov.style.display = 'flex'; return ov;
}
function pgCerrar(){ var ov = document.getElementById('pg-ov'); if(ov){ ov.style.display = 'none'; ov.innerHTML = ''; } }
