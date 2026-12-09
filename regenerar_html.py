import requests
import json
import re
import pandas as pd
import openpyxl
import os
from io import BytesIO

IVA = 1.1

VENTAS_ID     = "1jXzje3Rg3reYCPfvZDk06kvBnPBO6WDq"
COMPRAS_ID    = "1B-JKT1VgnnYnEMarUzfKkjdkXTzzLOK1"
COTIZADOR_ID  = "1sBGkGzZuuBtkMuzo0h1t6IbE7EcSil1X"

# ─── Descarga desde OneDrive (con respaldo en Google Drive) ─────────
# Cada Excel tiene un vínculo "Cualquier persona con el vínculo puede ver" guardado
# como secreto de GitHub (variable de entorno). Si OneDrive falla, se usa Google Drive
# como antes y queda un aviso en GitHub Actions.
import base64 as _b64
import time as _time

_OD_HEADERS = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}


def _onedrive_bytes(share_url):
    errores = []
    for intento in (1, 2):
        # Método A: vínculo + download=1
        try:
            sep = '&' if '?' in share_url else '?'
            r = requests.get(share_url + sep + 'download=1', headers=_OD_HEADERS, timeout=90, allow_redirects=True)
            if r.status_code == 200 and r.content[:2] == b'PK':
                return r.content, 'vinculo directo'
            errores.append(f'vinculo HTTP {r.status_code}')
        except Exception as e:
            errores.append(f'vinculo: {e}')
        # Método B: token anónimo de OneDrive personal
        try:
            enc = 'u!' + _b64.urlsafe_b64encode(share_url.encode()).decode().rstrip('=')
            tok = requests.post('https://api-badgerp.svc.ms/v1.0/token',
                                json={'appId': '5cbed6ac-a083-4e14-b191-b4ba07653de2'},
                                headers=_OD_HEADERS, timeout=30).json()['token']
            h = dict(_OD_HEADERS, Authorization='Badger ' + tok, Prefer='autoredeem')
            r = requests.get(f'https://my.microsoftpersonalcontent.com/_api/v2.0/shares/{enc}/driveitem/content',
                             headers=h, timeout=90, allow_redirects=True)
            if r.status_code == 200 and r.content[:2] == b'PK':
                return r.content, 'token anonimo'
            errores.append(f'token HTTP {r.status_code}')
        except Exception as e:
            errores.append(f'token: {e}')
        if intento == 1:
            _time.sleep(10)
    raise RuntimeError('; '.join(errores))


def descargar_excel(nombre, secreto, respaldo):
    """Devuelve el Excel como BytesIO: primero OneDrive; si no se puede, respaldo() (Google Drive)."""
    url = os.environ.get(secreto, '').strip()
    if url:
        try:
            data, metodo = _onedrive_bytes(url)
            print(f"  {nombre}: OneDrive ({metodo}), {len(data):,} bytes")
            return BytesIO(data)
        except Exception as e:
            print(f"::warning::{nombre}: no se pudo bajar de OneDrive ({e}). Se usa Google Drive: los datos pueden estar desactualizados.")
    else:
        print(f"::warning::{nombre}: falta el secreto {secreto}. Se usa Google Drive: los datos pueden estar desactualizados.")
    return respaldo()


# ─── Cifrado de los datos (la página pide la clave para verlos) ─────
# Los datos se publican cifrados con AES-256-GCM. La llave sale de la clave
# guardada en el secreto CLAVE_DATOS (PBKDF2-SHA256). La página (index.html)
# usa la misma sal e iteraciones para descifrar en el navegador.
# Si falta el secreto, el script se detiene SIN tocar index.html.
import hashlib as _hashlib
import unicodedata as _ud

_SAL_CLAVE = b'latitudsur-datos-v1'
_ITER_CLAVE = 310000


