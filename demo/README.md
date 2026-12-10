# Demo del sistema de recomendación (sin AWS)

Esta demo levanta **todo el sistema** en un solo entorno, con el **mismo modelo ALS** que se desplegó
en el endpoint de Amazon SageMaker en la EP3, cargado dentro de rank-service (`MODEL_BACKEND=local`):

`widget → reco-service → rank-service (modelo ALS + reglas de negocio)`
`business-api → RabbitMQ → report-worker` · `dashboard (Streamlit) → business-api`

## Opción 1: un clic en GitHub Codespaces

1. En la página del repositorio, presiona **Open in GitHub Codespaces** (o *Code → Codespaces → Create codespace*).
2. Espera a que termine `demo/levantar.sh` en la terminal (la primera vez, 3 a 5 minutos).
3. El **dashboard** se abre solo en el puerto 8501. Si no, ve a la pestaña **PORTS / Puertos** y abre el 8501.
4. Para la API empresarial, abre el puerto **8082** y agrega `/docs` a la dirección (Swagger).
5. En la terminal, `python3 demo/smoke.py` recorre todos los casos y muestra `OK` en cada uno.

Al terminar, detén el Codespace (*Code → Codespaces → Stop*) para no gastar horas del plan gratuito.

## Opción 2: Docker en un computador propio

Con Docker Desktop instalado: `bash demo/levantar.sh` y abrir http://localhost:8501.

## Guion corto para la demo en vivo

| Paso | Dónde | Qué mostrar |
|---|---|---|
| 1 | Dashboard → *KPIs del negocio* | Embudo vista → carrito → compra y % de visitantes nuevos (cold start) |
| 2 | Dashboard → *Recomendaciones en vivo* | Usuario `257597`: estrategia `als` y la columna **¿Por qué se recomienda?** |
| 3 | Dashboard → *Recomendaciones en vivo* | Usuario inexistente (p. ej. `999999999`): estrategia `popular` (cold start) |
| 4 | Dashboard → *Promociones sugeridas* | Acción prescriptiva (`destacar` / `promocionar_descuento`) con su motivo |
| 5 | Dashboard → *Reportes* | Encolar un reporte: pasa por RabbitMQ y report-worker hasta `done` y se descarga |
| 6 | Swagger (puerto 8082, `/docs`) | Contrato OpenAPI de la API empresarial; probar `POST /v1/recommendations/predict` |
| 7 | Terminal | `python3 demo/smoke.py`: todos los casos en `OK` |

## Datos de la demo

`demo/datos/` contiene, comprimidos y divididos en partes, el artefacto del modelo, el catálogo, los
populares y los agregados analíticos, generados desde el dataset RetailRocket (Kaggle, licencia
CC BY-NC-SA 4.0) con los scripts de `ml/`. Para reducir el tamaño, el modelo de la demo guarda los
factores en float16 y conserva los productos con señal colaborativa y los usuarios más activos; los demás
usuarios se atienden por similitud de productos o popularidad, igual que en el diseño.
