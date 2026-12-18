"""
Sube al portal de clientes (Supabase) los PDF de las facturas de la campaña 26-27.

- Lee la carpeta compartida FC EMITIDAS LATITUD SUR (OneDrive) > LATITUD SUR > 2627.
  COOPAR y las otras campañas no se tocan.
- Cliente y RUC de cada factura salen de FACTURACION HISTORICA (hoja FACTURACION).
- No sube las ANULADAS. Las notas de crédito se muestran junto a la factura que corrigen
  (la factura se toma del nombre del archivo: "001-0000076 NOTA DE CREDITO - FC 001-0000710.pdf").
- Solo sube lo nuevo o lo que cambió en OneDrive; si un archivo desaparece o pasa a ANULADA, lo quita.
- Facturas de ERAS: si en la carpeta está "Factura A 00000xxx.pdf" (o con guiones bajos) (el PDF que imprime ERAS, solo los datos),
  se arma la factura completa sobre la hoja en blanco del talonario que corresponde a ese número
  (carpeta PLANTILLAS de OneDrive -> tabla privada plantillas_factura de Supabase) y se publica esa en lugar
  del escaneo. Si ningún talonario cubre el número, se usa el escaneo y queda un aviso.
Si algo falla, termina con aviso y no afecta la actualización del Cotizador.
"""
import os, re, sys, base64, time
from io import BytesIO
import requests
import openpyxl

CAMPANA = '26-27'
CARPETA_EMPRESA = 'LATITUD SUR'
CARPETA_CAMPANA = '2627'
SB_URL = 'https://fyufwmlsjvscbhmykqfr.supabase.co'
SB_KEY = 'sb_publishable_VAWqdh6BKVtxAIo3mNF3iA_ZPv5ZJcK'
H_WEB = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}
OD = 'https://my.microsoftpersonalcontent.com/_api/v2.0'
NUM = re.compile(r'(\d{3}-\d{7})')


def rpc(fn, **args):
    r = requests.post(f'{SB_URL}/rest/v1/rpc/{fn}', json=args, timeout=120,
                      headers={'apikey': SB_KEY, 'Authorization': 'Bearer ' + SB_KEY, 'Content-Type': 'application/json'})
    if r.status_code >= 300:
        raise RuntimeError(f'{fn}: HTTP {r.status_code} {r.text[:200]}')
    return r.json()


def onedrive_token():
    return requests.post('https://api-badgerp.svc.ms/v1.0/token', json={'appId': '5cbed6ac-a083-4e14-b191-b4ba07653de2'},
                         headers=H_WEB, timeout=30).json()['token']


def od_headers(tok):
    return dict(H_WEB, Authorization='Badger ' + tok, Prefer='autoredeem')


def od_hijos(url, h):
    out = []
    while url:
        r = requests.get(url, headers=h, timeout=60)
        r.raise_for_status()
        j = r.json()
        out += j.get('value', [])
        url = j.get('@odata.nextLink')
    return out


def share_id(url):
    return 'u!' + base64.urlsafe_b64encode(url.encode()).decode().rstrip('=')


def bajar_excel(url, h):
    r = requests.get(f'{OD}/shares/{share_id(url)}/driveitem/content', headers=h, timeout=120)
    r.raise_for_status()
    if r.content[:2] != b'PK':
        raise RuntimeError('FACTURACION HISTORICA no es un Excel')
    return BytesIO(r.content)


def leer_facturacion(xls):
    """{('FC'|'NC', numero): {...}} de la campaña, desde la hoja FACTURACION."""
    wb = openpyxl.load_workbook(xls, read_only=True, data_only=True)
    ws = wb['FACTURACION']
    cols = None
    out = {}
    for row in ws.iter_rows(values_only=True):
        celdas = [str(x).strip().upper() if x is not None else '' for x in row]
        if cols is None:
            if 'N° FACTURA' in celdas and 'RUC' in celdas:
                cols = {k: celdas.index(k) for k in ('CAMPAÑA', 'FECHA', 'N° FACTURA', 'TOTAL USD', 'DESTINATARIO', 'RUC', 'OBSERVACIONES') if k in celdas}
            continue
        g = lambda k: row[cols[k]] if k in cols and cols[k] < len(row) else None
        if str(g('CAMPAÑA') or '').strip() != CAMPANA or not g('N° FACTURA'):
            continue
        obs = str(g('OBSERVACIONES') or '').upper()
        tipo = 'NC' if 'CREDITO' in obs or 'CRÉDITO' in obs else 'FC'
        fecha = g('FECHA')
        out[(tipo, str(g('N° FACTURA')).strip())] = {
            'ruc': str(g('RUC') or '').strip(), 'razon_social': str(g('DESTINATARIO') or '').strip(),
            'fecha': fecha.strftime('%Y-%m-%d') if hasattr(fecha, 'strftime') else None,
            'monto': float(g('TOTAL USD')) if isinstance(g('TOTAL USD'), (int, float)) else None,
            'anulada': 'ANULAD' in obs,
        }
    if cols is None:
        raise RuntimeError('No se encontró el encabezado de la hoja FACTURACION')
    return out


