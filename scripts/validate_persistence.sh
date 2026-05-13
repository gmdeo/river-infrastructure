#!/bin/bash
# Persistence flow validation script
# Tests the complete results and artifacts persistence flow

set -e

echo "=========================================="
echo "River Intelligence - Persistence Validation"
echo "=========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "1. Checking MinIO connection..."
if docker ps | grep -q river-minio; then
    echo -e "${GREEN}✓${NC} MinIO container is running"
else
    echo -e "${RED}✗${NC} MinIO container is not running"
    exit 1
fi

echo ""
echo "2. Initializing MinIO buckets..."
if python "${PROJECT_DIR}/scripts/init_minio_buckets.py"; then
    echo -e "${GREEN}✓${NC} MinIO buckets initialized"
else
    echo -e "${RED}✗${NC} Failed to initialize MinIO buckets"
    exit 1
fi

echo ""
echo "3. Running legacy persistence tests..."
cd "${PROJECT_DIR}/api-gateway"
if python -m pytest tests/test_analysis_results.py -v; then
    echo -e "${GREEN}✓${NC} Legacy tests passed"
else
    echo -e "${RED}✗${NC} Legacy tests failed"
    exit 1
fi

echo ""
echo "4. Running comprehensive end-to-end persistence tests..."
if python -m pytest tests/test_persistence_e2e.py -v; then
    echo -e "${GREEN}✓${NC} E2E persistence tests passed"
else
    echo -e "${RED}✗${NC} E2E persistence tests failed"
    exit 1
fi

cd ..

echo ""
echo "=========================================="
echo -e "${GREEN}Persistence Validation Complete!${NC}"
echo "=========================================="
echo ""
echo "Validated Components:"
echo "  • MinIO bucket creation and management"
echo "  • Database results and artifacts storage"
echo "  • API endpoint responses with artifact URLs"
echo "  • Complete end-to-end persistence flow"
echo ""
echo "Architecture Details: docs/PERSISTENCE_ARCHITECTURE.md"
echo ""