# Carpeta `scripts`

Esta carpeta contiene **scripts auxiliares** del monorepo: automatizaciones de desarrollo, utilidades de mantenimiento, tareas repetitivas (setup, lint, migraciones, generación de datos, etc.) y tooling interno.

- **Propósito principal**: agrupar herramientas de soporte que no pertenecen a una app/agente/pipeline específico, pero facilitan el trabajo del equipo.
- **Recomendación**: documenta cada script (qué hace, parámetros, requisitos, ejemplos de uso) y procura que sean reproducibles (y seguros) en distintos entornos.

## `nightly_export.py` — tarea nocturna

Guarda la telemetría del día anterior en `data/raw/` y ejecuta el pipeline de datos. Cómo ejecutarla, su horario y su tabla de control: [`services/job_runner`](../services/job_runner/README.md) (en inglés).
