#!/usr/bin/env bash
# Installed root-only by bootstrap. Trial only. Never applies Terraform or DNS.
set -euo pipefail
umask 077
base=/opt/cybersim
test "$(id -u)" = 0
test "$(cat /etc/cybersim-environment)" = test
action="${1:?action required}"

compose_for() {
  local config="$1"
  shift
  docker compose --project-directory "$base" -f "$base/compose.yaml" \
    --env-file "$base/deployment.env" --env-file "$config" "$@"
}

check_secrets() {
  local kind="${1:-runtime}"
  python3 "$base/bin/check-secrets.py" "$kind" "$base/shared/$kind.env"
}

healthy() {
  local config="$1" container status
  for attempt in $(seq 1 60); do
    container="$(compose_for "$config" ps -q backend)"
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$container" 2>/dev/null || true)"
    if test "$status" = healthy; then return 0; fi
    sleep 1
  done
  return 1
}

activate() {
  local next="$1" previous=""
  check_secrets
  compose_for "$next" config --quiet
  if test -L "$base/active.env"; then previous="$(readlink -f "$base/active.env")"; fi
  compose_for "$next" up -d --no-deps backend
  if ! healthy "$next"; then
    printf '%s\n' 'New backend failed readiness. No database rollback attempted.' >&2
    if test -n "$previous"; then
      compose_for "$previous" up -d --no-deps backend
      healthy "$previous" || { printf '%s\n' 'Previous backend also failed readiness; operator action required.' >&2; exit 1; }
      printf '%s\n' 'Previous backend restored.' >&2
    fi
    return 1
  fi
  # Existing Caddy is left alone; this command runs only for initial startup.
  if test -z "$(compose_for "$next" ps -q caddy)"; then compose_for "$next" up -d caddy; fi
  if test -n "$previous" && test "$previous" != "$next"; then
    ln -sfn "$previous" "$base/previous.env"
  fi
  ln -sfn "$next" "$base/active.env"
  printf '%s\n' 'Backend ready; verify public HTTPS and game acceptance separately.'
}

case "$action" in
  stage)
    incoming="${2:?incoming directory required}"
    [[ "$incoming" =~ ^/home/ubuntu/cybersim-incoming-[a-f0-9]{32}$ ]]
    work="$(mktemp -d "$base/releases/.incoming-XXXXXXXX")"
    trap 'rm -rf -- "$work"' EXIT
    install -m 0600 "$incoming/manifest.json" "$work/manifest.json"
    install -m 0600 "$incoming/backend.tar" "$work/backend.tar"
    read -r commit config_id manifest_id < <(python3 - "$work" <<'PY'
import hashlib,json,pathlib,re,sys,tarfile
p=pathlib.Path(sys.argv[1]); m=json.loads((p/'manifest.json').read_text())
if not (m.get('schema')==1 and m.get('dirty') is False and m.get('context_and_layers_checked') is True): raise SystemExit('Unverified release artifact')
if m.get('platform')!='linux/amd64': raise SystemExit('Wrong image architecture')
if not (re.fullmatch('[a-f0-9]{40}',m['commit']) and re.fullmatch('sha256:[a-f0-9]{64}',m['image_id'])): raise SystemExit('Invalid artifact identity')
h=hashlib.sha256()
with (p/'backend.tar').open('rb') as f:
    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
if h.hexdigest()!=m['archive_sha256']: raise SystemExit('Archive checksum mismatch')
# Legacy Docker identifies images by config digest; the containerd store uses
# the manifest digest. Bind both to the same checksum-verified archive.
with tarfile.open(p/'backend.tar') as archive:
    entries=json.load(archive.extractfile('manifest.json'))
    tag='cybersim-backend:'+m['commit'][:12]
    if len(entries)!=1 or entries[0].get('RepoTags')!=[tag]: raise SystemExit('Unexpected archive images/tags')
    config_bytes=archive.extractfile(entries[0]['Config']).read()
    config_id='sha256:'+hashlib.sha256(config_bytes).hexdigest()
    config=json.loads(config_bytes)
    if (config.get('os'),config.get('architecture'))!=('linux','amd64'): raise SystemExit('Wrong archived image architecture')
    manifest_id='-'
    if 'index.json' in archive.getnames():
        targets=json.load(archive.extractfile('index.json')).get('manifests',[])
        if len(targets)!=1: raise SystemExit('A single image manifest is required')
        manifest_id=targets[0]['digest']
        if not re.fullmatch('sha256:[a-f0-9]{64}',manifest_id): raise SystemExit('Invalid manifest digest')
        data=archive.extractfile('blobs/sha256/'+manifest_id.split(':')[1]).read()
        if 'sha256:'+hashlib.sha256(data).hexdigest()!=manifest_id: raise SystemExit('Manifest digest mismatch')
        if json.loads(data).get('config',{}).get('digest')!=config_id: raise SystemExit('Manifest/config mismatch')
    if m['image_id'] not in (config_id,manifest_id): raise SystemExit('Release/image identity mismatch')
print(m['commit'],config_id,manifest_id)
PY
    )
    target="$base/releases/$commit"
    if test -d "$target"; then
      cmp "$work/manifest.json" "$target/manifest.json"
      printf '%s\n' 'Identical release already staged.'
      exit 0
    fi
    docker image load --input "$work/backend.tar" >/dev/null
    read -r image_id platform < <(docker image inspect "cybersim-backend:${commit:0:12}" --format '{{.Id}} {{.Os}}/{{.Architecture}}')
    test "$platform" = linux/amd64
    test "$image_id" = "$config_id" || test "$image_id" = "$manifest_id"
    printf 'APP_IMAGE=%s\nGIT_COMMIT=%s\n' "$image_id" "$commit" > "$work/release.env"
    mv "$work" "$target"
    printf 'Staged verified release %s\n' "$commit"
    ;;
  secrets)
    kind="${2:?runtime or migration required}"
    incoming="${3:?incoming file required}"
    [[ "$kind" = runtime || "$kind" = migration ]]
    [[ "$incoming" =~ ^/home/ubuntu/cybersim-incoming-[a-f0-9]{32}/secrets.env$ ]]
    next="$base/shared/$kind.env.next"
    install -m 0600 "$incoming" "$next"
    python3 "$base/bin/check-secrets.py" "$kind" "$next"
    mv "$next" "$base/shared/$kind.env"
    printf '%s\n' 'Secret file installed. Services were not restarted.'
    ;;
  remove-migration-secret)
    rm -f -- "$base/shared/migration.env" "$base/shared/migration.env.next"
    printf '%s\n' 'Host migration credential files removed. Runtime credentials and services unchanged.'
    ;;
  deploy|migrate|load-scenario)
    commit="${2:?full source commit required}"
    [[ "$commit" =~ ^[a-f0-9]{40}$ ]]
    config="$base/releases/$commit/release.env"
    test -f "$config"
    case "$action" in
      deploy) activate "$config" ;;
      migrate) check_secrets migration; compose_for "$config" --profile operations run --rm migrate ;;
      load-scenario) check_secrets migration; compose_for "$config" --profile operations run --rm migrate node scripts/load-scenario-revision.js --tag lightsail@2026-11-04.1 ;;
    esac
    ;;
  rollback)
    test -L "$base/previous.env"
    activate "$(readlink -f "$base/previous.env")"
    ;;
  status)
    test -L "$base/active.env"
    compose_for "$base/active.env" ps
    ;;
  *) printf '%s\n' 'Unknown trial release action.' >&2; exit 2 ;;
esac
