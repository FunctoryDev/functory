#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
#  sync-caddyfile.sh
#  Compare la structure du Caddyfile local avec celui du serveur distant.
#  Si la structure diffère, met à jour le Caddyfile distant.
# =============================================================================

info() { echo -e "\033[1;34m[CADDY]\033[0m $*"; }
warn() { echo -e "\033[1;33m[CADDY]\033[0m $*"; }
ok()   { echo -e "\033[1;32m[CADDY]\033[0m $*"; }
err()  { echo -e "\033[1;31m[CADDY]\033[0m $*"; }

# =============================================================================
#  Configuration
# =============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_STAGING_CADDYFILE="${SCRIPT_DIR}/Caddyfile.staging"
LOCAL_PROD_CADDYFILE="${SCRIPT_DIR}/Caddyfile.prod"

STAGING_HOST="ubuntu@51.77.137.50"
STAGING_CADDYFILE_PATH="/home/ubuntu/caddy/Caddyfile"

PROD_HOST="ubuntu@51.178.86.233"
PROD_CADDYFILE_PATH="/home/ubuntu/caddy/Caddyfile"

# =============================================================================
#  Fonctions
# =============================================================================

# Extrait la "structure" d'un Caddyfile en normalisant les noms de containers
# Les timestamps (ex: fastapi-app-20251211074750) sont remplacés par des placeholders
normalize_caddyfile_structure() {
    local content="$1"
    echo "$content" | \
        # Remplacer les noms de containers timestampés par des placeholders
        sed -E 's/fastapi-app-[0-9]+/fastapi-app-TIMESTAMP/g' | \
        sed -E 's/functory-frontend-ssr-[0-9]+/functory-frontend-ssr-TIMESTAMP/g' | \
        # Supprimer les lignes vides et les commentaires seuls
        grep -v '^\s*$' | \
        grep -v '^\s*#.*$' | \
        # Normaliser les espaces
        sed 's/[[:space:]]\+/ /g' | \
        sed 's/^ //g' | sed 's/ $//g' | \
        # Trier pour comparaison (les blocks peuvent bouger)
        sort
}

# Compare deux structures et retourne 0 si identiques, 1 sinon
compare_structures() {
    local struct1="$1"
    local struct2="$2"

    if [[ "$struct1" == "$struct2" ]]; then
        return 0
    else
        return 1
    fi
}

# Récupère le Caddyfile distant
fetch_remote_caddyfile() {
    local host="$1"
    local path="$2"
    ssh -o ConnectTimeout=10 "$host" "cat $path 2>/dev/null" || echo ""
}

# Met à jour le Caddyfile distant en préservant les noms de containers actuels
update_remote_caddyfile() {
    local host="$1"
    local remote_path="$2"
    local local_template="$3"

    # Récupérer les noms de containers actuels du serveur distant
    local remote_content
    remote_content=$(fetch_remote_caddyfile "$host" "$remote_path")

    # Extraire les noms de containers actuels
    local current_fastapi
    current_fastapi=$(echo "$remote_content" | grep -oE 'fastapi-app-[0-9]+' | head -1 || echo "fastapi-app-INITIAL")

    local current_ssr
    current_ssr=$(echo "$remote_content" | grep -oE 'functory-frontend-ssr-[0-9]+' | head -1 || echo "functory-frontend-ssr-INITIAL")

    info "Containers actuels: FastAPI=$current_fastapi, SSR=$current_ssr"

    # Lire le template local et remplacer les placeholders
    local new_content
    new_content=$(cat "$local_template" | \
        sed "s/fastapi-app-TIMESTAMP/$current_fastapi/g" | \
        sed "s/functory-frontend-ssr-TIMESTAMP/$current_ssr/g")

    # Backup et mise à jour sur le serveur distant
    info "Backup du Caddyfile distant..."
    ssh "$host" "cp $remote_path ${remote_path}.bak.\$(date +%Y%m%d%H%M%S)"

    info "Upload du nouveau Caddyfile..."
    echo "$new_content" | ssh "$host" "cat > $remote_path"

    # Reload Caddy
    info "Reload de Caddy..."
    ssh "$host" "docker exec caddy sh -c 'caddy reload --config /etc/caddy/Caddyfile' 2>/dev/null || \
                 docker exec caddy sh -c 'caddy reload --config /tmp/Caddyfile' 2>/dev/null || \
                 docker cp $remote_path caddy:/tmp/Caddyfile && docker exec caddy caddy reload --config /tmp/Caddyfile"

    ok "Caddyfile mis à jour et Caddy rechargé sur $host"
}

