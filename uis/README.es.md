# Carpeta `uis`

Esta carpeta contiene **todos los proyectos con interfaz de usuario** para el proyecto transversal de AI Engineering de la compañía — por ejemplo: un sitio web público, un frontend de panel de administración, una interfaz de ecommerce, portales para clientes, aplicaciones Streamlit/Gradio u otras herramientas sólo-frontend.

Los dos proyectos principales que se almacenan aquí son:

- **`website`** — la presencia web pública de la compañía.
- **`backoffice`** — la aplicación interna de administración. Es el lugar ideal para desarrollar múltiples soluciones dentro de un mismo proyecto: autenticación, gestión de personas, gestión de operaciones, comunicación interna y otras capacidades de back-office.

Organiza `uis/` por **distintas áreas de la compañía** — cada subcarpeta agrupa un ámbito diferente (por ejemplo, web pública frente a operaciones internas) e incluye su propia documentación técnica y funcional.

- **Propósito principal**: centralizar en un único lugar todas las aplicaciones frontend que dan soporte a los casos de uso de la compañía.
- **Recomendación**: documenta en este archivo (o en sub-READMEs) las aplicaciones que vayas añadiendo, su objetivo, tecnología usada y cómo ejecutarlas.

## Aplicaciones en este monorepo (Nexova Solutions)

| Carpeta | Estado | Objetivo | Tecnología | Docs |
| --- | --- | --- | --- | --- |
| `website/` | Existe | Web corporativa pública (inicio en `/`) construida con componentes React reutilizables | Next.js, React, TypeScript, Tailwind | [README](./website/README.md) |
| `backoffice/` | Existe | App interna de la empresa con layout propio (barra lateral), vista de entrada en `/`. Primera área: Selección de Talento, que muestra en pantalla la lógica de dominio del Milestone 2 | Next.js, React, TypeScript, Tailwind | [README](./backoffice/README.md) |
| `talent-pipeline-tracker/` | Existe | Herramienta de pipeline de candidatos para los consultores de Selección de Talento, sobre la API Talent Tracker de 4Geeks | Next.js, React, TypeScript, Tailwind | [README](./talent-pipeline-tracker/README.md) |

Las nuevas funcionalidades internas van en `backoffice/`. Los tipos y la lógica de dominio compartidos por estas apps están en [`packages/shared`](../packages/shared/README.md). No crees otra web pública ni una segunda app interna junto a estas.

> _These instructions are also available in [English](./README.md)._
