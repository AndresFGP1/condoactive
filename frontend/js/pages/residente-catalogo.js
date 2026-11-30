import { api } from '../api.js';
import { iniciarPagina } from '../layout.js';
import { $, ALT_IMAGEN, badgeAforo, badgeReserva, cop, cuando, el, listo, mostrarCargando, mostrarError, mostrarVacio, tabla } from '../ui.js';

await iniciarPagina(['residente']);
const zonaAmenidades = $('#amenidades');
const zonaProximas = $('#proximas');

function tarjeta(a) {
  const costo = a.cobro_adicional ? `Costo por uso: ${cop(a.valor_uso)}` : 'Costo: incluido en la cuota mensual';
  return el('article', { class: 'amenity' },
    el('img', { src: `assets/img/${a.imagen}.svg`, alt: ALT_IMAGEN[a.imagen], width: 800, height: 450, loading: 'lazy' }),
    el('div', { class: 'amenity-body' },
      el('h3', {}, a.nombre),
      el('p', {}, a.descripcion),
      el('p', {}, `Aforo máximo: ${a.aforo_max} personas (${a.ocupacion_actual}/${a.aforo_max} ahora)`),
      el('p', {}, `Horario: ${a.hora_apertura} – ${a.hora_cierre}`),
      el('p', {}, costo),
      badgeAforo(a.estado_aforo),
      el('div', { class: 'acciones' },
        el('a', { class: 'btn btn-primary', href: `residente-reservar.html?amenidad=${a.id}` }, 'Reservar turno'),
        a.permite_clases ? el('a', { class: 'btn btn-secondary', href: 'residente-clases-pagos.html' }, 'Ver clases') : null)));
}

async function cargar() {
  mostrarCargando(zonaAmenidades, 'Cargando amenidades…');
  mostrarCargando(zonaProximas, 'Cargando tus próximas reservas…');
  try {
    const [{ amenidades }, { reservas }] = await Promise.all([api.get('/amenidades'), api.get('/reservas?proximas=1&limite=5')]);
    listo(zonaAmenidades);
    zonaAmenidades.replaceChildren(...(amenidades.length ? amenidades.map(tarjeta) : [el('p', { class: 'state' }, 'No hay amenidades disponibles por ahora.')]));
    if (!reservas.length) {
      mostrarVacio(zonaProximas, 'No tienes reservas próximas.');
    } else {
      listo(zonaProximas);
      zonaProximas.replaceChildren(tabla('Próximas reservas', ['Espacio / Clase', 'Fecha / Hora', 'Estado', 'Acción'],
        reservas.map((r) => [r.amenidad.nombre, cuando(r.fecha, r.hora_inicio, r.hora_fin), badgeReserva(r.estado),
          el('div', { class: 'acciones' }, r.codigo ? el('a', { class: 'btn btn-secondary btn-sm', href: `residente-pase-qr.html?codigo=${encodeURIComponent(r.codigo)}` }, 'Ver pase') : null)])));
    }
  } catch (err) {
    mostrarError(zonaAmenidades, err, cargar);
    zonaProximas.replaceChildren();
  }
}
cargar();
