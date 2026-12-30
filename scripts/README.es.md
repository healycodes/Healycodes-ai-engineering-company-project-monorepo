# Carpeta `scripts`

Esta carpeta contiene **scripts auxiliares** del monorepo: automatizaciones de desarrollo, utilidades de mantenimiento, tareas repetitivas (setup, lint, migraciones, generación de datos, etc.) y tooling interno.

- **Propósito principal**: agrupar herramientas de soporte que no pertenecen a una app/agente/pipeline específico, pero facilitan el trabajo del equipo.
- **Recomendación**: documenta cada script (qué hace, parámetros, requisitos, ejemplos de uso) y procura que sean reproducibles (y seguros) en distintos entornos.

## `train_sales_forecast.py` — previsión de ingresos mensuales

Entrena un Random Forest con los ingresos de 2016–2023 y lo comprueba con 2024–2025. Guarda las métricas y los gráficos en `data/eval/` y las predicciones en `data/process/`. Resultados y decisiones: [`docs/sales-forecasting.md`](../docs/sales-forecasting.md).

```bash
uv sync
uv run python scripts/train_sales_forecast.py
```

Se ejecuta desde la raíz del repositorio. Necesita [uv](https://docs.astral.sh/uv/) y Python 3.12+.

## `evaluate_sales_forecast.py` — evaluación de la previsión

Comprueba la previsión con particiones ordenadas en el tiempo y una curva de aprendizaje, solo con 2016–2023. Informe (en inglés): [`data/eval/evaluation_report.md`](../data/eval/evaluation_report.md).

```bash
uv run python scripts/evaluate_sales_forecast.py
```
