#!/bin/bash
# Script de développement local - Isoko Hub

set -e

# Couleurs pour output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

# Vérifier si dans l'environnement virtuel
check_venv() {
    if [[ -z "$VIRTUAL_ENV" ]]; then
        print_warning "Pas d'environnement virtuel activé"
        print_warning "Activez-le avec: source venv/bin/activate"
        return 1
    fi
    return 0
}

# Installer les dépendances dev
install_dev() {
    print_success "Installation des dépendances de développement..."
    pip install -r requirements-dev.txt
    print_success "Dépendances installées"
}

# Linter le code
lint() {
    print_success "Linter avec Ruff..."
    ruff check .
    print_success "Check formatting avec Ruff..."
    ruff format --check .
    print_success "Linting OK"
}

# Formatter le code
format() {
    print_success "Formatage du code avec Ruff..."
    ruff format .
    print_success "Code formaté"
}

# Type checking
typecheck() {
    print_success "Type checking avec mypy..."
    mypy . || true
    print_success "Type checking terminé"
}

# Tests unitaires
test_unit() {
    print_success "Tests unitaires..."
    pytest -m "not slow" -v
    print_success "Tests unitaires OK"
}

# Tests d'intégration
test_integration() {
    print_success "Tests d'intégration..."
    pytest -m "integration" -v
    print_success "Tests d'intégration OK"
}

# Tous les tests
test_all() {
    print_success "Tous les tests avec coverage..."
    pytest --cov=. --cov-report=html --cov-report=term
    print_success "Tests terminés. Rapport coverage: htmlcov/index.html"
}

# Tests rapides (CI)
test_ci() {
    print_success "Tests CI (rapides)..."
    pytest -x -v --tb=short
}

# Migration check
migrate_check() {
    print_success "Vérification des migrations..."
    python manage.py makemigrations --check --dry-run
    print_success "Aucune migration manquante"
}

# Security audit
security_audit() {
    print_success "Audit de sécurité..."
    pip-audit -r requirements.txt
    print_success "Audit terminé"
}

# Frontend lint
frontend_lint() {
    cd frontend
    print_success "Linting frontend..."
    npm run lint
    print_success "Frontend lint OK"
    cd ..
}

# Frontend build
frontend_build() {
    cd frontend
    print_success "Build frontend..."
    npm run build
    print_success "Frontend build OK"
    cd ..
}

# Full CI check (tout)
ci_check() {
    print_success "=== Full CI Check ==="
    lint
    typecheck
    test_ci
    migrate_check
    security_audit
    frontend_lint
    print_success "=== CI Check OK ==="
}

# Help
show_help() {
    echo "Usage: ./scripts/dev.sh <command>"
    echo ""
    echo "Commands:"
    echo "  install-dev    Installer les dépendances de développement"
    echo "  lint           Linter le code (ruff check + format check)"
    echo "  format         Formatter le code (ruff format)"
    echo "  typecheck      Type checking (mypy)"
    echo "  test-unit      Tests unitaires uniquement"
    echo "  test-integration Tests d'intégration uniquement"
    echo "  test-all       Tous les tests avec coverage"
    echo "  test-ci        Tests rapides (CI)"
    echo "  migrate-check  Vérifier les migrations manquantes"
    echo "  security       Audit de sécurité (pip-audit)"
    echo "  frontend-lint  Linter le frontend"
    echo "  frontend-build Build le frontend"
    echo "  ci-check       Full CI check (lint + test + security)"
    echo "  help           Afficher cette aide"
}

# Main
case "${1:-help}" in
    install-dev)
        check_venv || exit 1
        install_dev
        ;;
    lint)
        check_venv || exit 1
        lint
        ;;
    format)
        check_venv || exit 1
        format
        ;;
    typecheck)
        check_venv || exit 1
        typecheck
        ;;
    test-unit)
        check_venv || exit 1
        test_unit
        ;;
    test-integration)
        check_venv || exit 1
        test_integration
        ;;
    test-all)
        check_venv || exit 1
        test_all
        ;;
    test-ci)
        check_venv || exit 1
        test_ci
        ;;
    migrate-check)
        check_venv || exit 1
        migrate_check
        ;;
    security)
        check_venv || exit 1
        security_audit
        ;;
    frontend-lint)
        frontend_lint
        ;;
    frontend-build)
        frontend_build
        ;;
    ci-check)
        check_venv || exit 1
        ci_check
        ;;
    help)
        show_help
        ;;
    *)
        print_error "Commande inconnue: $1"
        show_help
        exit 1
        ;;
esac
