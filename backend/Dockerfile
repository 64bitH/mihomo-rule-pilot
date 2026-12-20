FROM python:3.12-alpine

RUN apk add --no-cache curl && pip install --no-cache-dir pyyaml

WORKDIR /app
COPY mihomo_rule_api.py /app/mihomo_rule_api.py

ENV MRP_CONFIG=/etc/mihomo-rule-pilot/config.yaml
EXPOSE 9091

CMD ["python3", "/app/mihomo_rule_api.py"]