ERAS = re.compile(r'^FACTURA[\s_-]*A[\s_-]*0*(\d+)\.PDF$')   # 'Factura A 00000783.pdf' o 'Factura_A_00000783.pdf'
DY_ERAS = 6.0          # ajuste vertical del PDF de ERAS sobre la hoja (puntos), calibrado con la factura 778


def plantillas_sincronizar(clave, h, raiz):
    """Lleva a Supabase (tabla privada plantillas_factura) las hojas en blanco de los talonarios que están en
    la carpeta PLANTILLAS de OneDrive (dentro de FC EMITIDAS LATITUD SUR). Nombre del archivo:
    "TIMBRADO <timbrado> <desde>-<hasta>.<pdf|jpg|jpeg|png>", por ejemplo "TIMBRADO 19082604 726-825.pdf"."""
    carp = next((i for i in raiz if 'folder' in i and i['name'].strip().upper() == 'PLANTILLAS'), None)
    if not carp:
        return
    drive = carp['parentReference']['driveId']
    hay = {p['timbrado']: p for p in (rpc('admin_listar_plantillas', p_admin_key=clave) or [])}
    for f in od_hijos(f'{OD}/drives/{drive}/items/{carp["id"]}/children?$top=200', h):
        if 'file' not in f:
            continue
        m = re.match(r'^TIMBRADO[ _-]+(\d+)[ _-]+(\d+)\s*-\s*(\d+)\.(PDF|JPG|JPEG|PNG)$', f['name'].strip().upper())
        if not m:
            print(f'::warning::PLANTILLAS: no entiendo el nombre "{f["name"]}" (debe ser "TIMBRADO 19082604 726-825.pdf").')
            continue
        timbrado, desde, hasta, ext = m.groups()
        tipo = {'JPEG': 'jpg'}.get(ext, ext.lower())
        marca = f"{f['size']} {f.get('lastModifiedDateTime', '')}"
        p = hay.get(timbrado)
        if p and int(p['desde']) == int(desde) and int(p['hasta']) == int(hasta) and (p.get('vigencia') or '') == marca:
            continue
        r = requests.get(f'{OD}/drives/{drive}/items/{f["id"]}/content', headers=h, timeout=120)
        r.raise_for_status()
        rpc('admin_subir_plantilla', p_admin_key=clave, p_timbrado=timbrado, p_desde=int(desde), p_hasta=int(hasta),
            p_vigencia=marca, p_tipo=tipo, p_contenido_b64=base64.b64encode(r.content).decode())
        print(f'Talonario {timbrado} (facturas {desde} a {hasta}) cargado desde PLANTILLAS.')


def plantillas_cargar(clave):
    """Talonarios: [{timbrado, desde, hasta, ...}] y una función que trae el contenido cuando hace falta."""
    try:
        lista = rpc('admin_listar_plantillas', p_admin_key=clave) or []
    except Exception as e:
        print(f'::warning::No se pudieron leer las plantillas de talonarios: {e}')
        return [], None
    cache = {}
    def contenido(timbrado):
        if timbrado not in cache:
            r = rpc('admin_plantilla', p_admin_key=clave, p_timbrado=timbrado)
            cache[timbrado] = (r['tipo'], base64.b64decode(r['contenido_b64']))
        return cache[timbrado]
    return lista, contenido


def plantilla_para(lista, n):
    return next((p for p in lista if int(p['desde']) <= n <= int(p['hasta'])), None)


