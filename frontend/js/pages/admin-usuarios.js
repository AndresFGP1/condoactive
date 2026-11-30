import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, abrir, avisar, badgeUsuario, cerrar, confirmar, el, enviando, limpiarErrores, listo, marcarErrores, mostrarCargando, mostrarError, mostrarMensaje, mostrarVacio, ocultarMensaje, prepararDialogo, tabla } from '../ui.js';

const yo = await iniciarPagina(['administrador']);
const zona = $('#usuarios');
const dlg = prepararDialogo($('#dlg-usuario'));
const dlgClave = prepararDialogo($('#dlg-clave'));
const form = $('#form-usuario');
const mensaje = $('#form-error');
const ROL = { residente: 'Residente', instructor: 'Instructor', administrador: 'Administrador' };
let editando = null;

function abrirFormulario(u) {
  editando = u ? u.id : null;
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  const f = form.elements;
  $('#dlg-usuario-t').textContent = u ? 'Editar usuario' : 'Invitar usuario';
  $('#btn-guardar').textContent = u ? 'Guardar cambios' : 'Enviar invitación';
  $('#campo-estado').hidden = !u;
  f.nombre.value = u ? u.nombre : '';
  f.correo.value = u ? u.correo : '';
  f.rol.value = u ? u.rol : 'residente';
  f.unidad.value = u && u.unidad ? u.unidad : '';
  f.estado.value = u ? u.estado : 'pendiente';
  abrir(dlg);
  f.nombre.focus();
}

async function eliminar(u) {
  const si = await confirmar({ titulo: '¿Eliminar al usuario?', texto: `Se eliminará la cuenta de ${u.nombre} junto con sus reservas e inscripciones. Esta acción no se puede deshacer.`, confirmar: 'Sí, eliminar', peligro: true });
  if (!si) return;
  try {
    await api.del(`/usuarios/${u.id}`);
    avisar('Usuario eliminado.');
    cargar();
  } catch (err) {
    avisar(err.mensaje);
  }
}

async function cargar() {
  mostrarCargando(zona, 'Cargando usuarios…');
  const rol = $('#filtro-rol').value;
  try {
    const { usuarios } = await api.get('/usuarios' + (rol ? `?rol=${rol}` : ''));
    if (!usuarios.length) return mostrarVacio(zona, 'No hay usuarios con ese filtro.');
    listo(zona);
    zona.replaceChildren(tabla('Usuarios de la copropiedad', ['Nombre', 'Correo', 'Rol', 'Unidad', 'Estado', 'Acciones'],
      usuarios.map((u) => [u.nombre, u.correo, ROL[u.rol], u.unidad || '—', badgeUsuario(u.estado),
        el('div', { class: 'acciones' },
          el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => abrirFormulario(u) }, 'Editar'),
          u.id !== yo.id ? el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => eliminar(u) }, 'Eliminar') : null)])));
  } catch (err) {
    mostrarError(zona, err, cargar);
  }
}

$('#btn-invitar').addEventListener('click', () => abrirFormulario(null));
$('#filtro-rol').addEventListener('change', cargar);
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  const f = form.elements;
  const cuerpo = { nombre: f.nombre.value, correo: f.correo.value, rol: f.rol.value, unidad: f.unidad.value };
  if (editando) cuerpo.estado = f.estado.value;
  try {
    const r = await enviando($('#btn-guardar'), () => (editando ? api.put(`/usuarios/${editando}`, cuerpo) : api.post('/usuarios', cuerpo)));
    cerrar(dlg);
    cargar();
    if (r.password_temporal) {
      $('#clave-temporal').textContent = r.password_temporal;
      abrir(dlgClave);
    } else avisar('Cambios guardados.');
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje || err.message);
    if (err.campos) marcarErrores(form, err.campos);
  }
});
cargar();
