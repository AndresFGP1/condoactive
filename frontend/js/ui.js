/* Utilidades de interfaz: creación segura de elementos, formatos, estados y ventanas. */

/** Crea un elemento. Usa textContent (nunca innerHTML) para evitar inyección de código. */
export function el(etiqueta, props = {}, ...hijos) {
  const n = document.createElement(etiqueta);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k === 'text') n.textContent = v;
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? '' : v);
  }
  for (const h of hijos.flat()) {
    if (h === null || h === undefined || h === false) continue;
    n.append(h.nodeType ? h : document.createTextNode(String(h)));
  }
  return n;
}

export const $ = (selector, raiz = document) => raiz.querySelector(selector);
export const vaciar = (nodo) => nodo.replaceChildren();

/* ---------- formatos ---------- */
const MONEDA = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 });
export const cop = (n) => `$${MONEDA.format(n)} COP`;

function aFecha(iso) {
  const [a, m, d] = iso.split('-').map(Number);
  return new Date(a, m - 1, d);
}
export function hoyISO() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
export function sumarDias(iso, dias) {
  const d = aFecha(iso);
  d.setDate(d.getDate() + dias);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
export function fecha(iso) {
  const hoy = hoyISO();
  if (iso === hoy) return 'Hoy';
  if (iso === sumarDias(hoy, 1)) return 'Mañana';
  return new Intl.DateTimeFormat('es-CO', { weekday: 'long', day: 'numeric', month: 'long' }).format(aFecha(iso));
}
export const franja = (ini, fin) => (fin ? `${ini} – ${fin}` : ini);
export const cuando = (iso, ini, fin) => `${fecha(iso)}, ${franja(ini, fin)}`;

/* ---------- insignias (el estado nunca depende solo del color) ---------- */
export const insignia = (tipo, texto) => el('span', { class: `badge badge-${tipo}` }, texto);
export const badgeAforo = (e) =>
  ({ disponible: insignia('ok', '✓ Disponible'), aforo_limite: insignia('warn', '! Aforo límite'), lleno: insignia('err', '✕ Aforo completo') })[e];
export const badgeReserva = (e) => (e === 'confirmada' ? insignia('ok', '✓ Confirmada') : insignia('err', '✕ Cancelada'));
export const badgePase = (e) =>
  ({ activo: insignia('ok', '✓ Activo'), programado: insignia('info', 'Programado'), vencido: insignia('warn', '! Vencido'), cancelado: insignia('err', '✕ Cancelado') })[e];
export const badgeUsuario = (e) =>
  ({ activo: insignia('ok', '✓ Activo'), pendiente: insignia('warn', '! Invitación pendiente'), inactivo: insignia('err', '✕ Inactivo') })[e];
export const badgeResultado = (e) =>
  ({ permitido: insignia('ok', '✓ Permitido'), vencido: insignia('warn', '! No vigente'), cancelado: insignia('err', '✕ Cancelado'), invalido: insignia('err', '✕ No válido') })[e];

/* ---------- estados de una región (carga, vacío, error) ---------- */
export function mostrarCargando(nodo, texto = 'Cargando…') {
  nodo.setAttribute('aria-busy', 'true');
  nodo.replaceChildren(el('p', { class: 'state', role: 'status' }, el('span', { class: 'spinner', 'aria-hidden': 'true' }), texto));
}
export function mostrarVacio(nodo, texto, enlace) {
  nodo.setAttribute('aria-busy', 'false');
  nodo.replaceChildren(el('div', { class: 'state' }, el('p', {}, texto), enlace || null));
}
export function mostrarError(nodo, err, reintentar) {
  nodo.setAttribute('aria-busy', 'false');
  nodo.replaceChildren(
    el('div', { class: 'state state-error', role: 'alert' },
      el('p', {}, err.mensaje || err.message),
      reintentar ? el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: reintentar }, 'Reintentar') : null)
  );
}
export function listo(nodo) {
  nodo.setAttribute('aria-busy', 'false');
}

/* ---------- tabla accesible (apilada como tarjetas en móvil con data-label) ---------- */
export function tabla(descripcion, columnas, filas) {
  const t = el('table', {}, el('caption', { class: 'sr-only' }, descripcion),
    el('thead', {}, el('tr', {}, columnas.map((c) => el('th', { scope: 'col' }, c)))));
  const cuerpo = el('tbody');
  for (const fila of filas) {
    const tr = el('tr');
    fila.forEach((celda, i) => {
      if (i === 0) tr.append(el('th', { scope: 'row' }, celda));
      else {
        const acciones = celda && celda.classList && celda.classList.contains('acciones');
        tr.append(el('td', { 'data-label': columnas[i], class: acciones ? 'cell-actions' : null }, celda));
      }
    });
    cuerpo.append(tr);
  }
  t.append(cuerpo);
  return t;
}