def armar_eras(datos_pdf, tipo_plantilla, plantilla, numero7):
    """Hoja del talonario + datos de ERAS + número de factura -> PDF (bytes)."""
    from pypdf import PdfReader, PdfWriter, Transformation
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    W, H = 595.27, 841.89
    def base():
        if tipo_plantilla == 'pdf':
            return PdfReader(BytesIO(plantilla)).pages[0]
        b = BytesIO(); cv = canvas.Canvas(b, pagesize=(W, H))
        cv.drawImage(ImageReader(BytesIO(plantilla)), 0, 0, W, H); cv.save()
        return PdfReader(BytesIO(b.getvalue())).pages[0]
    b = BytesIO(); cv = canvas.Canvas(b, pagesize=(W, H))
    cv.setFont('Helvetica', 15.5); cv.drawString(W * 0.823, H * (1 - 0.1255), numero7); cv.save()
    numero_pag = PdfReader(BytesIO(b.getvalue())).pages[0]
    out = PdfWriter()
    for pag in PdfReader(BytesIO(datos_pdf)).pages:
        hoja = base()
        hoja.merge_page(numero_pag)
        pag.add_transformation(Transformation().translate(0, DY_ERAS))
        hoja.merge_page(pag)
        out.add_page(hoja)
    o = BytesIO(); out.write(o)
    return o.getvalue()


def interpretar(nombre):
    """Del nombre del archivo: (tipo, numero, factura_ref) o None si no corresponde subirlo."""
    if not nombre.lower().endswith('.pdf'):
        return None
    up = nombre.upper()
    if 'ANULAD' in up:
        return None
    nums = NUM.findall(up)
    if not nums:
        return None
    if up.startswith('NC') or 'NOTA DE CREDITO' in up or 'NOTA DE CRÉDITO' in up or re.search(r'\bNC\b', up):
        ref = re.search(r'F\s*C\.?\s*N?°?\s*(\d{3}-\d{7})', up)
        return ('NC', nums[0], ref.group(1) if ref else '')
    return ('FC', nums[0], '')


