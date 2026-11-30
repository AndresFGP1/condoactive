/* Guardia de sesión y comportamiento común del menú y el encabezado. */
import { api } from './api.js';
import { $ } from './ui.js';

export const INICIO = {
  residente: 'residente-catalogo.html',
  instructor: 'instructor-clases.html',
  administrador: 'admin-panel.html',
};
const ETIQUETA = { residente: 'Residente', instructor: 'Instructor', administrador: 'Administrador' };

/** Verifica la sesión en el servidor y los permisos del rol. Redirige si no corresponde. */
export async function iniciarPagina(rolesPermitidos) {
  let datos;
  try {
    datos = await api.get('/auth/me');
  } catch (e) {
    if (e.status === 401) {
      location.replace('index.html?sesion=expirada');
      return new Promise(() => {});
    }
    throw e;
  }
  const { usuario, csrf } = datos;
  api.fijarCsrf(csrf);
  if (rolesPermitidos && !rolesPermitidos.includes(usuario.rol)) {
    location.replace(INICIO[usuario.rol]);
    return new Promise(() => {});
  }
  const iniciales = usuario.nombre.split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase();
  document.querySelectorAll('[data-usuario-nombre]').forEach((n) => (n.textContent = usuario.nombre));
  document.querySelectorAll('[data-usuario-rol]').forEach((n) => (n.textContent = usuario.unidad ? `${usuario.unidad} · ${ETIQUETA[usuario.rol]}` : ETIQUETA[usuario.rol]));
  document.querySelectorAll('[data-usuario-iniciales]').forEach((n) => (n.textContent = iniciales));
  document.querySelectorAll('[data-cerrar-sesion]').forEach((enlace) =>
    enlace.addEventListener('click', async (e) => {
      e.preventDefault();
      try {
        await api.post('/auth/logout');
      } finally {
        location.replace('index.html');
      }
    })
  );
  return usuario;
}
