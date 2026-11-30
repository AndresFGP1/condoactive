import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, badgeResultado, cuando, el, enviando, hoyISO, limpiarErrores, listo, marcarErrores, mostrarCargando, mostrarError, mostrarMensaje, mostrarVacio, ocultarMensaje, tabla } from '../ui.js';

await iniciarPagina(['instructor', 'administrador']);
const form = $('#form-acceso');
const mensaje = $('#form-error');
const zonaResultado = $('#resultado');
const zonaHistorial = $('#historial');

const TITULO = { permitido: '✓ Acceso permitido', vencido: '! Pase no vigente', cancelado: '✕ Reserva cancelada', invalido: '✕ Código no válido' };

function pintarResultado(r) {
  const filas = r.pase
    ? [['Titular', `${r.pase.titular}${r.pase.unidad ? ' · ' + r.pase.unidad : ''}`], ['Espacio / clase', r.pase.titulo], ['Fecha y hora', cuando(r.pase.fecha, r.pase.hora_inicio, r.pase.hora_fin)], ['Código', r.pase.codigo]]
    : [];
  zonaResultado.replaceChildren(el('div', { class: 'result' },
    el('p', { class: `banner-result result-${r.resultado}` }, TITULO[r.resultado]),
    el('p', {}, r.mensaje),
    filas.length ? el('dl', { class: 'rows' }, filas.map(([t, v]) => el('div', {}, el('dt', {}, t), el('dd', {}, v)))) : null));
}

async function cargarHistorial() {
  try {
    const { ingresos } = await api.get('/acceso/historial?limite=10');
    if (!ingresos.length) return mostrarVacio(zonaHistorial, 'Todavía no se han validado códigos.');
    listo(zonaHistorial);
    zonaHistorial.replaceChildren(tabla('Últimos ingresos', ['Hora', 'Código', 'Residente', 'Resultado'],
      ingresos.map((i) => [i.creado_en.startsWith(hoyISO()) ? i.creado_en.slice(11, 16) : i.creado_en.slice(0, 16), i.codigo_leido, i.titular || '—', badgeResultado(i.resultado)])));
  } catch (err) {
    mostrarError(zonaHistorial, err, cargarHistorial);
  }
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  try {
    const r = await enviando($('#btn-validar'), () => api.post('/acceso/validar', { codigo: form.elements.codigo.value }));
    pintarResultado(r);
    form.elements.codigo.select();
    cargarHistorial();
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje || err.message);
    if (err.campos) marcarErrores(form, err.campos);
  }
});

mostrarCargando(zonaHistorial, 'Cargando historial…');
cargarHistorial();
