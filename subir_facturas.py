"""
Sube al portal de clientes (Supabase) los PDF de las facturas de la campaña 26-27.

- Lee la carpeta compartida FC EMITIDAS LATITUD SUR (OneDrive) > LATITUD SUR > 2627.
  COOPAR y las otras campañas no se tocan.
- Cliente y RUC de cada factura salen de FACTURACION HISTORICA (hoja FACTURACION).
- No sube las ANULADAS. Las notas de crédito se muestran junto a la factura que corrigen
  (la factura se toma del nombre del archivo: "001-0000076 NOTA DE CREDITO - FC 001-0000710.pdf").
- Solo sube lo nuevo o lo que cambió en OneDrive; si un archivo desaparece o pasa a ANULADA, lo quita.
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
    for f in sorted(archivos, key=lambda x: x['name']):
        it = interpretar(f['name'])
        if not it:
            continue
        tipo, numero, ref = it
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
    print(f'Facturas en el portal: {len(vistos)} ({subidos} subidas/actualizadas, {borrados} quitadas, {errores} con error)')
    if sin_datos:
        print('::warning::Sin datos en FACTURACION HISTORICA (no se publican todavía): ' + ', '.join(sin_datos))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:
        print(f'::warning::No se pudieron actualizar las facturas del portal: {e}')
        sys.exit(0)
