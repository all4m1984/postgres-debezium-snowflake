#!/bin/bash
set -e

CONNECT_URL="${CONNECT_URL:-http://localhost:8083}"
MAX_RETRIES=30
RETRY_INTERVAL=5

DEBEZIUM_CONNECTOR_NAME="pharmacy-demo-pg-source"
SNOWFLAKE_CONNECTOR_NAME="pharmacy-demo-snowflake-sink"

echo "============================================"
echo " Pharmacy CDC Demo - Kafka Connect Setup"
echo "============================================"
echo ""

echo "[1/4] Waiting for Kafka Connect to be ready..."
for i in $(seq 1 $MAX_RETRIES); do
  if curl -s -o /dev/null -w "%{http_code}" "$CONNECT_URL/" | grep -q "200"; then
    echo "  Kafka Connect is ready!"
    break
  fi
  if [ "$i" -eq "$MAX_RETRIES" ]; then
    echo "  ERROR: Kafka Connect not ready after $((MAX_RETRIES * RETRY_INTERVAL))s. Exiting."
    exit 1
  fi
  echo "  Attempt $i/$MAX_RETRIES - waiting ${RETRY_INTERVAL}s..."
  sleep $RETRY_INTERVAL
done

echo ""
echo "[2/4] Listing installed connector plugins..."
curl -s "$CONNECT_URL/connector-plugins" | python3 -m json.tool 2>/dev/null || \
  curl -s "$CONNECT_URL/connector-plugins"
echo ""

echo "[3/4] Registering Debezium PostgreSQL Source Connector..."
RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
  -H "Content-Type: application/json" \
  --data @debezium_connector.json \
  "$CONNECT_URL/connectors")

if [ "$RESPONSE" = "201" ] || [ "$RESPONSE" = "200" ]; then
  echo "  Debezium connector registered successfully! (HTTP $RESPONSE)"
elif [ "$RESPONSE" = "409" ]; then
  echo "  Debezium connector already exists. Updating..."
  curl -s -X PUT \
    -H "Content-Type: application/json" \
    --data "$(cat debezium_connector.json | python3 -c 'import sys,json; d=json.load(sys.stdin); print(json.dumps(d["config"]))')" \
    "$CONNECT_URL/connectors/$DEBEZIUM_CONNECTOR_NAME/config" > /dev/null
  echo "  Updated!"
else
  echo "  WARNING: Unexpected response (HTTP $RESPONSE)"
  curl -s -X POST \
    -H "Content-Type: application/json" \
    --data @debezium_connector.json \
    "$CONNECT_URL/connectors"
  echo ""
fi

echo ""
echo "[4/4] Registering Snowflake Sink Connector..."
echo "  NOTE: You must edit snowflake_sink_connector.json with your Snowflake credentials first!"
echo "  Required fields to update:"
echo "    - snowflake.url.name"
echo "    - snowflake.user.name"
echo "    - snowflake.private.key"
echo ""
read -p "  Have you updated snowflake_sink_connector.json? (y/n): " CONFIRM
if [ "$CONFIRM" = "y" ] || [ "$CONFIRM" = "Y" ]; then
  RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
    -H "Content-Type: application/json" \
    --data @snowflake_sink_connector.json \
    "$CONNECT_URL/connectors")
  if [ "$RESPONSE" = "201" ] || [ "$RESPONSE" = "200" ]; then
    echo "  Snowflake connector registered successfully! (HTTP $RESPONSE)"
  elif [ "$RESPONSE" = "409" ]; then
    echo "  Snowflake connector already exists. Updating..."
    curl -s -X PUT \
      -H "Content-Type: application/json" \
      --data "$(cat snowflake_sink_connector.json | python3 -c 'import sys,json; d=json.load(sys.stdin); print(json.dumps(d["config"]))')" \
      "$CONNECT_URL/connectors/$SNOWFLAKE_CONNECTOR_NAME/config" > /dev/null
    echo "  Updated!"
  else
    echo "  WARNING: Unexpected response (HTTP $RESPONSE)"
    curl -s -X POST \
      -H "Content-Type: application/json" \
      --data @snowflake_sink_connector.json \
      "$CONNECT_URL/connectors"
    echo ""
  fi
else
  echo "  Skipping Snowflake connector. Run this script again after updating the config."
fi

echo ""
echo "============================================"
echo " Connector Status"
echo "============================================"
echo ""
curl -s "$CONNECT_URL/connectors?expand=status" | python3 -m json.tool 2>/dev/null || \
  curl -s "$CONNECT_URL/connectors?expand=status"
echo ""
echo ""
echo "Kafka UI is available at: http://localhost:8080"
echo "Kafka Connect REST API: http://localhost:8083"
echo ""
echo "Useful commands:"
echo "  curl http://localhost:8083/connectors                                       # List connectors"
echo "  curl http://localhost:8083/connectors/$DEBEZIUM_CONNECTOR_NAME/status       # Debezium status"
echo "  curl http://localhost:8083/connectors/$SNOWFLAKE_CONNECTOR_NAME/status      # Snowflake status"
echo ""