def main():
    carpeta = os.environ.get('ONEDRIVE_FACTURAS', '').strip()
    facturacion = os.environ.get('ONEDRIVE_FACTURACION', '').strip()
    clave = os.environ.get('LS_ADMIN_KEY', '').strip()
    if not (carpeta and facturacion and clave):
        print('::warning::Faltan secretos (ONEDRIVE_FACTURAS / ONEDRIVE_FACTURACION / LS_ADMIN_KEY): no se actualizan las facturas del portal.')
        return 0
    h = od_headers(onedrive_token())
    datos = leer_facturacion(bajar_excel(facturacion, h))
    print(f'FACTURACION HISTORICA {CAMPANA}: {len(datos)} comprobantes')

    raiz = od_hijos(f'{OD}/shares/{share_id(carpeta)}/driveitem/children?$top=500', h)
    try:
        plantillas_sincronizar(clave, h, raiz)
    except Exception as e:
        print(f'::warning::No se pudieron leer las hojas de talonario de PLANTILLAS: {e}')
    emp = next((i for i in raiz if 'folder' in i and i['name'].strip().upper() == CARPETA_EMPRESA), None)
    if not emp:
        raise RuntimeError(f'No está la carpeta {CARPETA_EMPRESA}')
    drive = emp['parentReference']['driveId']
    camps = od_hijos(f'{OD}/drives/{drive}/items/{emp["id"]}/children?$top=500', h)
    camp = next((i for i in camps if 'folder' in i and i['name'].strip() == CARPETA_CAMPANA), None)
    if not camp:
        raise RuntimeError(f'No está la carpeta {CARPETA_EMPRESA}/{CARPETA_CAMPANA}')
    archivos = [i for i in od_hijos(f'{OD}/drives/{drive}/items/{camp["id"]}/children?$top=500', h) if 'file' in i]

    actuales = {(x['tipo'], x['numero']): x for x in rpc('admin_facturas_pdf_estado', p_admin_key=clave, p_campana=CAMPANA)}
    vistos, subidos, sin_datos, errores = set(), 0, [], 0

    # ---- Facturas de ERAS (prolijas, con la hoja del talonario) ----
    eras = {}
    for f in archivos:
        m = ERAS.match(f['name'].strip().upper())
        if m:
            eras['001-' + m.group(1).zfill(7)] = f
    talonarios, contenido = plantillas_cargar(clave) if eras else ([], None)
    eras_ok = set()
    for numero, f in sorted(eras.items()):
        n = int(numero[4:])
        p = plantilla_para(talonarios, n)
        if not p:
            print(f'::warning::{f["name"]}: no hay hoja de talonario cargada para la factura {n}; se usa el escaneo si existe.')
            continue
        d = datos.get(('FC', numero))
        if not d or not d['ruc']:
            sin_datos.append(f['name']); continue
        if d['anulada']:
            eras_ok.add(numero); continue
        eras_ok.add(numero)
        vistos.add(('FC', numero))
        a = actuales.get(('FC', numero))
        marca = f"ERAS {f.get('lastModifiedDateTime', '')} T{p['timbrado']}"
        if a and a['modificado'] == marca and a['tamano'] == f['size'] and a['ruc'] == d['ruc'] \
                and a['razon_social'] == d['razon_social'] and a['archivo'] == numero + '.pdf':
            continue
        try:
            r = requests.get(f'{OD}/drives/{drive}/items/{f["id"]}/content', headers=h, timeout=120)
            r.raise_for_status()
            if r.content[:4] != b'%PDF':
                raise RuntimeError('no es PDF')
            tipo_p, hoja = contenido(p['timbrado'])
            pdf = armar_eras(r.content, tipo_p, hoja, str(n).zfill(7))
            rpc('admin_subir_factura_pdf', p_admin_key=clave, p_tipo='FC', p_numero=numero, p_campana=CAMPANA,
                p_factura_ref='', p_ruc=d['ruc'], p_razon_social=d['razon_social'], p_fecha=d['fecha'], p_monto=d['monto'],
                p_archivo=numero + '.pdf', p_tamano=f['size'], p_modificado=marca,
                p_pdf_b64=base64.b64encode(pdf).decode())
            subidos += 1
        except Exception as e:
            errores += 1; eras_ok.discard(numero); vistos.discard(('FC', numero))
            print(f'::warning::{f["name"]}: {e}')

    # ---- Escaneos (los que no tienen versión de ERAS) ----
    for f in sorted(archivos, key=lambda x: x['name']):
        if ERAS.match(f['name'].strip().upper()):
            continue
        it = interpretar(f['name'])
        if not it:
            up_ = f['name'].upper()
            if up_.endswith('.PDF') and 'ANULAD' not in up_:
                print(f'::warning::{f["name"]}: no entiendo el nombre (no se publica). Debe ser "001-0000xxx.pdf" o "Factura A 00000xxx.pdf".')
            continue
        tipo, numero, ref = it
        if tipo == 'FC' and numero in eras_ok:
            continue
        d = datos.get((tipo, numero))
        if not d or not d['ruc']:
            sin_datos.append(f['name']); continue
        if d['anulada']:
            continue
        vistos.add((tipo, numero))
        a = actuales.get((tipo, numero))
        mod = f.get('lastModifiedDateTime', '')
        if a and a['archivo'] == f['name'] and a['tamano'] == f['size'] and a['modificado'] == mod \
                and a['ruc'] == d['ruc'] and (a['factura_ref'] or '') == ref and a['razon_social'] == d['razon_social']:
            continue
        try:
            r = requests.get(f'{OD}/drives/{drive}/items/{f["id"]}/content', headers=h, timeout=120)
            r.raise_for_status()
            if r.content[:4] != b'%PDF':
                raise RuntimeError('no es PDF')
            rpc('admin_subir_factura_pdf', p_admin_key=clave, p_tipo=tipo, p_numero=numero, p_campana=CAMPANA,
                p_factura_ref=ref, p_ruc=d['ruc'], p_razon_social=d['razon_social'], p_fecha=d['fecha'], p_monto=d['monto'],
                p_archivo=f['name'], p_tamano=f['size'], p_modificado=mod,
                p_pdf_b64=base64.b64encode(r.content).decode())
            subidos += 1
        except Exception as e:
            errores += 1
            print(f'::warning::{f["name"]}: {e}')
    borrados = 0
    for k in set(actuales) - vistos:
        rpc('admin_borrar_factura_pdf', p_admin_key=clave, p_tipo=k[0], p_numero=k[1], p_campana=CAMPANA)
        borrados += 1
    print(f'Facturas en el portal: {len(vistos)} ({subidos} subidas/actualizadas, {borrados} quitadas, {errores} con error)'
          + (f' · {len(eras_ok)} armadas desde ERAS' if eras else ''))
    # ---- Aviso de fin de talonario ----
    try:
        lista = talonarios or rpc('admin_listar_plantillas', p_admin_key=clave) or []
        nums = [int(k[1][4:]) for k in datos if k[0] == 'FC']
        if lista and nums:
            ult = max(nums); p = plantilla_para(lista, ult)
            if p and int(p['hasta']) - ult <= 10 and not plantilla_para(lista, int(p['hasta']) + 1):
                print(f"::warning::Quedan {int(p['hasta']) - ult} facturas del talonario {p['timbrado']} (hasta la {p['hasta']}): falta cargar la hoja del talonario siguiente.")
    except Exception:
        pass
    if sin_datos:
        print('::warning::Sin datos en FACTURACION HISTORICA (no se publican todavía): ' + ', '.join(sin_datos))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:
        print(f'::warning::No se pudieron actualizar las facturas del portal: {e}')
        sys.exit(0)
