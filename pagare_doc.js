/* ============================================================
   PAGARÉ — documento, vista y PDF (lo usan el Cotizador y el portal de clientes)
   El texto es el de PAGARE A LA ORDEN de Latitud Sur. Se guarda "congelado" en la base
   al generarlo, y el cliente firma exactamente ese texto.
   ============================================================ */
var PAGARE_LOGO='data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEA3ADcAAD/2wBDAAIBAQEBAQIBAQECAgICAgQDAgICAgUEBAMEBgUGBgYFBgYGBwkIBgcJBwYGCAsICQoKCgoKBggLDAsKDAkKCgr/2wBDAQICAgICAgUDAwUKBwYHCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgr/wAARCADYAVsDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwD9/KKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAoJAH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bknsQwyCDkVi6z+yzot/8XNH1uy06wh8I6f4BvfDk2ixx4ys8qNhRjG3apz7/jSlHFb36ikq2/mVPAXxF/ah+MXg7/hangnSvCuj6PqETXPhvS9atbl7q5typ8tp2SQLGW4YBQcBhnNYWrftq67H8E7Px/J4Ws9C1RPGLeG/EX9tM8lnpFxG5WaV2iwzR9NrcD5hkjBq94H8Jfte/A7wtp/wh8F6P4X8VaTYq9vpfiHVtUltZrS1H+pSWEI3mlB8uVZchR0rU8MfA/4rfCn4TyaH4NvfD+u69rWvXGr+LE162kW1vprghpkh258oZG1dwbAHOaF7To35/wDAD949r+Z1Xwb8Y+P/ABfqF9fa/wCKfBusaR5cY0+98LTSb95GWWRWdwOMEYbPqK9Gjz0XpXzz+z1+zx428NfGe++OHiLwL4d8E/btLayvPDnhe7aeO/l8zcLmZ9iLuA4AVc8nJPFfQ9shA/Gt6HNKn739I2pOXLqO8vPc0qICdxFSYx0FFbmhGyPnqKbsLHBqbA9KMD0osFyMQAHIpFQj5iKlopcoDFXNPooqgCiiigAooooAKKKKACiiigAooooAOc02SPfTqKAIzbRH+GnCNQMAU6igBuwdqdRRQAUEBhg0UUARmBD0Wj7On90VJRQBH5C+lIbZc5CipaKAIzbJtwFFAg5+YCpKKAIjb88DilNsvZakooAj+zL1xSfZY+u3mpaKLdQI/s6elJ9mXHRalooAjMCkYApptV9BU1FAEf2ZSMkDNAtkzkipKKVgIxAg/hFSBQvAFFFMAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooA//2Q==';
var PAGARE_MESES=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];

