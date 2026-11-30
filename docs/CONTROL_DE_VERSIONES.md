# Control de versiones

## Estrategia de ramas

El repositorio sigue un flujo simplificado de **Git Flow**:

| Rama | Propósito |
|---|---|
| `main` | Versión estable y entregable. Solo recibe fusiones desde `develop` y se marca con etiquetas (`v1.0.0`). |
| `develop` | Integración: aquí se unen las funcionalidades terminadas. |
| `feature/backend-api` | API REST, base de datos, sesiones y pruebas. |
| `feature/frontend-integracion` | Hoja de estilos, cliente del API y vistas del residente. |
| `feature/panel-admin` | Vistas del instructor y del administrador (CRUD). |
| `feature/accesibilidad` | Correcciones de accesibilidad, herramientas de prueba y documentación. |

```
main        ●────────────────────────────────────────●  v1.0.0
             \                                      /
develop       ●──────●────────●───────●───────●────●
                      \      / \     / \     /
feature/backend-api    ●──●──●   \   /   \   /
feature/frontend-...             ●─●     \ /
feature/panel-admin                       ●
feature/accesibilidad                         ●
```

## Convención de commits

`tipo(ámbito): descripción en imperativo`

| Tipo | Uso |
|---|---|
| `feat` | Nueva funcionalidad |
| `fix` | Corrección de un error |
| `docs` | Documentación |
| `test` | Pruebas |
| `refactor` | Cambio interno sin alterar el comportamiento |
| `chore` | Tareas de mantenimiento |

Ejemplo: `feat(reservas): validar aforo por hora al crear una reserva`.

## Flujo de trabajo diario

```bash
git checkout develop && git pull                 # 1. partir de develop actualizado
git checkout -b feature/nombre-corto             # 2. crear la rama de la tarea
# ... trabajar ...
git add -p && git commit -m "feat(x): ..."       # 3. commits pequeños y descriptivos
git push -u origin feature/nombre-corto          # 4. subir la rama
# 5. abrir un Pull Request hacia develop en GitHub, revisarlo y fusionarlo
git checkout develop && git pull                 # 6. actualizar develop
```

Para publicar una versión: Pull Request de `develop` a `main` y luego

```bash
git checkout main && git pull
git tag -a v1.0.0 -m "Entrega final" && git push origin v1.0.0
```

## Publicar este repositorio en GitHub por primera vez

```bash
# En GitHub: crear un repositorio PÚBLICO vacío llamado condoactive (sin README)
git remote add origin https://github.com/[usuario]/condoactive.git
git push -u origin --all        # sube main, develop y todas las ramas feature
git push origin --tags
```

## Cómo explicarlo en la sustentación

- Mostrar el grafo de ramas: `git log --graph --oneline --all --decorate` o la pestaña *Insights → Network* en GitHub.
- Mostrar un Pull Request y la fusión de una rama `feature/*` en `develop`.
- Mostrar que `main` contiene solo versiones estables y que cada funcionalidad tiene su historial.
