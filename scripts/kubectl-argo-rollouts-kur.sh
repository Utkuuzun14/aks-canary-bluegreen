#!/usr/bin/env bash
# kubectl argo rollouts eklentisini ~/bin altına kurar (Linux / Azure Cloud Shell / macOS).
set -euo pipefail
VERSION="v1.10.2"
OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
ARCH="$(uname -m)"; [[ "$ARCH" == "x86_64" ]] && ARCH="amd64"; [[ "$ARCH" == "aarch64" ]] && ARCH="arm64"

mkdir -p "$HOME/bin"
curl -fsSL -o "$HOME/bin/kubectl-argo-rollouts" \
  "https://github.com/argoproj/argo-rollouts/releases/download/${VERSION}/kubectl-argo-rollouts-${OS}-${ARCH}"
chmod +x "$HOME/bin/kubectl-argo-rollouts"
# .bashrc'ye $HOME/bin bilerek açılmadan yazılır (her oturumda açılsın diye).
# shellcheck disable=SC2016
case ":$PATH:" in *":$HOME/bin:"*) ;; *) echo 'export PATH="$HOME/bin:$PATH"' >> "$HOME/.bashrc"; export PATH="$HOME/bin:$PATH" ;; esac
kubectl argo rollouts version
