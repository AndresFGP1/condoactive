import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, abrir, avisar, cerrar, confirmar, cop, el, enviando, insignia, limpiarErrores, listo, marcarErrores, mostrarCargando, mostrarError, mostrarMensaje, mostrarVacio, ocultarMensaje, prepararDialogo, tabla } from '../ui.js';

await iniciarPagina(['administrador']);
const zona = $('#amenidades');
const dlg = prepararDialogo($('#dlg-amenidad'));
const form = $('#form-amenidad');
const mensaje = $('#form-error');
let editando = null; // id de la amenidad en edición (null = creación)
let lista = [];

function abrirFormulario(a) {
  editando = a ? a.id : null;
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  $('#dlg-amenidad-t').textContent = a ? 'Editar amenidad' : 'Nueva amenidad';
  const f = form.elements;
  f.nombre.value = a ? a.nombre : '';
  f.imagen.value = a ? a.imagen : 'tenis';
  f.aforo_max.value = a ? a.aforo_max : 10;
  f.hora_apertura.value = a ? a.hora_apertura : '06:00';
  f.hora_cierre.value = a ? a.hora_cierre : '21:00';
  f.valor_uso.value = a ? a.valor_uso : 0;
  f.cobro_adicional.checked = a ? a.cobro_adicional : false;
  f.permite_clases.checked = a ? a.permite_clases : false;
  f.activa.checked = a ? a.activa : true;
  abrir(dlg);
  f.nombre.focus();
}

async function eliminar(a) {
  const si = await confirmar({ titulo: '¿Eliminar la amenidad?', texto: `Se eliminará «${a.nombre}». Si tiene reservas o clases asociadas, el sistema no lo permitirá y podrás desactivarla en su lugar.`, confirmar: 'Sí, eliminar', peligro: true });
  if (!si) return;
  try {
    await api.del(`/amenidades/${a.id}`);
    avisar('Amenidad eliminada.');
    cargar();
  } catch (err) {
    avisar(err.mensaje);
  }
}

async function cargar() {
  mostrarCargando(zona, 'Cargando amenidades…');
  try {
    ({ amenidades: lista } = await api.get('/amenidades?todas=1'));
    if (!lista.length) return mostrarVacio(zona, 'Todavía no hay amenidades. Crea la primera.');
    listo(zona);
    zona.replaceChildren(tabla('Listado de amenidades', ['Amenidad', 'Aforo máximo', 'Horario', 'Cobro adicional', 'Estado', 'Acciones'],
      lista.map((a) => [a.nombre, `${a.aforo_max} personas`, `${a.hora_apertura} – ${a.hora_cierre}`, a.cobro_adicional ? cop(a.valor_uso) : 'No',
        a.activa ? insignia('ok', '✓ Activa') : insignia('err', '✕ Inactiva'),
        el('div', { class: 'acciones' },
          el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => abrirFormulario(a) }, 'Editar'),
          el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => eliminar(a) }, 'Eliminar'))])));
    const pedida = Number(new URLSearchParams(location.search).get('editar'));
    const a = lista.find((x) => x.id === pedida);
    if (a && !dlg.open && !cargar.yaAbierto) {
      cargar.yaAbierto = true;
      abrirFormulario(a);
    }
  } catch (err) {
    mostrarError(zona, err, cargar);
  }
}

$('#btn-nueva').addEventListener('click', () => abrirFormulario(null));
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  const f = form.elements;
  const cuerpo = {
    nombre: f.nombre.value, imagen: f.imagen.value, aforo_max: Number(f.aforo_max.value), hora_apertura: f.hora_apertura.value, hora_cierre: f.hora_cierre.value,
    valor_uso: Number(f.valor_uso.value) || 0, cobro_adicional: f.cobro_adicional.checked, permite_clases: f.permite_clases.checked, activa: f.activa.checked,
  };
  try {
    await enviando($('#btn-guardar'), () => (editando ? api.put(`/amenidades/${editando}`, cuerpo) : api.post('/amenidades', cuerpo)));
    cerrar(dlg);
    avisar(editando ? 'Cambios guardados.' : 'Amenidad creada.');
    cargar();
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje || err.message);
    if (err.campos) marcarErrores(form, err.campos);
  }
});
cargar();
