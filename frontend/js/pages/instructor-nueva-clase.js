import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, abrir, el, enviando, hoyISO, limpiarErrores, marcarErrores, mostrarMensaje, ocultarMensaje, prepararDialogo } from '../ui.js';

await iniciarPagina(['instructor', 'administrador']);
const form = $('#form-clase');
const mensaje = $('#form-error');
const dlg = prepararDialogo($('#dlg-ok'));
let claseId = Number(new URLSearchParams(location.search).get('id')) || null;

const { amenidades } = await api.get('/amenidades');
form.elements.amenidad_id.replaceChildren(...amenidades.filter((a) => a.permite_clases).map((a) => el('option', { value: a.id }, `${a.nombre} (aforo ${a.aforo_max})`)));
form.elements.fecha.min = hoyISO();

function modoEdicion() {
  $('h1').textContent = 'Editar clase';
  $('.mobilebar-title').textContent = 'Editar clase';
  $('#btn-guardar').textContent = 'Guardar cambios';
  document.title = 'Editar clase · CondoActive';
}

if (claseId) {
  try {
    const { clase } = await api.get(`/clases/${claseId}`);
    modoEdicion();
    form.elements.disciplina.value = clase.disciplina;
    form.elements.amenidad_id.value = clase.amenidad.id;
    form.elements.fecha.value = clase.fecha;
    form.elements.hora_inicio.value = clase.hora_inicio;
    form.elements.duracion_min.value = String(clase.duracion_min);
    form.elements.cupo_max.value = clase.cupo_max;
    form.elements.valor.value = clase.valor;
    form.elements.descripcion.value = clase.descripcion;
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje);
  }
} else {
  form.elements.fecha.value = hoyISO();
  form.elements.hora_inicio.value = '17:00';
  form.elements.cupo_max.value = 10;
  form.elements.valor.value = 25000;
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  const f = form.elements;
  const cuerpo = {
    amenidad_id: Number(f.amenidad_id.value), disciplina: f.disciplina.value, descripcion: f.descripcion.value, fecha: f.fecha.value,
    hora_inicio: f.hora_inicio.value, duracion_min: Number(f.duracion_min.value), cupo_max: Number(f.cupo_max.value), valor: Number(f.valor.value),
  };
  try {
    const { clase } = await enviando($('#btn-guardar'), () => (claseId ? api.put(`/clases/${claseId}`, cuerpo) : api.post('/clases', cuerpo)));
    if (!claseId) {
      claseId = clase.id;
      history.replaceState(null, '', `?id=${claseId}`);
      modoEdicion();
    }
    abrir(dlg);
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje || err.message);
    if (err.campos) marcarErrores(form, err.campos);
  }
});
