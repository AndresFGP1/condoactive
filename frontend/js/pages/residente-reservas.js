import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, avisar, badgeReserva, confirmar, cuando, el, listo, mostrarCargando, mostrarError, mostrarVacio, tabla } from '../ui.js';

await iniciarPagina(['residente']);
const zona = $('#reservas');

const esFutura = (r) => new Date(`${r.fecha}T${r.hora_fin}`) > new Date();
const vigente = (r) => r.codigo && r.vigente_hasta && new Date(r.vigente_hasta.replace(' ', 'T')) > new Date();

async function cancelar(r) {
  const si = await confirmar({
    titulo: '¿Cancelar la reserva?',
    texto: `Se liberará tu turno en ${r.amenidad.nombre} (${cuando(r.fecha, r.hora_inicio, r.hora_fin)}).`,
    confirmar: 'Sí, cancelar reserva', peligro: true,
  });
  if (!si) return;
  try {
    await api.del(`/reservas/${r.id}`);
    avisar('Reserva cancelada.');
    cargar();
  } catch (err) {
    avisar(err.mensaje);
  }
}

async function cargar() {
  mostrarCargando(zona, 'Cargando tus reservas…');
  try {
    const { reservas } = await api.get('/reservas');
    if (!reservas.length) return mostrarVacio(zona, 'Aún no tienes reservas.', el('a', { class: 'btn btn-primary', href: 'residente-catalogo.html' }, 'Reservar un espacio'));
    const orden = [...reservas].sort((a, b) => (a.estado === b.estado ? 0 : a.estado === 'confirmada' ? -1 : 1) || `${a.fecha}${a.hora_inicio}`.localeCompare(`${b.fecha}${b.hora_inicio}`));
    listo(zona);
    zona.replaceChildren(tabla('Mis reservas', ['Espacio / Clase', 'Fecha / Hora', 'Personas', 'Estado', 'Acción'],
      orden.map((r) => [r.amenidad.nombre, cuando(r.fecha, r.hora_inicio, r.hora_fin), String(r.personas), badgeReserva(r.estado),
        el('div', { class: 'acciones' },
          r.estado === 'confirmada' && vigente(r) ? el('a', { class: 'btn btn-secondary btn-sm', href: `residente-pase-qr.html?codigo=${encodeURIComponent(r.codigo)}` }, 'Ver pase') : null,
          r.estado === 'confirmada' && esFutura(r) ? el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => cancelar(r) }, 'Cancelar') : null)])));
  } catch (err) {
    mostrarError(zona, err, cargar);
  }
}
cargar();