# =============================================================================
#  Main
# =============================================================================
main() {
    local env="${1:-}"
    local force="${2:-}"

    if [[ -z "$env" ]]; then
        echo "Usage: $0 <staging|prod|both> [--force]"
        echo ""
        echo "Options:"
        echo "  staging   - Synchronise le Caddyfile de staging"
        echo "  prod      - Synchronise le Caddyfile de production"
        echo "  both      - Synchronise les deux"
        echo "  --force   - Force la mise à jour même si les structures sont identiques"
        exit 1
    fi

    local force_update=0
    if [[ "$force" == "--force" ]]; then
        force_update=1
    fi

    # Staging
    if [[ "$env" == "staging" || "$env" == "both" ]]; then
        info "=== Vérification STAGING ==="

        if [[ ! -f "$LOCAL_STAGING_CADDYFILE" ]]; then
            err "Template local introuvable: $LOCAL_STAGING_CADDYFILE"
            err "Créez-le d'abord avec la structure souhaitée."
            exit 1
        fi

        local_content=$(cat "$LOCAL_STAGING_CADDYFILE")
        remote_content=$(fetch_remote_caddyfile "$STAGING_HOST" "$STAGING_CADDYFILE_PATH")

        if [[ -z "$remote_content" ]]; then
            warn "Impossible de récupérer le Caddyfile distant de staging"
        else
            local_struct=$(normalize_caddyfile_structure "$local_content")
            remote_struct=$(normalize_caddyfile_structure "$remote_content")

            if compare_structures "$local_struct" "$remote_struct"; then
                ok "Structure STAGING identique - pas de mise à jour nécessaire"
                if [[ "$force_update" == "1" ]]; then
                    warn "Mode --force: mise à jour forcée"
                    update_remote_caddyfile "$STAGING_HOST" "$STAGING_CADDYFILE_PATH" "$LOCAL_STAGING_CADDYFILE"
                fi
            else
                warn "Structure STAGING différente - mise à jour en cours..."
                echo ""
                echo "Différences détectées:"
                diff <(echo "$local_struct") <(echo "$remote_struct") || true
                echo ""
                update_remote_caddyfile "$STAGING_HOST" "$STAGING_CADDYFILE_PATH" "$LOCAL_STAGING_CADDYFILE"
            fi
        fi
    fi

    # Production
    if [[ "$env" == "prod" || "$env" == "both" ]]; then
        info "=== Vérification PRODUCTION ==="

        if [[ ! -f "$LOCAL_PROD_CADDYFILE" ]]; then
            err "Template local introuvable: $LOCAL_PROD_CADDYFILE"
            err "Créez-le d'abord avec la structure souhaitée."
            exit 1
        fi

        local_content=$(cat "$LOCAL_PROD_CADDYFILE")
        remote_content=$(fetch_remote_caddyfile "$PROD_HOST" "$PROD_CADDYFILE_PATH")

        if [[ -z "$remote_content" ]]; then
            warn "Impossible de récupérer le Caddyfile distant de production"
        else
            local_struct=$(normalize_caddyfile_structure "$local_content")
            remote_struct=$(normalize_caddyfile_structure "$remote_content")

            if compare_structures "$local_struct" "$remote_struct"; then
                ok "Structure PRODUCTION identique - pas de mise à jour nécessaire"
                if [[ "$force_update" == "1" ]]; then
                    warn "Mode --force: mise à jour forcée"
                    update_remote_caddyfile "$PROD_HOST" "$PROD_CADDYFILE_PATH" "$LOCAL_PROD_CADDYFILE"
                fi
            else
                warn "Structure PRODUCTION différente - mise à jour en cours..."
                echo ""
                echo "Différences détectées:"
                diff <(echo "$local_struct") <(echo "$remote_struct") || true
                echo ""
                update_remote_caddyfile "$PROD_HOST" "$PROD_CADDYFILE_PATH" "$LOCAL_PROD_CADDYFILE"
            fi
        fi
    fi

    ok "Synchronisation terminée"
}

main "$@"
