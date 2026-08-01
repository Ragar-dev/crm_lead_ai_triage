# Funcionalidades y guía de uso

Guía funcional del módulo, pensada para quien lo instala y lo usa desde la
interfaz (no para quien lee el código). El diseño completo, con las
decisiones de arquitectura y su justificación, está en
[`DESIGN.md`](DESIGN.md).

## ¿Qué problema resuelve?

Los leads que entran por formulario web, email o importación llegan sin
cualificar: texto libre, en cualquier idioma, sin sector ni indicación de
intención de compra. El comercial pierde tiempo leyéndolos uno a uno para
decidir cuáles merecen llamada. Este módulo pide a un modelo de lenguaje un
resumen, el idioma, el sector estimado, una señal de intención y una
propuesta de etiquetas y puntuación — siempre como sugerencia revisable.

## Funcionalidades

### 1. Configuración del proveedor de IA (*CRM > Configuración > AI Providers*)

Un registro `ai.provider` por compañía, compatible con cualquier API que
implemente `/v1/chat/completions` (OpenAI, Ollama, vLLM, LM Studio, Groq,
Together...). La clave de API solo es visible para *Ajustes Técnicos*
(`base.group_system`), ni siquiera un usuario con acceso al proveedor puede
leerla si no pertenece a ese grupo.

Incluye redacción opcional de datos personales (`anonymize_pii`), un umbral
de auto-aplicación del score (`auto_apply_score_threshold`, 0 = desactivado)
y retención configurable del log (`log_retention_days`, purgado por un cron
diario).

Requiere el grupo *Ventas / Administrador*.

### 2. Botón "Analyze with AI" en el lead

En la ficha de cualquier lead u oportunidad. Hace una llamada síncrona al
proveedor configurado para la compañía del lead — es una petición de red,
puede tardar unos segundos. El resultado aparece como una nueva sugerencia
en la pestaña **AI Triage** y en el botón inteligente *AI Suggestions*.

Si la llamada falla (timeout, error del proveedor, respuesta inválida), el
lead queda intacto, se ve un mensaje de error claro y el fallo queda
registrado en el log — nunca una traza en bruto.

Requiere el grupo *Ventas / Usuario*.

### 3. Revisión de sugerencias: aceptar o descartar

Cada sugerencia muestra resumen, idioma detectado, sector, intención (con
motivo), etiquetas propuestas y puntuación (`ai_score`, campo propio,
independiente del `probability` predictivo nativo de Odoo).

- **Aceptar**: aplica las etiquetas propuestas (contrastadas contra
  `crm.tag` existentes; el módulo nunca crea etiquetas nuevas) y el score al
  lead.
- **Descartar**: la sugerencia queda marcada como descartada, sin tocar el
  lead.

Reanalizar un lead no sustituye las sugerencias anteriores: se acumulan como
histórico.

### 4. Auto-aplicación del score por umbral

Si `auto_apply_score_threshold` está activo y la puntuación sugerida lo
supera, el `ai_score` se escribe en el lead sin esperar aceptación manual.
**Las etiquetas nunca se auto-aplican**, con umbral o sin él — es la
mitigación principal frente a inyección de prompt (ver `DESIGN.md` sección
4): lo peor que puede lograr un lead malicioso es inflar un número interno,
nunca disparar una automatización basada en etiquetas.

### 5. Log de peticiones (*CRM > Configuración > AI Request Logs*)

Una fila por cada llamada — éxito, respuesta inválida o error — con
proveedor, modelo, duración, tokens, coste estimado y número de intentos.
Vista de lista y pivote para ver gasto por mes y por modelo.

Requiere el grupo *Ventas / Administrador*.

## Permisos

| Grupo | Puede |
| --- | --- |
| Ventas / Usuario | Analizar leads, aceptar o descartar sugerencias |
| Ventas / Administrador | Además, configurar proveedores y ver el log de peticiones y coste |
| Ajustes Técnicos | Además, leer y editar la clave de API |

## Flujo de ejemplo

1. Un administrador configura un `ai.provider` para su compañía (URL, clave,
   modelo).
2. Un comercial abre un lead recién llegado y pulsa **Analyze with AI**.
3. Revisa la sugerencia: resumen, sector, intención, etiquetas y score.
4. Si le convence, pulsa **Aceptar**: las etiquetas y el score quedan en el
   lead. Si no, **Descartar**.
5. El administrador revisa periódicamente *AI Request Logs* para controlar
   el gasto y detectar fallos recurrentes de un proveedor.

## Limitaciones conocidas

Ver [`readme/ROADMAP.rst`](readme/ROADMAP.rst): de momento el disparo es
siempre manual (el procesado por lotes con cron llega en `18.0.1.1.0`), y no
se guarda el prompt ni la respuesta en bruto para depuración.
