#!/usr/bin/env bash
# 服务器端一键测试 + 构建 + 同步到 Web 根目录。
# 服务器相关配置放在同目录下的 deploy.env（不入库），模板见 deploy.env.example。
set -euo pipefail

SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[0]}")"
WEB_DIR="$(dirname "${SCRIPT_PATH}")"
DIST_DIR="${WEB_DIR}/dist"
ENV_FILE="${WEB_DIR}/deploy.env"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing ${ENV_FILE}. Copy deploy.env.example to deploy.env and fill it in." >&2
  exit 1
fi
# shellcheck source=/dev/null
source "${ENV_FILE}"

: "${TARGET_DIR:?TARGET_DIR is not set in deploy.env}"
: "${WEB_GROUP:?WEB_GROUP is not set in deploy.env}"
: "${SITE_DOMAIN:?SITE_DOMAIN is not set in deploy.env}"

# 安全护栏：下面会清空 TARGET_DIR，必须是 /var/www 之下的具体子目录。
case "${TARGET_DIR}" in
  /var/www/?*) ;;
  *) echo "Refusing to deploy: TARGET_DIR must be a subdirectory of /var/www (got '${TARGET_DIR}')." >&2; exit 1 ;;
esac

cd "${WEB_DIR}"

if [[ "${1:-}" != "--sync-only" ]]; then
  echo "[1/3] Running tests and building static site..."
  if [[ "${EUID}" -eq 0 && -n "${SUDO_USER:-}" ]]; then
    sudo -u "${SUDO_USER}" python3 -m unittest discover -s tests -v
    sudo -u "${SUDO_USER}" python3 "${WEB_DIR}/build.py"
  else
    python3 -m unittest discover -s tests -v
    python3 "${WEB_DIR}/build.py"
  fi
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "[2/3] Syncing to ${TARGET_DIR} (requires sudo)..."
  exec sudo bash "${SCRIPT_PATH}" --sync-only
fi

if [[ "${1:-}" == "--sync-only" || "${EUID}" -eq 0 ]]; then
  echo "[2/3] Syncing ${DIST_DIR} -> ${TARGET_DIR} with root:${WEB_GROUP} permissions..."
  install -d -o root -g "${WEB_GROUP}" -m 2750 "${TARGET_DIR}"
  find "${TARGET_DIR}" -mindepth 1 -delete
  cp -a "${DIST_DIR}/." "${TARGET_DIR}/"
  chown -R "root:${WEB_GROUP}" "${TARGET_DIR}"
  find "${TARGET_DIR}" -type d -exec chmod 2750 {} +
  find "${TARGET_DIR}" -type f -exec chmod 0640 {} +

  echo "[3/3] Verifying local HTTPS responses..."
  for path in / /en/ /robots.txt; do
    curl -sSk --resolve "${SITE_DOMAIN}:443:127.0.0.1" -o /dev/null \
      -w "GET ${path} -> HTTP %{http_code} (%{size_download} bytes)\n" "https://${SITE_DOMAIN}${path}"
  done
  echo "Deploy complete."
fi
