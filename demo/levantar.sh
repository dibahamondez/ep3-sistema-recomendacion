#!/usr/bin/env bash
# Levanta la demo completa sin AWS: modelo real, reco-service, rank-service, business-api,
# report-worker, RabbitMQ y dashboard. Lo usa GitHub Codespaces al crear/iniciar el entorno.
set -euo pipefail
cd "$(dirname "$0")/.."

# En Codespaces, Docker (docker-in-docker) puede tardar unos segundos en estar disponible al iniciar.
if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: este entorno no tiene Docker. Abre el repo con 'Code -> Codespaces -> Create codespace on main'."
  exit 1
fi
echo "==> Esperando a que Docker esté disponible"
for i in $(seq 1 60); do
  if docker info >/dev/null 2>&1; then echo "    Docker listo"; break; fi
  if [ "$i" -eq 60 ]; then
    echo "ERROR: Docker no responde. Prueba: sudo service docker start   (o reinicia el Codespace) y vuelve a correr este script."
    exit 1
  fi
  printf "    ... (%ss)\n" "$((i * 2))"
  sleep 2
done

if [ ! -f build/model/model.npz ]; then
  echo "==> Preparando datos de la demo (modelo, catálogo y analítica)"
  mkdir -p build
  cat demo/datos/datos-demo.tar.gz.part-* | tar -xzf - -C build
fi

echo "==> Construyendo y levantando los servicios (la primera vez tarda 3-5 minutos)"
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build

echo "==> Esperando a que los servicios respondan"
for url in http://localhost:8081/health http://localhost:8080/health http://localhost:8082/health http://localhost:8501/_stcore/health; do
  for _ in $(seq 1 90); do
    if curl -fsS "$url" >/dev/null 2>&1; then echo "    OK  $url"; break; fi
    sleep 2
  done
done

cat <<'MSG'

======================================================================
 Demo lista
   Dashboard ............ puerto 8501
   API empresarial ...... puerto 8082  (Swagger en /docs)
   reco-service ......... puerto 8080  (header X-Api-Key: local-dev-key)
   RabbitMQ ............. puerto 15672 (guest / guest)
 En Codespaces: pestaña "PORTS" (Puertos) -> abrir el puerto 8501.
 Prueba automática:    python3 demo/smoke.py
======================================================================
MSG
