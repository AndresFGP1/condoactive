import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, avisar, confirmar, cop, cuando, el, insignia, listo, mostrarCargando, mostrarError, mostrarVacio, tabla } from '../ui.js';

await iniciarPagina(['instructor', 'administrador']);
const zona = $('#clases');

async function alternarCupos(c) {
  try {
    await api.patch(`/clases/${c.id}`, { cupos_cerrados: !c.cupos_cerrados });
    avisar(c.cupos_cerrados ? 'Cupos abiertos de nuevo.' : 'Cupos cerrados.');
    cargar();
  } catch (err) {
    avisar(err.mensaje);
  }
}

async function eliminar(c) {
  const si = await confirmar({ titulo: '¿Eliminar la clase?', texto: `Se eliminará «${c.disciplina}» (${cuando(c.fecha, c.hora_inicio)}). Esta acción no se puede deshacer.`, confirmar: 'Sí, eliminar', peligro: true });
  if (!si) return;
  try {
    await api.del(`/clases/${c.id}`);
    avisar('Clase eliminada.');
    cargar();
  } catch (err) {
    avisar(err.mensaje);
  }
}

async function cargar() {
  mostrarCargando(zona, 'Cargando tus clases…');
  try {
    const { clases } = await api.get('/clases?mias=1');
    if (!clases.length) return mostrarVacio(zona, 'Aún no has publicado clases.', el('a', { class: 'btn btn-primary', href: 'instructor-nueva-clase.html' }, 'Crear la primera clase'));
    listo(zona);
    zona.replaceChildren(tabla('Clases publicadas', ['Disciplina', 'Fecha / Hora', 'Inscritos / Cupo', 'Recaudo', 'Estado', 'Acción'],
      clases.map((c) => [c.disciplina, cuando(c.fecha, c.hora_inicio, c.hora_fin), `${c.inscritos} / ${c.cupo_max} alumnos`, cop(c.recaudo),
        c.cupos_cerrados ? insignia('err', '✕ Cupos cerrados') : c.cupos_disponibles === 0 ? insignia('warn', '! Lleno') : insignia('ok', '✓ Abierta'),
        el('div', { class: 'acciones' },
          el('a', { class: 'btn btn-primary btn-sm', href: `instructor-nueva-clase.html?id=${c.id}` }, 'Gestionar'),
          el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => alternarCupos(c) }, c.cupos_cerrados ? 'Abrir cupos' : 'Cerrar cupos'),
          el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => eliminar(c) }, 'Eliminar'))])));
  } catch (err) {
    mostrarError(zona, err, cargar);
  }
}
cargar();
