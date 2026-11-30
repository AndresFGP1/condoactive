import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, abrir, cop, cuando, el, enviando, insignia, limpiarErrores, listo, marcarErrores, mostrarCargando, mostrarError, mostrarMensaje, mostrarVacio, ocultarMensaje, prepararDialogo, tabla } from '../ui.js';

await iniciarPagina(['residente']);
const form = $('#form-pago');
const zonaClases = $('#clases');
const zonaPagos = $('#pagos');
const mensaje = $('#form-error');
const boton = $('#btn-pagar');
const dlg = prepararDialogo($('#dlg-ok'));
let clases = [];

const metodo = () => form.elements.metodo.value;
const claseElegida = () => clases.find((c) => String(c.id) === (form.elements.clase_id?.value || ''));

function estadoClase(c) {
  if (c.inscrito) return insignia('ok', '✓ Ya estás inscrito');
  if (c.cupos_cerrados) return insignia('err', '✕ Cupos cerrados');
  if (c.cupos_disponibles === 0) return insignia('err', '✕ Sin cupos');
  return insignia('ok', `${c.cupos_disponibles} cupos libres`);
}

function pintarClases() {
  zonaClases.setAttribute('aria-busy', 'false');
  if (!clases.length) return mostrarVacio(zonaClases, 'No hay clases programadas por ahora.');
  const pedida = new URLSearchParams(location.search).get('clase');
  zonaClases.replaceChildren(...clases.map((c) => {
    const bloqueada = c.inscrito || c.cupos_cerrados || c.cupos_disponibles === 0;
    return el('label', { class: 'option-card' },
      el('div', { class: 'row' },
        el('span', { class: 'title' }, el('input', { type: 'radio', name: 'clase_id', value: c.id, disabled: bloqueada, checked: !bloqueada && String(c.id) === pedida }), c.disciplina),
        estadoClase(c)),
      el('span', { class: 'meta' }, `${cuando(c.fecha, c.hora_inicio, c.hora_fin)} · ${c.amenidad.nombre} · Instructor ${c.instructor.nombre} · ${cop(c.valor)}`));
  }));
  actualizar();
}

function actualizar() {
  const esPse = metodo() === 'PSE';
  for (const n of ['banco', 'documento']) form.elements[n].closest('.field').hidden = !esPse;
  form.elements.banco.required = esPse;
  form.elements.documento.required = esPse;
  const c = claseElegida();
  boton.disabled = !c;
  boton.textContent = c ? `Pagar ${cop(c.valor)} con ${metodo()}` : 'Elige una clase para pagar';
}

async function cargarPagos() {
  mostrarCargando(zonaPagos, 'Cargando tus pagos…');
  try {
    const { pagos } = await api.get('/pagos');
    if (!pagos.length) return mostrarVacio(zonaPagos, 'Todavía no has realizado pagos.');
    listo(zonaPagos);
    zonaPagos.replaceChildren(tabla('Historial de pagos', ['Clase', 'Fecha de la clase', 'Método', 'Referencia', 'Valor'],
      pagos.map((p) => [p.clase.disciplina, cuando(p.clase.fecha, p.clase.hora_inicio), p.metodo + (p.banco ? ` · ${p.banco}` : ''), p.referencia, cop(p.valor)])));
  } catch (err) {
    mostrarError(zonaPagos, err, cargarPagos);
  }
}

async function cargarClases() {
  mostrarCargando(zonaClases, 'Cargando clases…');
  try {
    ({ clases } = await api.get('/clases'));
    pintarClases();
  } catch (err) {
    mostrarError(zonaClases, err, cargarClases);
  }
}

form.addEventListener('change', actualizar);
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  const c = claseElegida();
  if (!c) return;
  const cuerpo = { clase_id: c.id, metodo: metodo() };
  if (metodo() === 'PSE') Object.assign(cuerpo, { banco: form.elements.banco.value, documento: form.elements.documento.value.trim() });
  try {
    const { pago } = await enviando(boton, () => api.post('/pagos', cuerpo));
    $('#ok-detalle').replaceChildren(...[['Clase', pago.clase.disciplina], ['Valor', cop(pago.valor)], ['Referencia', pago.referencia], ['Código del pase', pago.codigo]]
      .map(([t, v]) => el('div', {}, el('dt', {}, t), el('dd', {}, v))));
    $('#ok-pase').href = `residente-pase-qr.html?codigo=${encodeURIComponent(pago.codigo)}`;
    abrir(dlg);
    form.elements.documento.value = '';
    await Promise.all([cargarClases(), cargarPagos()]);
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje || err.message);
    if (err.campos) marcarErrores(form, err.campos);
    if (['clase_llena', 'cupos_cerrados', 'ya_inscrito'].includes(err.codigo)) cargarClases();
  }
});

await Promise.all([cargarClases(), cargarPagos()]);
