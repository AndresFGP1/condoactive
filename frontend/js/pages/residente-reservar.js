import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, ALT_IMAGEN, abrir, cop, cuando, el, enviando, hoyISO, limpiarErrores, marcarErrores, mostrarMensaje, ocultarMensaje, prepararDialogo, sumarDias } from '../ui.js';

await iniciarPagina(['residente']);
const id = Number(new URLSearchParams(location.search).get('amenidad'));
if (!id) location.replace('residente-catalogo.html');

const form = $('#form-reserva');
const mensaje = $('#form-error');
const zonaHorarios = $('#horarios');
const boton = $('#btn-reservar');
const dlg = prepararDialogo($('#dlg-ok'));
let amenidad;
let bloques = [];

try {
  ({ amenidad } = await api.get(`/amenidades/${id}`));
} catch {
  location.replace('residente-catalogo.html');
}

// Cabecera de la amenidad
$('#banner-img').src = `assets/img/${amenidad.imagen}.svg`;
$('#banner-img').alt = ALT_IMAGEN[amenidad.imagen];
$('#banner-titulo').textContent = amenidad.nombre;
$('#banner-info').textContent = `Aforo máximo ${amenidad.aforo_max} personas · ${amenidad.cobro_adicional ? 'Costo por uso: ' + cop(amenidad.valor_uso) : 'Incluido en la cuota mensual'}`;
document.title = `Reservar ${amenidad.nombre} · CondoActive`;
form.elements.fecha.min = hoyISO();
form.elements.fecha.max = sumarDias(hoyISO(), 30);
form.elements.fecha.value = hoyISO();
form.elements.personas.max = amenidad.aforo_max;
form.elements.personas.value = 1;
$('#r-espacio').textContent = amenidad.nombre;

const seleccionado = () => form.elements.hora?.value || '';

function disponible(i, duracion, personas) {
  for (let k = 0; k < duracion; k++) {
    const b = bloques[i + k];
    if (!b || b.pasado || b.libres < personas) return false;
  }
  return true;
}

function pintarHorarios() {
  const duracion = Number(form.elements.duracion.value);
  const personas = Number(form.elements.personas.value) || 1;
  const previo = seleccionado();
  const chips = bloques.map((b, i) => {
    const ok = disponible(i, duracion, personas);
    const entrada = el('input', { type: 'radio', name: 'hora', value: b.hora_inicio, disabled: !ok, checked: ok && b.hora_inicio === previo });
    return el('label', { class: 'chip' }, entrada, el('span', {}, b.hora_inicio, el('small', {}, b.pasado ? 'pasó' : ok ? `${b.libres} libres` : 'completo')));
  });
  zonaHorarios.replaceChildren(...(chips.length ? chips : [el('p', { class: 'hint' }, 'No hay horarios para esta fecha.')]));
  actualizarResumen();
}

function actualizarResumen() {
  const h = seleccionado();
  const duracion = Number(form.elements.duracion.value);
  const personas = Number(form.elements.personas.value) || 0;
  const fin = h ? `${String(Number(h.slice(0, 2)) + duracion).padStart(2, '0')}:00` : null;
  $('#r-cuando').textContent = h ? cuando(form.elements.fecha.value, h, fin) : 'Elige un horario';
  $('#r-personas').textContent = personas ? `${personas}` : '—';
  $('#r-costo').textContent = amenidad.cobro_adicional ? cop(amenidad.valor_uso) : 'Incluido en la cuota mensual';
  boton.disabled = !h;
}

async function cargarBloques() {
  zonaHorarios.replaceChildren(el('p', { class: 'hint', role: 'status' }, 'Consultando disponibilidad…'));
  try {
    ({ bloques } = await api.get(`/amenidades/${id}/disponibilidad?fecha=${form.elements.fecha.value}`));
    pintarHorarios();
  } catch (err) {
    zonaHorarios.replaceChildren(el('p', { class: 'form-error', role: 'alert' }, err.mensaje || err.message));
  }
}

form.elements.fecha.addEventListener('change', cargarBloques);
form.elements.duracion.addEventListener('change', pintarHorarios);
form.elements.personas.addEventListener('input', pintarHorarios);
zonaHorarios.addEventListener('change', actualizarResumen);

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  const duracion = Number(form.elements.duracion.value);
  try {
    const { reserva } = await enviando(boton, () => api.post('/reservas', {
      amenidad_id: id, fecha: form.elements.fecha.value, hora_inicio: seleccionado(), duracion, personas: Number(form.elements.personas.value),
    }));
    $('#ok-detalle').replaceChildren(
      ...[['Espacio', reserva.amenidad.nombre], ['Fecha y hora', cuando(reserva.fecha, reserva.hora_inicio, reserva.hora_fin)], ['Personas', String(reserva.personas)], ['Código del pase', reserva.codigo]]
        .map(([t, v]) => el('div', {}, el('dt', {}, t), el('dd', {}, v))));
    $('#ok-pase').href = `residente-pase-qr.html?codigo=${encodeURIComponent(reserva.codigo)}`;
    abrir(dlg);
    cargarBloques();
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje || err.message);
    if (err.campos) marcarErrores(form, err.campos);
    if (err.codigo === 'aforo_completo') cargarBloques();
  }
});

await cargarBloques();