def cifrar_datos(app_data):
    clave = _ud.normalize('NFC', os.environ.get('CLAVE_DATOS', '')).strip()
    if not clave:
        raise RuntimeError("Falta el secreto CLAVE_DATOS: no se actualiza index.html (los datos no se publican sin cifrar).")
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    llave = _hashlib.pbkdf2_hmac('sha256', clave.encode('utf-8'), _SAL_CLAVE, _ITER_CLAVE, 32)
    iv = os.urandom(12)
    plano = json.dumps(app_data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    ct = AESGCM(llave).encrypt(iv, plano, None)
    return {'v': 1, 'iv': _b64.b64encode(iv).decode(), 'ct': _b64.b64encode(ct).decode()}


def escribir_datos_cifrados(app_data):
    """Reemplaza APP_DATA_ENC en index.html por los datos cifrados."""
    enc = json.dumps(cifrar_datos(app_data), separators=(',', ':'))
    with open('index.html', encoding='utf-8') as f:
        html = f.read()
    marker, cierre = 'const APP_DATA_ENC=', ';/*END_APP_DATA_ENC*/'
    s = html.find(marker)
    if s == -1:
        raise RuntimeError("No se encontro 'const APP_DATA_ENC=' en index.html")
    s += len(marker)
    e = html.find(cierre, s)
    if e == -1:
        raise RuntimeError("No se encontro el cierre ';/*END_APP_DATA_ENC*/' en index.html")
    html = html[:s] + enc + html[e:]
    # Control: que no quede ningun dato sin cifrar en la pagina
    if 'const APP_DATA=window.__LS_DATA__' not in html or html.count('const APP_DATA=') != 1:
        raise RuntimeError("index.html no tiene la estructura cifrada esperada: no se actualiza.")
    with open('index.html', 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"\nindex.html actualizado (datos cifrados) — {len(html):,} caracteres")


def download_from_gdrive(file_id):
    """Descarga el archivo desde Google Drive usando export de Google Sheets (siempre actualizado)"""
    session = requests.Session()
    
    # Usar export de Google Sheets - siempre devuelve la version mas reciente
    url = f"https://docs.google.com/spreadsheets/d/{file_id}/export?format=xlsx"
    r = session.get(url, stream=True, timeout=60)
    r.raise_for_status()
    
    content = r.content
    print(f"  Descargado: {len(content):,} bytes, tipo: {r.headers.get('Content-Type','?')}")
    
    # Verificar que es un archivo Excel (empieza con PK = ZIP)
    if content[:2] != b'PK':
        raise ValueError(f"Archivo descargado no es Excel. Primeros bytes: {content[:20]}")
    
    return BytesIO(content)

def load_ventas(file_obj):
    wb = openpyxl.load_workbook(file_obj, read_only=True, data_only=True)
    print(f"  Hojas disponibles: {wb.sheetnames}")
    ws = wb['VENTAS']
    rows, header = [], None
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 19:
            header = list(row[:30])
        elif i > 19:
            if any(x is not None for x in row):
                rows.append(row[:30])
    df = pd.DataFrame(rows, columns=header)
    df = df[df['CAMPAÑA'] == '26-27'].copy()
    for col in ['PRECIO','PRECIO S/IVA','VOLUMEN','TOTAL C/IVA']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    return df, wb

def load_compras(file_obj):
    wb = openpyxl.load_workbook(file_obj, read_only=True, data_only=True)
    print(f"  Hojas disponibles: {wb.sheetnames}")
    ws = wb['COMPRAS']
    rows, header = [], None
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 15:
            header = list(row[:20])
        elif i > 15:
            if any(x is not None for x in row):
                rows.append(row[:20])
    df = pd.DataFrame(rows, columns=header)
    df['VOLUMEN'] = pd.to_numeric(df['VOLUMEN'], errors='coerce')
    df['COSTO']   = pd.to_numeric(df['COSTO'],   errors='coerce')
    return df

def load_descripciones(file_obj):
    wb = openpyxl.load_workbook(file_obj, read_only=True, data_only=True)
    ws = wb['COTIZADOR']
    rows = []
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i >= 7 and any(x is not None for x in row):
            rows.append(tuple(row[:8]) + (row[12] if len(row) > 12 else None,))   # col M = Dosis
    df = pd.DataFrame(rows, columns=['_','COMPANIA','PRODUCTO','DESCRIPCION','COSTO','PRECIO_VENTA','MB','VOLUMEN','DOSIS'])
    df = df[df['PRODUCTO'].notna() & (df['PRODUCTO'] != 'Producto')].copy()
    df['PRODUCTO'] = df['PRODUCTO'].astype(str).str.strip()
    df['COSTO'] = pd.to_numeric(df['COSTO'], errors='coerce').fillna(0)
    descripciones = {}
    cotizador_prods = {}  # producto -> {costo, lab, desc}
    for _, row in df.iterrows():
        prod = str(row['PRODUCTO']).strip().upper()
        desc = str(row['DESCRIPCION']).strip() if pd.notna(row['DESCRIPCION']) and row['DESCRIPCION'] != 0 else ''
        lab  = str(row['COMPANIA']).strip()    if pd.notna(row['COMPANIA'])    else ''
        costo = float(row['COSTO']) if row['COSTO'] else 0.0
        dosis = row['DOSIS']
        if dosis is None or (isinstance(dosis, float) and pd.isna(dosis)) or str(dosis).strip() in ('', '0', '-'):
            dosis = ''
        elif isinstance(dosis, float) and dosis.is_integer():
            dosis = str(int(dosis))
        elif isinstance(dosis, (int, float)):
            dosis = str(dosis).replace('.', ',')      # número del Excel: coma decimal
        else:
            dosis = str(dosis).strip()
        if prod:
            if desc:
                descripciones[prod] = desc
            cotizador_prods[prod] = {'costo': costo, 'lab': lab, 'desc': desc, 'dosis': dosis}
    print(f'  Descripciones cargadas: {len(descripciones)}, productos COTIZADOR: {len(cotizador_prods)}')
    return descripciones, cotizador_prods

def calc_costo_ponderado(df_c):
    df = df_c[df_c['COSTO'].notna() & df_c['VOLUMEN'].notna()].copy()
    df['TOTAL_COSTO'] = df['VOLUMEN'] * df['COSTO']
    df['PRODUCTO'] = df['PRODUCTO'].astype(str).str.strip()
    cp = df.groupby('PRODUCTO').apply(
        lambda x: round(x['TOTAL_COSTO'].sum() / x['VOLUMEN'].sum(), 4)
        if x['VOLUMEN'].sum() != 0 else None
    ).reset_index()
    cp.columns = ['PRODUCTO', 'COSTO_POND']
    return cp[cp['COSTO_POND'].notna()]

def calc_stock(wb_v):
    ws_s = wb_v['STOCK']
    rows = []
    for i, row in enumerate(ws_s.iter_rows(values_only=True)):
        if i > 6 and any(x is not None for x in row):
            rows.append(row[:12])
    cols = [None,'CAMPAÑA','FECHA','MOVIMIENTO','PRODUCTO','LAB','VOLUMEN','IN','OUT','CLIENTE','OBS','STATUS']
    df = pd.DataFrame(rows, columns=cols)
    df['VOLUMEN'] = pd.to_numeric(df['VOLUMEN'], errors='coerce')
    df['PRODUCTO'] = df['PRODUCTO'].astype(str).str.strip()  # elimina espacios al inicio/fin
    df = df[df['PRODUCTO'].notna() & (df['PRODUCTO'] != '') & (df['PRODUCTO'] != 'nan')]
    stock = df.groupby('PRODUCTO')['VOLUMEN'].sum().reset_index()
    stock.columns = ['PRODUCTO','STOCK']
    return stock, df

def _fecha_iso(v):
    """Fecha de la hoja STOCK a 'aaaa-mm-dd' (acepta datetime, número de Excel o texto dd/mm/aaaa)."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ''
    if hasattr(v, 'strftime'):
        return v.strftime('%Y-%m-%d')
    if isinstance(v, (int, float)):
        try:
            return (pd.Timestamp('1899-12-30') + pd.Timedelta(days=float(v))).strftime('%Y-%m-%d')
        except Exception:
            return ''
    s = str(v).strip()
    try:
        return pd.to_datetime(s, dayfirst=True).strftime('%Y-%m-%d')
    except Exception:
        return s

def build_movimientos(df):
    """Movimientos por producto, mismas filas que suman el stock:
    producto -> [[fecha_iso, movimiento, volumen, cliente, obs, status, campaña], ...] ordenados por fecha."""
    def txt(x):
        return '' if x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip().lower() in ('nan', 'none') else str(x).strip()
    mov = {}
    for _, r in df.iterrows():
        v = r['VOLUMEN']
        if pd.isna(v) or v == 0:
            continue
        mov.setdefault(r['PRODUCTO'], []).append([
            _fecha_iso(r['FECHA']), txt(r['MOVIMIENTO']), round(float(v), 2),
            txt(r['CLIENTE']), txt(r['OBS'])[:80], txt(r['STATUS']), txt(r['CAMPAÑA'])])
    for k in mov:
        mov[k].sort(key=lambda m: m[0])
    return mov

def _rto_clave(t):
    """'001-00001204' y '001-0001204' son el mismo remito: se compara sin ceros a la izquierda."""
    m = re.match(r'^\s*(\d+)\s*-\s*0*(\d+)\s*$', str(t or ''))
    return f'{int(m.group(1))}-{int(m.group(2))}' if m else str(t or '').strip().upper()

def _rto_expandir(t):
    """'001-00001204/05/06' -> ['001-00001204', '001-00001205', '001-00001206']"""
    partes = [x.strip() for x in str(t or '').split('/') if x.strip()]
    if not partes:
        return []
    base, out = partes[0], [partes[0]]
    for p in partes[1:]:
        out.append(base[:len(base) - len(p)] + p if p.isdigit() and len(p) < len(base) else p)
    return out

def leer_retiros(wb_v):
    """Hoja ENTREGAS: [(remito, CLIENTE, PRODUCTO, volumen, fecha_iso), ...]"""
    if 'ENTREGAS' not in wb_v.sheetnames:
        return []
    up = lambda x: '' if x is None else str(x).strip().upper()
    hdr, out = None, []
    for row in wb_v['ENTREGAS'].iter_rows(values_only=True):
        t = [up(v) for v in row]
        if hdr is None:
            if 'RTO' in t and 'CLIENTE' in t and 'PRODUCTO' in t and 'VOLUMEN' in t:
                hdr = (t.index('RTO'), t.index('CLIENTE'), t.index('PRODUCTO'), t.index('VOLUMEN'),
                       t.index('FECHA') if 'FECHA' in t else None)
            continue
        ir, ic, ip, iv, ifc = hdr
        try:
            vol = float(row[iv]) if len(row) > iv and row[iv] is not None else 0.0
        except (TypeError, ValueError):
            vol = 0.0
        if vol <= 0:
            continue
        out.append((up(row[ir]) if len(row) > ir else '', up(row[ic]), up(row[ip]), vol,
                    _fecha_iso(row[ifc]) if ifc is not None and len(row) > ifc else ''))
    return out

def calc_retirado(df_v, retiros):
    """Volumen ya retirado de cada venta PENDIENTE (indice de df_v -> volumen), segun la hoja ENTREGAS.
    Mismo cliente y producto: primero los remitos anotados en la venta, despues los de fecha igual
    o posterior a la venta. No se usan remitos de ventas ya entregadas (por remito+cliente+producto)."""
    up = lambda x: '' if x is None or (isinstance(x, float) and pd.isna(x)) else str(x).strip().upper()
    tiene_rto = 'RTO' in df_v.columns
    usados = set()
    pend = []
    for idx, r in df_v.iterrows():
        rto = up(r['RTO']) if tiene_rto else ''
        cli, prod = up(r['CLIENTE']), up(r['PRODUCTO'])
        if up(r['ESTADO']) == 'PENDIENTE':
            vol = float(r['VOLUMEN']) if pd.notna(r['VOLUMEN']) else 0.0
            if vol > 0:
                pend.append((_fecha_iso(r['FECHA']), idx, cli, prod, vol, {_rto_clave(x) for x in _rto_expandir(rto)}))
        elif rto:
            for x in _rto_expandir(rto):
                usados.add((_rto_clave(x), cli, prod))
    pool = {}
    for rto, cli, prod, vol, fecha in retiros:
        k = _rto_clave(rto) if rto else ''
        if k and (k, cli, prod) in usados:
            continue
        pool.setdefault((cli, prod), []).append({'k': k, 'f': fecha, 'v': vol})
    res = {}
    for fecha, idx, cli, prod, vol, mis in sorted(pend, key=lambda x: (x[0], str(x[1]))):
        lista = pool.get((cli, prod))
        if not lista:
            continue
        falta, tot = vol, 0.0
        for pri in (True, False):
            for e in lista:
                if falta <= 0.0001 or e['v'] <= 0.0001 or pri != bool(e['k'] and e['k'] in mis):
                    continue
                if not pri and fecha and (not e['f'] or e['f'] < fecha):
                    continue
                t = min(e['v'], falta)
                e['v'] -= t; falta -= t; tot += t
        if tot > 0:
            res[idx] = tot
    return res

def build_pendientes(df_v, df_stock, retirado=None):
    """Ventas con ESTADO = PENDIENTE (aún no entregadas).
    'desc' = True si la hoja STOCK ya tiene la salida (mismo cliente, producto, fecha y volumen):
    en ese caso la mercadería sigue en depósito aunque no figure en el stock.
    'desc' = False (lo normal): todavía no se descontó, figura en el stock pero está comprometida.
    retirado: retiros parciales (hoja ENTREGAS); 'volumen' queda en lo que falta retirar."""
    if 'ESTADO' not in df_v.columns:
        return []
    retirado = retirado or {}
    up = lambda x: '' if x is None or (isinstance(x, float) and pd.isna(x)) else str(x).strip().upper()
    nombres_stock = {}
    for p in df_stock['PRODUCTO'].unique():
        nombres_stock.setdefault(str(p).strip().upper(), str(p).strip())
    salidas = [(_fecha_iso(r['FECHA']), up(r['CLIENTE']), up(r['PRODUCTO']), round(float(r['VOLUMEN']), 2))
               for _, r in df_stock.iterrows() if pd.notna(r['VOLUMEN']) and r['VOLUMEN'] < 0]
    usadas = set()
    out = []
    for idx, r in df_v.iterrows():
        if up(r['ESTADO']) != 'PENDIENTE':
            continue
        vol = float(r['VOLUMEN']) if pd.notna(r['VOLUMEN']) else 0.0
        fecha, cli, prod = _fecha_iso(r['FECHA']), up(r['CLIENTE']), up(r['PRODUCTO'])
        desc = False
        for i, s in enumerate(salidas):
            if i not in usadas and s[0] == fecha and s[1] == cli and s[2] == prod and abs(s[3] + vol) < 0.01:
                usadas.add(i); desc = True; break
        ret = retirado.get(idx, 0.0)
        resta = vol - ret
        if vol > 0 and resta <= 0.01:
            continue   # ya se retiró todo
        total = float(r['TOTAL C/IVA']) if pd.notna(r['TOTAL C/IVA']) else 0.0
        item = {'fecha': fecha, 'cliente': str(r['CLIENTE']).strip(),
                'producto': nombres_stock.get(prod, str(r['PRODUCTO']).strip()),
                'volumen': resta if ret > 0 else vol,
                'total': total * resta / vol if ret > 0 else total,
                'desc': desc}
        if ret > 0:
            item['vendido'] = vol
        out.append(item)
    return out

def build_app_data(df_v, df_c, wb_v, descripciones, cotizador_prods):
    cp    = calc_costo_ponderado(df_c)
    stock, df_stock = calc_stock(wb_v)
    try:
        movimientos = build_movimientos(df_stock)
        print(f'  Movimientos de stock: {sum(len(v) for v in movimientos.values())} en {len(movimientos)} productos')
    except Exception as ex:   # si falla el detalle, la actualización sigue igual
        print(f'  AVISO: no se pudieron armar los movimientos de stock: {ex}')
        movimientos = {}
    try:
        try:
            retirado = calc_retirado(df_v, leer_retiros(wb_v))
            print(f'  Retiros parciales (hoja ENTREGAS): {len(retirado)} ventas pendientes con retiros')
        except Exception as ex:   # si falla, quedan los pendientes completos como antes
            print(f'  AVISO: no se pudieron leer los retiros de ENTREGAS: {ex}')
            retirado = {}
        pendientes = build_pendientes(df_v, df_stock, retirado)
        print(f'  Ventas pendientes de entrega: {len(pendientes)} ({sum(1 for p in pendientes if p["desc"])} ya descontadas en STOCK)')
    except Exception as ex:   # si falla, la actualización sigue igual
        print(f'  AVISO: no se pudieron armar las ventas pendientes: {ex}')
        pendientes = []
    catalog = cp.merge(stock, on='PRODUCTO', how='left')
    catalog['STOCK'] = catalog['STOCK'].fillna(0).round(1)
    lab_map = df_c[df_c['COSTO'].notna()].groupby('PRODUCTO')['COMPAÑÍA'].first().reset_index()
    catalog = catalog.merge(lab_map, on='PRODUCTO', how='left')

    # Products from COMPRAS (with PPP cost)
    catalog_json = []
    productos_en_compras = set()
    for _, r in catalog.iterrows():
        nombre = str(r['PRODUCTO']).strip().upper()
        productos_en_compras.add(nombre)
        catalog_json.append({
            'producto': r['PRODUCTO'],
            'costo':    round(float(r['COSTO_POND']), 4),
            'costo_rep': round(cotizador_prods.get(nombre, {}).get('costo', 0.0), 4),
            'stock':    float(r['STOCK']),
            'lab':      str(r['COMPAÑÍA']) if pd.notna(r['COMPAÑÍA']) else '',
            'desc':     descripciones.get(nombre, ''),
            'dosis':    cotizador_prods.get(nombre, {}).get('dosis', '')
        })

    # Add products from COTIZADOR not yet in COMPRAS
    for prod_upper, info in cotizador_prods.items():
        if prod_upper not in productos_en_compras:
            catalog_json.append({
                'producto': prod_upper,
                'costo':    round(info['costo'], 4),
                'costo_rep': round(info['costo'], 4),
                'stock':    0.0,
                'lab':      info['lab'],
                'desc':     info['desc'],
                'dosis':    info.get('dosis', '')
            })
    catalog_json.sort(key=lambda x: x['producto'])
    print(f'  Catalogo total: {len(catalog_json)} productos ({len(productos_en_compras)} con PPP, {len(catalog_json)-len(productos_en_compras)} solo COTIZADOR)')

    df_hist = df_v.merge(cp, on='PRODUCTO', how='left')

    def calc_mb(row):
        p, c = row['PRECIO'], row['COSTO_POND']
        if pd.isna(p) or pd.isna(c) or p == 0:
            return None
        mb = (p/IVA - c/IVA) / p * 100
        return round(mb, 1) if (mb == mb) and abs(mb) != float('inf') else None

    df_hist['MB_PCT'] = df_hist.apply(calc_mb, axis=1)

    ventas_json = {}
    for _, row in df_hist.iterrows():
        cliente = str(row['CLIENTE']) if pd.notna(row['CLIENTE']) else None
        if not cliente:
            continue
        if cliente not in ventas_json:
            ventas_json[cliente] = []
        fecha_str = ''
        if pd.notna(row['FECHA']):
            try:
                fecha_str = row['FECHA'].strftime('%d/%m/%Y') if hasattr(row['FECHA'],'strftime') else str(row['FECHA'])
            except:
                fecha_str = str(row['FECHA'])
        ventas_json[cliente].append({
            'fecha':     fecha_str,
            'producto':  str(row['PRODUCTO'])      if pd.notna(row['PRODUCTO'])      else '',
            'lab':       str(row['COMPAÑÍA'])      if pd.notna(row['COMPAÑÍA'])      else '',
            'volumen':   float(row['VOLUMEN'])     if pd.notna(row['VOLUMEN'])       else None,
            'precio':    float(row['PRECIO'])      if pd.notna(row['PRECIO'])        else None,
            'costo':     float(row['COSTO_POND'])  if pd.notna(row['COSTO_POND'])    else None,
            'mb_pct':    None if pd.isna(row['MB_PCT']) else row['MB_PCT'],
            'condicion': str(row['CONDICION'])     if pd.notna(row['CONDICION'])     else '',
            'total':     float(row['TOTAL C/IVA']) if pd.notna(row['TOTAL C/IVA'])   else None,
            'estado':    str(row['ESTADO']).strip().upper() if 'ESTADO' in row.index and pd.notna(row['ESTADO']) else '',
            'factura':   _txt(row.get('FACTURA N°')),
            'vto':       _fecha_ddmm(row.get('VTO CLIENTE')),
            'fecha_fact': _fecha_ddmm(row.get('FECHA FACT')),
            'remito':    _txt(row.get('RTO'))
        })

    return {
        'catalogo': catalog_json,
        'clientes': sorted(ventas_json.keys()),
        'ventas':   ventas_json,
        'movimientos': movimientos,
        'pendientes': pendientes
    }

def _txt(x):
    """Texto limpio ('' si está vacío o es '-')."""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return ''
    s = str(x).strip()
    return '' if s in ('-', 'nan', 'NaT') else s


def _fecha_ddmm(x):
    """Fecha como dd/mm/aaaa ('' si no hay)."""
    try:
        if x is None or pd.isna(x):
            return ''
        if hasattr(x, 'strftime'):
            return x.strftime('%d/%m/%Y')
        return str(x).strip()
    except Exception:
        return ''


def load_rucs():
    """Razón social -> RUC, de la lista EMPRESA / RUC de la hoja CONFIG de FACTURACION HISTORICA (OneDrive)."""
    url = os.environ.get('ONEDRIVE_FACTURACION', '').strip()
    if not url:
        print('::warning::Falta el secreto ONEDRIVE_FACTURACION: los pagarés no traen el RUC automático.')
        return {}
    data, metodo = _onedrive_bytes(url)
    print(f'  FACTURACION HISTORICA: OneDrive ({metodo}), {len(data):,} bytes')
    wb = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
    rucs, en_lista = {}, False
    for row in wb['CONFIG'].iter_rows(values_only=True):
        celdas = [str(x).strip().upper() if x is not None else '' for x in row[:4]]
        if 'EMPRESA' in celdas and 'RUC' in celdas:
            i_emp, i_ruc = celdas.index('EMPRESA'), celdas.index('RUC')
            en_lista = True
            continue
        if en_lista and len(row) > max(i_emp, i_ruc):
            emp, ruc = row[i_emp], row[i_ruc]
            if emp and ruc:
                rucs[str(emp).strip()] = str(ruc).strip()
    return rucs


def update_html(app_data):
    escribir_datos_cifrados(app_data)


def main():
    print('Descargando VENTAS...')
    ventas_file  = descargar_excel('VENTAS 26-27', 'ONEDRIVE_VENTAS_2627', lambda: download_from_gdrive(VENTAS_ID))
    print('Descargando COMPRAS...')
    compras_file = descargar_excel('COMPRAS 26-27', 'ONEDRIVE_COMPRAS_2627', lambda: download_from_gdrive(COMPRAS_ID))

    print('Cargando VENTAS...')
    df_v, wb_v = load_ventas(ventas_file)
    print('Cargando COMPRAS...')
    df_c = load_compras(compras_file)

    print('Descargando COTIZADOR...')
    cotizador_file = descargar_excel('COTIZADOR 26-27', 'ONEDRIVE_COTIZADOR_2627', lambda: download_from_gdrive(COTIZADOR_ID))
    print('Cargando descripciones...')
    descripciones, cotizador_prods = load_descripciones(cotizador_file)
    # Guardar tambien como JSON para respaldo
    with open('descripciones.json', 'w', encoding='utf-8') as f:
        json.dump(descripciones, f, ensure_ascii=False)

    print('Calculando datos...')
    app_data = build_app_data(df_v, df_c, wb_v, descripciones, cotizador_prods)
    try:
        app_data['rucs'] = load_rucs()
        print(f'  RUC de clientes: {len(app_data["rucs"])}')
    except Exception as ex:   # si falla, la actualización sigue igual (sin RUC automático)
        print(f'::warning::No se pudo leer FACTURACION HISTORICA ({ex}): los pagarés no traen el RUC automático.')
        app_data['rucs'] = {}
    update_html(app_data)
    print(f'Listo. Productos: {len(app_data["catalogo"])}, Clientes: {len(app_data["clientes"])}')

if __name__ == '__main__':
    main()
