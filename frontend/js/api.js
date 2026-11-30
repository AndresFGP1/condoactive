/* Cliente del API REST. Todas las vistas consultan el backend a través de este módulo. */
let csrf = null;

export class ApiError extends Error {
  constructor(status, codigo, mensaje, campos) {
    super(mensaje);
    this.mensaje = mensaje;
    this.status = status;
    this.codigo = codigo;
    this.campos = campos || null;
  }
}

async function solicitar(metodo, ruta, cuerpo) {
  const cabeceras = { Accept: 'application/json' };
  if (cuerpo !== undefined) cabeceras['Content-Type'] = 'application/json';
  if (metodo !== 'GET' && csrf) cabeceras['X-CSRF-Token'] = csrf;
  let respuesta;
  try {
    respuesta = await fetch('/api' + ruta, {
      method: metodo,
      headers: cabeceras,
      body: cuerpo !== undefined ? JSON.stringify(cuerpo) : undefined,
      credentials: 'same-origin',
    });
  } catch {
    throw new ApiError(0, 'red', 'No se pudo conectar con el servidor. Verifica que el API esté en ejecución.');
  }
  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    const e = (datos && datos.error) || {};
    throw new ApiError(respuesta.status, e.codigo || 'error', e.mensaje || 'Ocurrió un error inesperado.', e.campos);
  }
  return datos;
}

export const api = {
  get: (ruta) => solicitar('GET', ruta),
  post: (ruta, cuerpo = {}) => solicitar('POST', ruta, cuerpo),
  put: (ruta, cuerpo = {}) => solicitar('PUT', ruta, cuerpo),
  patch: (ruta, cuerpo = {}) => solicitar('PATCH', ruta, cuerpo),
  del: (ruta) => solicitar('DELETE', ruta),
  fijarCsrf(token) {
    csrf = token;
  },
};
