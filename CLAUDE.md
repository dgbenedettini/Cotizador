# Cotizador Latitud Sur — memoria del proyecto

Dueño: Diego Benedettini (Latitud Sur S.A., Paraguay). Español rioplatense/paraguayo con voseo, conciso.
Forma de trabajo: **analizar antes de actuar, confirmar antes de cambiar, nunca romper lo que funciona**. Maqueta antes de cambios grandes.
Todo se pide desde una sola conversación (Dashboard + Cotizador + Fletes). Ver también el CLAUDE.md del repo Dashboard.

## Cómo funciona
- `index.html` (GitHub Pages: https://dgbenedettini.github.io/Cotizador/) con los datos **cifrados** (AES-256-GCM,
  PBKDF2 con sal `latitudsur-datos-v1`), clave en el secreto `CLAVE_DATOS`. Recuerda la llave en `localStorage`
  (`ls_k_cotizador`; también prueba `ls_k_dashboard`).
- **Dentro del dashboard:** pestaña Cotizador (iframe). El dashboard guarda la llave del cotizador al entrar
  (su secreto `CLAVE_COTIZADOR` debe ser **igual** a `CLAVE_DATOS` de este repo). Si se cambia una, cambiar la otra.
- `regenerar_html.py` lee de OneDrive VENTAS 26-27, COMPRAS 26-27, COTIZADOR 26-27 y FACTURACION
  (secretos `ONEDRIVE_*`; respaldo Google Drive) y reescribe `index.html`.
- `.github/workflows/actualizar_cotizador.yml`: corre cada 30 min y un "gate" actualiza una vez por franja
  (08, 11, 15, 17, 20 h, lun-sáb). `workflow_dispatch` siempre actualiza.
- `subir_facturas.py`: sube los PDF de facturas al **portal de clientes** (Supabase) desde la carpeta de OneDrive
  "FC EMITIDAS"; arma facturas de ERAS sobre la hoja en blanco del talonario. Si falla, no afecta al cotizador.
- `validar.html`: página pública para clientes (no usa `CLAVE_DATOS`). `pagares_cotizador.js` / `pagare_doc.js`: pagarés
  (RUC automático desde FACTURACION).

## Decisiones tomadas
- **Pendientes de entrega:** se descuentan los retiros parciales de la hoja ENTREGAS (`calc_retirado`), misma lógica
  que el dashboard. En el detalle se ve "X u (de Y, resto retirado)".
- Diciembre 2026: `CLAVE_DATOS` cambiada a una clave nueva (distinta de la vieja del dashboard), para que Juan pueda
  usar el cotizador sin tener una llave que abra datos viejos del dashboard.

## Antes de publicar un cambio
Partir del `main` actual, probar sin errores, commit como Diego, push directo a `main`, lanzar el workflow y verificar.
No publicar datos sin cifrar ni imprimir datos de clientes en los logs de Actions.