/* ---------- avisos ---------- */
export function avisar(texto) {
  let zona = $('#avisos');
  if (!zona) {
    zona = el('div', { id: 'avisos', class: 'toast-zone', role: 'status', 'aria-live': 'polite' });
    document.body.append(zona);
  }
  const t = el('p', { class: 'toast' }, texto);
  zona.append(t);
  setTimeout(() => t.remove(), 5000);
}

/* ---------- ventanas <dialog> ---------- */
export function abrir(dialogo) {
  if (!dialogo.open) dialogo.showModal();
}
export function cerrar(dialogo) {
  if (dialogo.open) dialogo.close();
}
/** Conecta los botones [data-cerrar] de un diálogo y el cierre al pulsar fuera. */
export function prepararDialogo(dialogo) {
  dialogo.querySelectorAll('[data-cerrar]').forEach((b) => b.addEventListener('click', () => cerrar(dialogo)));
  dialogo.addEventListener('click', (e) => {
    if (e.target === dialogo) cerrar(dialogo);
  });
  return dialogo;
}
/** Diálogo de confirmación. Devuelve una promesa con true/false. */
export function confirmar({ titulo, texto, confirmar: etiqueta = 'Confirmar', peligro = false }) {
  return new Promise((resolver) => {
    const d = el('dialog', { class: 'modal', 'aria-labelledby': 'dlg-confirmar-t' },
      el('div', { class: 'modal-box' },
        el('h2', { id: 'dlg-confirmar-t' }, titulo),
        el('p', { class: 'lead' }, texto),
        el('div', { class: 'modal-actions' },
          el('button', { class: 'btn btn-secondary', type: 'button', onclick: () => d.close('no') }, 'Volver'),
          el('button', { class: `btn ${peligro ? 'btn-danger' : 'btn-primary'}`, type: 'button', onclick: () => d.close('si') }, etiqueta))));
    d.addEventListener('close', () => {
      resolver(d.returnValue === 'si');
      d.remove();
    });
    d.addEventListener('click', (e) => {
      if (e.target === d) d.close('no');
    });
    document.body.append(d);
    d.showModal();
  });
}

/* ---------- formularios ---------- */
export function limpiarErrores(form) {
  form.querySelectorAll('[aria-invalid]').forEach((c) => {
    c.removeAttribute('aria-invalid');
    const d = (c.getAttribute('aria-describedby') || '').split(' ').filter((x) => !x.endsWith('-error')).join(' ');
    d ? c.setAttribute('aria-describedby', d) : c.removeAttribute('aria-describedby');
  });
  form.querySelectorAll('.error-text').forEach((p) => p.remove());
}
/** Muestra los errores por campo devueltos por el API y enfoca el primero. */
export function marcarErrores(form, campos = {}) {
  let primero = null;
  for (const [nombre, mensaje] of Object.entries(campos)) {
    const campo = form.elements[nombre];
    if (!campo || campo instanceof RadioNodeList) continue;
    const id = `${campo.id || nombre}-error`;
    campo.setAttribute('aria-invalid', 'true');
    campo.setAttribute('aria-describedby', [campo.getAttribute('aria-describedby'), id].filter(Boolean).join(' '));
    campo.closest('.field').append(el('p', { class: 'error-text', id }, mensaje));
    primero = primero || campo;
  }
  if (primero) primero.focus();
  return !!primero;
}
export function mostrarMensaje(nodo, texto, tipo = 'error') {
  nodo.className = tipo === 'error' ? 'form-error' : 'form-ok';
  nodo.setAttribute('role', tipo === 'error' ? 'alert' : 'status');
  nodo.textContent = texto;
  nodo.hidden = false;
}
export function ocultarMensaje(nodo) {
  nodo.hidden = true;
  nodo.textContent = '';
}
/** Deshabilita el botón de envío mientras se espera al servidor. */
export async function enviando(boton, tarea) {
  boton.disabled = true;
  boton.setAttribute('aria-busy', 'true');
  try {
    return await tarea();
  } finally {
    boton.disabled = false;
    boton.removeAttribute('aria-busy');
  }
}

/* ---------- imágenes ---------- */
export const ALT_IMAGEN = {
  tenis: 'Ilustración de una cancha de tenis vista desde arriba, con red central y una pelota amarilla',
  piscina: 'Ilustración de una piscina con tres carriles separados por líneas blancas',
  gimnasio: 'Ilustración de una barra con discos de pesas sobre el piso de un gimnasio',
};
