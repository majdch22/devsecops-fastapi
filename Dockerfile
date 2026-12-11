# Dockerfile v1 - premiere version "naive".
# Ecrite comme le ferait un developpeur sans revue de securite : elle sert de
# point de depart mesurable. Les scanners (Hadolint, Trivy config, Trivy image)
# relevent ses defauts dans docs/security/baseline/, et la version durcie
# corrige chacun d'eux.
FROM python:3.13

WORKDIR /app

COPY . .

RUN pip install -r requirements.txt

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
