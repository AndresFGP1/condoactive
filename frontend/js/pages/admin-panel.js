import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, badgeReserva, cop, cuando, el, insignia, listo, mostrarCargando, mostrarError, mostrarVacio, tabla } from '../ui.js';

await iniciarPagina(['administrador']);

function metrica(clase, etiqueta, valor) {
  return el('div', { class: `metric ${clase}` }, el('div', { class: 'metric-body' }, el('p', { class: 'metric-label' }, etiqueta), el('p', { class: 'metric-value' }, valor)));
}

async function cargarMetricas() {
  const zona = $('#metricas');
  mostrarCargando(zona);
  try {
    const m = await api.get('/admin/metricas');
    listo(zona);
    zona.replaceChildren(
      metrica('', 'Ocupación promedio por reserva', `${String(m.ocupacion_promedio_pct).replace('.', ',')} %`),
      metrica('metric-ok', 'Recaudo de clases (mes)', cop(m.recaudo_clases_mes)),
      metrica('metric-warn', 'Reservas del mes', `${m.reservas_mes} reservas`),
      metrica('', 'Usuarios activos', String(m.usuarios_activos)));
  } catch (err) {
    mostrarError(zona, err, cargarMetricas);
  }
}

async function cargarAmenidades() {
  const zona = $('#amenidades');
  mostrarCargando(zona);
  try {
    const { amenidades } = await api.get('/amenidades?todas=1');
    if (!amenidades.length) return mostrarVacio(zona, 'No hay amenidades registradas.');
    listo(zona);
    zona.replaceChildren(tabla('Configuración de aforos y tarifas', ['Amenidad', 'Aforo máximo', 'Horario de operación', 'Cobro adicional', 'Estado', 'Acción'],
      amenidades.map((a) => [a.nombre, `${a.aforo_max} personas`, `${a.hora_apertura} – ${a.hora_cierre}`, a.cobro_adicional ? cop(a.valor_uso) : 'No',
        a.activa ? insignia('ok', '✓ Activa') : insignia('err', '✕ Inactiva'),
        el('div', { class: 'acciones' }, el('a', { class: 'btn btn-secondary btn-sm', href: `admin-amenidades.html?editar=${a.id}` }, 'Editar'))])));
  } catch (err) {
    mostrarError(zona, err, cargarAmenidades);
  }
}

async function cargarReservas() {
  const zona = $('#reservas');
  mostrarCargando(zona);
  try {
    const { reservas } = await api.get('/reservas?limite=8');
    if (!reservas.length) return mostrarVacio(zona, 'Todavía no hay reservas.');
    listo(zona);
    zona.replaceChildren(tabla('Reservas recientes', ['Residente', 'Espacio', 'Fecha / Hora', 'Personas', 'Estado'],
      reservas.map((r) => [r.usuario ? `${r.usuario.nombre}${r.usuario.unidad ? ' · ' + r.usuario.unidad : ''}` : '—', r.amenidad.nombre, cuando(r.fecha, r.hora_inicio, r.hora_fin), String(r.personas), badgeReserva(r.estado)])));
  } catch (err) {
    mostrarError(zona, err, cargarReservas);
  }
}

cargarMetricas();
cargarAmenidades();
cargarReservas();
