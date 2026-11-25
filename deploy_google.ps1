# Script para desplegar en Google Cloud App Engine
# Requiere: gcloud instalado y autenticado

$ErrorActionPreference = "Stop"

Write-Host "Creando proyecto de despliegue para Google Cloud..."

$PROJECT_ID = "lungafit"

gcloud config set project $PROJECT_ID

gcloud app deploy --quiet

Write-Host "Despliegue completado."
Write-Host "URL: https://$PROJECT_ID.uc.r.appspot.com"
