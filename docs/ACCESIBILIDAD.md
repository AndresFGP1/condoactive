# Accesibilidad

El criterio se evalúa con [WAVE](https://wave.webaim.org/): la nota parte de 5 y baja 0,3 por error y 0,1 por advertencia.

## Prácticas aplicadas

| Categoría WAVE | Qué se hizo |
|---|---|
| **Errores de contraste** | Todo el texto cumple 4,5:1 (3:1 en texto grande). Paleta documentada en `css/styles.css`. |
| **Texto alternativo** | Cada `<img>` tiene `alt` descriptivo; los íconos decorativos usan `aria-hidden`. |
| **Etiquetas de formulario** | Cada campo tiene `<label for>`; los grupos de opciones usan `<fieldset>` y `<legend>`. |
| **Enlaces y botones vacíos** | Los botones solo con ícono tienen `aria-label`. |
| **Estructura** | `lang="es"`, un `<h1>` por página, jerarquía de encabezados, `<header>`, `<nav>`, `<main>`, `<aside>` y enlace «Saltar al contenido». |
| **Tablas** | `<caption>`, `scope` en los encabezados y versión apilada en móvil. |
| **Ventanas** | Elemento nativo `<dialog>`: el foco queda atrapado, `Esc` cierra y el foco regresa al botón de origen. |
| **Estados y errores** | Regiones `aria-live`, mensajes de error con `role="alert"`, `aria-invalid` y `aria-describedby` en cada campo con error. |
| **Color y estado** | El estado nunca depende solo del color (texto y símbolo ✓ ! ✕). |
| **Teclado y táctil** | Foco visible de 3 px; objetivos de al menos 44 px en móvil; `prefers-reduced-motion`. |

## Cómo medir con WAVE

> Las pantallas de usuario requieren iniciar sesión, y la página web de WAVE no puede entrar a páginas protegidas.
> Usa la **extensión de WAVE** (Chrome, Edge o Firefox) con la aplicación abierta en `http://localhost:5000`.

1. Instala la extensión *WAVE Evaluation Tool*.
2. Inicia el servidor (`python run.py`) e ingresa con una cuenta de prueba.
3. Abre cada página y pulsa el icono de WAVE. Anota **Errors**, **Contrast Errors** y **Alerts**.
4. Repite con las ventanas abiertas (por ejemplo, «Nueva amenidad») y en vista móvil.
5. Corrige lo que aparezca y vuelve a medir.

La página de ingreso (`index.html`) sí se puede evaluar en la página web de WAVE si se publica el sitio.

## Auditoría automática incluida

`python tools/audit_a11y.py` revisa las 12 páginas (y las ventanas de formularios) en escritorio y móvil: texto alternativo, etiquetas, enlaces y botones vacíos, encabezados, identificadores duplicados, referencias ARIA, tablas, **contraste calculado** y tamaño de objetivos táctiles.
Es una aproximación a WAVE, **no lo reemplaza**: WAVE puede señalar alertas adicionales (por ejemplo, «Posible encabezado» en textos destacados) que se resuelven con facilidad una vez medidas.

Resultado de la última ejecución: **0 errores** en 28 vistas.
