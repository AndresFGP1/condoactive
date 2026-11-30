import { api } from '../api.js';
import { INICIO } from '../layout.js';
import { $, limpiarErrores, marcarErrores, mostrarMensaje, ocultarMensaje, enviando } from '../ui.js';

const form = $('#form-login');
const mensaje = $('#login-msg');

// Si ya hay una sesión activa, se redirige al inicio del rol.
const sesion = await api.get('/auth/sesion').catch(() => ({ autenticado: false }));
if (sesion.autenticado) location.replace(INICIO[sesion.usuario.rol]);

if (new URLSearchParams(location.search).get('sesion') === 'expirada') {
  mostrarMensaje(mensaje, 'Tu sesión expiró o no está iniciada. Ingresa de nuevo para continuar.', 'ok');
}

document.querySelectorAll('[data-demo]').forEach((boton) =>
  boton.addEventListener('click', () => {
    const [correo, clave] = boton.dataset.demo.split('|');
    form.elements.correo.value = correo;
    form.elements.password.value = clave;
    $('#btn-login').focus();
  })
);

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  limpiarErrores(form);
  ocultarMensaje(mensaje);
  const faltan = {};
  if (!form.elements.correo.value.trim()) faltan.correo = 'Escribe tu correo electrónico.';
  if (!form.elements.password.value) faltan.password = 'Escribe tu contraseña.';
  if (marcarErrores(form, faltan)) return;
  try {
    const { usuario, csrf } = await enviando($('#btn-login'), () =>
      api.post('/auth/login', { correo: form.elements.correo.value.trim(), password: form.elements.password.value })
    );
    api.fijarCsrf(csrf);
    location.replace(INICIO[usuario.rol]);
  } catch (err) {
    mostrarMensaje(mensaje, err.mensaje || err.message);
    if (err.campos) marcarErrores(form, err.campos);
  }
});
