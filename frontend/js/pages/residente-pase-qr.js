import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, badgePase, cuando, el, listo, mostrarCargando, mostrarError, mostrarVacio } from '../ui.js';

await iniciarPagina(['residente']);
const zona = $('#pase');
const NS = 'http://www.w3.org/2000/svg';

/** Dibuja una representación visual del código (patrón determinista a partir del texto).
 *  La validación real se hace en el servidor con el código escrito; para un QR estándar
 *  escaneable se puede sustituir por una librería como «qrcode». */
function dibujar(codigo) {
  const n = 25;
  let semilla = 7;
  for (const c of codigo) semilla = (semilla * 31 + c.charCodeAt(0)) & 0x7fffffff;
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${n} ${n}`);
  svg.setAttribute('class', 'qr-svg');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', `Representación visual del código del pase ${codigo}`);
  const celda = (x, y, w, h, color) => {
    const r = document.createElementNS(NS, 'rect');
    r.setAttribute('x', x); r.setAttribute('y', y); r.setAttribute('width', w); r.setAttribute('height', h); r.setAttribute('fill', color);
    svg.append(r);
  };
  celda(0, 0, n, n, '#fff');
  const buscador = (ox, oy) => { celda(ox, oy, 7, 7, '#1A202C'); celda(ox + 1, oy + 1, 5, 5, '#fff'); celda(ox + 2, oy + 2, 3, 3, '#1A202C'); };
  buscador(0, 0); buscador(n - 7, 0); buscador(0, n - 7);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    if ((x < 8 && y < 8) || (x > n - 9 && y < 8) || (x < 8 && y > n - 9)) continue;
    semilla = (Math.imul(semilla, 1103515245) + 12345 + x * 31 + y * 17) & 0x7fffffff;
    if ((semilla >> 8) % 3 === 0) celda(x, y, 1, 1, '#1A202C');
  }
  return svg;
}

function mostrar(pases, actual) {
  const p = actual;
  const selector = pases.length > 1
    ? el('div', { class: 'field' },
        el('label', { for: 'sel-pase' }, 'Elige un pase'),
        el('select', { id: 'sel-pase', onchange: (e) => mostrar(pases, pases.find((x) => x.codigo === e.target.value)) },
          pases.map((x) => el('option', { value: x.codigo, selected: x.codigo === p.codigo }, `${x.titulo} · ${cuando(x.fecha, x.hora_inicio, x.hora_fin)}`))))
    : null;
  const fmt = (t) => cuando(t.slice(0, 10), t.slice(11, 16));
  const filas = [['Titular', `${p.titular}${p.unidad ? ' · ' + p.unidad : ''}`], ['Código', p.codigo], ['Vigente desde', fmt(p.vigente_desde)], ['Vigente hasta', fmt(p.vigente_hasta)]];
  listo(zona);
  zona.replaceChildren(el('section', { class: 'card pass', 'aria-labelledby': 't-pase' },
    el('div', { class: 'pass-qr' }, dibujar(p.codigo)),
    el('div', { class: 'pass-detail' },
      selector,
      el('div', {}, el('h2', { id: 't-pase' }, p.titulo), el('p', { class: 'sub' }, cuando(p.fecha, p.hora_inicio, p.hora_fin)), badgePase(p.estado)),
      el('dl', { class: 'rows' }, filas.map(([t, v]) => el('div', {}, el('dt', {}, t), el('dd', {}, v)))),
      el('p', { class: 'callout' }, 'Entrega este código al personal de portería. Ellos lo validan en el sistema para permitirte el ingreso.'),
      el('div', {}, el('a', { class: 'btn btn-secondary', href: 'residente-reservas.html' }, 'Volver a mis reservas')))));
}

async function cargar() {
  mostrarCargando(zona, 'Cargando tus pases…');
  try {
    const { pases } = await api.get('/pases');
    if (!pases.length) return mostrarVacio(zona, 'No tienes pases activos. Reserva un espacio o inscríbete a una clase para obtener uno.', el('a', { class: 'btn btn-primary', href: 'residente-catalogo.html' }, 'Ir al catálogo'));
    const pedido = new URLSearchParams(location.search).get('codigo');
    mostrar(pases, pases.find((p) => p.codigo === pedido) || pases[0]);
  } catch (err) {
    mostrarError(zona, err, cargar);
  }
}
cargar();