function pagareLetras(n){
  var U=['','UNO','DOS','TRES','CUATRO','CINCO','SEIS','SIETE','OCHO','NUEVE','DIEZ','ONCE','DOCE','TRECE','CATORCE','QUINCE',
         'DIECISEIS','DIECISIETE','DIECIOCHO','DIECINUEVE','VEINTE','VEINTIUNO','VEINTIDOS','VEINTITRES','VEINTICUATRO','VEINTICINCO',
         'VEINTISEIS','VEINTISIETE','VEINTIOCHO','VEINTINUEVE'];
  var D=['','','','TREINTA','CUARENTA','CINCUENTA','SESENTA','SETENTA','OCHENTA','NOVENTA'];
  var C=['','CIENTO','DOSCIENTOS','TRESCIENTOS','CUATROCIENTOS','QUINIENTOS','SEISCIENTOS','SETECIENTOS','OCHOCIENTOS','NOVECIENTOS'];
  function menorMil(x){
    if(x===0) return '';
    if(x===100) return 'CIEN';
    var c=Math.floor(x/100), r=x%100, s=C[c];
    if(r){ var t=r<30?U[r]:D[Math.floor(r/10)]+(r%10?' Y '+U[r%10]:''); s=(s?s+' ':'')+t; }
    return s;
  }
  function entero(x){
    if(x===0) return 'CERO';
    var partes=[], mill=Math.floor(x/1000000), miles=Math.floor((x%1000000)/1000), resto=x%1000;
    if(mill) partes.push(mill===1?'UN MILLON':entero(mill).replace(/UNO$/,'UN')+' MILLONES');
    if(miles) partes.push(miles===1?'MIL':menorMil(miles).replace(/UNO$/,'UN')+' MIL');
    if(resto) partes.push(menorMil(resto));
    return partes.join(' ');
  }
  var cent=Math.round(n*100), ent=Math.floor(cent/100), dec=cent%100;
  return entero(ent)+' CON '+(dec<10?'0':'')+dec+'/100';
}
function pagareMonto(n){ return Number(n).toLocaleString('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2}); }
function pagareFecha(iso){ var p=String(iso).slice(0,10).split('-'); return p[2]+'/'+p[1]+'/'+p[0]; }
function pagareNumeroFactura(f){ var m=String(f||'').match(/(\d+)\s*$/); return m?m[1]:String(f||''); }
/* Número del pagaré = el de la factura; varias facturas: 0000603/736 */
function pagareNumero(facturas){
  var nums=facturas.map(pagareNumeroFactura);
  return nums.map(function(x,i){return i===0?x:String(parseInt(x,10));}).join('/');
}

/* Arma el texto del pagaré (lo que se guarda y se firma) */
function pagareArmarDocumento(d){
  // d: {facturas:[], monto, vencimiento:'aaaa-mm-dd', fecha_emision:'aaaa-mm-dd', lugar, deudor, ruc}
  var lugar=d.lugar||'Filadelfia';
  var v=String(d.vencimiento).slice(0,10).split('-'), e=String(d.fecha_emision).slice(0,10).split('-');
  var mesV=PAGARE_MESES[parseInt(v[1],10)-1]; mesV=mesV.charAt(0).toUpperCase()+mesV.slice(1);
  var monto=pagareMonto(d.monto);
  return {
    v:1,
    titulo:'PAGARE A LA ORDEN N° '+pagareNumero(d.facturas),
    vence:pagareFecha(d.vencimiento),
    monto:monto,
    ref:d.facturas.join('/'),
    lugar_fecha:lugar+', '+parseInt(e[2],10)+' de '+PAGARE_MESES[parseInt(e[1],10)-1]+' del '+e[0],
    cuerpo:[
      'El día '+parseInt(v[2],10)+' de '+mesV+' de '+v[0]+', pagaré (mos) en la ciudad de '+lugar+' a la orden de **LATITUD SUR S.A** la suma de dólares **'+monto+' (DOLARES AMERICANOS '+pagareLetras(d.monto)+')**, por igual valor recibido a mi (nuestra) entera satisfacción, comprometiendo mis (nuestros) bienes propios y/o reservados.',
      'La mora se producirá por el mero vencimiento, sin necesidad de protesto, de requerimiento judicial o extrajudicial.',
      'La falta de pago de este documento a su vencimiento originara automáticamente un interés punitorio del 1 por ciento (1%) mensual además del interés moratorio del 0,5% mensual, que se devengaran hasta el reembolso total del mismo sin que ello implique novación, prorroga o espera.',
      'En caso de cobro judicial, la liquidación de los intereses punitorios y moratorios y las costas del proceso, se realizarán en la etapa judicial prevista en los artículos 475 y 501 del Código Procesal Civil. En los casos de cobro extrajudicial a través de abogado, todos los gastos y honorarios profesionales quedaran a cargo del deudor y se liquidan juntamente con el capital reclamado más interés y demás accesorios. Las partes se someterán de forma irrevocable a la jurisdicción y competencia de los Jueces y Tribunales Ordinarios en lo Civil y Comercial de Filadelfia, constituyéndome (nos), con domicilio especial en la ciudad de Filadelfia, dpto. Boquerón.',
      'En cumplimiento y conforme a los términos y condiciones previamente acordados entre las partes.'
    ],
    deudor:d.deudor,
    ruc:d.ruc
  };
}

function pagareEsc(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

/* Hoja A4 (794 px de ancho). firma: {png, aclaracion, ci, firmado_en, ip, user_agent, hash} o null */
function pagareHojaHtml(doc, firma, fluido){
  var p=doc.cuerpo.map(function(t){
    return '<p style="margin:0 0 9px;text-align:justify">'+pagareEsc(t).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>')+'</p>';
  }).join('');
  var f=firma&&firma.png?'<img src="'+firma.png+'" style="position:absolute;left:0;bottom:2px;height:62px;max-width:100%">':'';
  var reg='';
  if(firma&&firma.firmado_en){
    var dt=new Date(firma.firmado_en);
    reg='<div style="margin-top:22px;border-top:1px solid #ccc;padding-top:8px;font-size:10.5px;color:#555;line-height:1.5">'
      +'<b>Firmado electrónicamente</b> el '+dt.toLocaleDateString('es-PY',{day:'2-digit',month:'2-digit',year:'numeric'})+' a las '
      +dt.toLocaleTimeString('es-PY',{hour:'2-digit',minute:'2-digit'})+' (hora de Paraguay) por '+pagareEsc(firma.aclaracion)+', CI '+pagareEsc(firma.ci)
      +(firma.ip?' &middot; IP '+pagareEsc(firma.ip):'')+(firma.user_agent?'<br>Dispositivo: '+pagareEsc(String(firma.user_agent).slice(0,120)):'')
      +'<br>Código de verificación: '+pagareEsc(String(firma.hash||'').toUpperCase().slice(0,32).replace(/(.{4})/g,'$1 ').trim())+'</div>';
  }
  var caja=fluido?'width:100%;padding:18px 16px 20px;font-size:13.5px;border:1px solid #d8d6cc;border-radius:8px'
                 :'width:794px;padding:38px 46px 40px;font-size:14px;border:1.5px solid #222';
  return '<div class="pg-hoja" style="'+caja+';box-sizing:border-box;background:#fff;color:#111;font-family:Calibri,Carlito,\'Segoe UI\',Arial,sans-serif;line-height:1.45">'
    +'<div style="display:inline-block;border:1px solid #bbb;box-shadow:2px 2px 4px rgba(0,0,0,.25);padding:6px 10px"><img src="'+PAGARE_LOGO+'" style="height:56px;display:block"></div>'
    +'<div style="text-align:center;font-weight:700;font-size:'+(fluido?'17px':'21px')+';margin:20px 0 14px">'+pagareEsc(doc.titulo)+'</div>'
    +'<div style="font-weight:700;margin-bottom:6px">VENCE: '+pagareEsc(doc.vence)+'</div>'
    +'<div style="font-weight:700;margin-bottom:6px">MONTO U$S: '+pagareEsc(doc.monto)+'</div>'
    +'<div style="font-weight:700;margin-bottom:6px">REF. Fc N°: '+pagareEsc(doc.ref)+'</div>'
    +'<div style="margin-bottom:26px">'+pagareEsc(doc.lugar_fecha)+'</div>'
    +p
    +'<div style="display:flex;gap:'+(fluido?'18px':'60px')+';margin-top:'+(fluido?'30px':'46px')+';font-size:'+(fluido?'12px':'13px')+'">'
    +'<div style="flex:1"><div style="position:relative;height:66px;border-bottom:1.5px dotted #333">'+f+'</div>'
    +'<div style="font-weight:700;margin-top:8px">DEUDOR: '+pagareEsc(doc.deudor)+'</div><div style="font-weight:700">RUC: '+pagareEsc(doc.ruc)+'</div>'
    +'<div>Aclaración: '+(firma&&firma.aclaracion?pagareEsc(firma.aclaracion)+(firma.ci?' &middot; CI '+pagareEsc(firma.ci):''):'')+'</div></div>'
    +'<div style="flex:1"><div style="height:66px;border-bottom:1.5px dotted #333"></div>'
    +'<div style="font-weight:700;margin-top:8px">CODEUDOR</div><div>&nbsp;</div><div style="font-weight:700">CI:</div></div></div>'
    +reg+'</div>';
}

/* Vista en pantalla: mismo texto, ajustado al ancho del celular (legible sin zoom) */
function pagareVistaHtml(doc, firma){ return pagareHojaHtml(doc, firma, true); }
function pagareAjustarVistas(){}

/* PDF de una página A4 a partir de la hoja */
var _pgLibs=null;
function pagareCargarLibs(){
  if(window.html2canvas&&window.jspdf) return Promise.resolve();
  function lib(u){return new Promise(function(ok,mal){var s=document.createElement('script');s.src=u;s.onload=ok;s.onerror=function(){mal(new Error('No se pudo cargar '+u));};document.head.appendChild(s);});}
  if(!_pgLibs) _pgLibs=Promise.all([lib('https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js'),
                                     lib('https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js')]).catch(function(e){_pgLibs=null;throw e;});
  return _pgLibs;
}
async function pagarePdfBlob(doc, firma){
  await pagareCargarLibs();
  var box=document.createElement('div');
  box.style.cssText='position:fixed;left:-10000px;top:0;width:794px;background:#fff';
  box.innerHTML=pagareHojaHtml(doc, firma);
  document.body.appendChild(box);
  try{
    await Promise.all(Array.from(box.querySelectorAll('img')).map(function(im){return im.complete?null:new Promise(function(ok){im.onload=im.onerror=ok;});}));
    var cv=await window.html2canvas(box.firstChild,{scale:2,backgroundColor:'#ffffff',logging:false});
    var pdf=new window.jspdf.jsPDF({orientation:'portrait',unit:'mm',format:'a4',compress:true});
    var w=190, h=cv.height*w/cv.width; if(h>277){ h=277; w=cv.width*h/cv.height; }
    pdf.addImage(cv.toDataURL('image/jpeg',0.92),'JPEG',(210-w)/2,10,w,h);
    return pdf.output('blob');
  } finally { box.remove(); }
}
function pagareNombreArchivo(doc){ return 'Pagare_'+String(doc.titulo).replace(/^.*N°\s*/,'').replace(/[^0-9A-Za-z]+/g,'-')+'.pdf'; }
async function pagareDescargar(doc, firma){
  var blob=await pagarePdfBlob(doc, firma), nombre=pagareNombreArchivo(doc);
  var file=null; try{ file=new File([blob],nombre,{type:'application/pdf'}); }catch(e){}
  if(file&&navigator.canShare&&navigator.canShare({files:[file]})&&/Android|iPhone|iPad|iPod/i.test(navigator.userAgent)){
    try{ await navigator.share({files:[file],title:nombre}); return; }catch(e){ if(e&&e.name==='AbortError') return; }
  }
  var a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download=nombre; document.body.appendChild(a); a.click();
  setTimeout(function(){URL.revokeObjectURL(a.href);a.remove();},4000);
}
