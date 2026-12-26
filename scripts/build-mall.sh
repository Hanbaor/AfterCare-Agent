#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project_root=$(pwd -P)
src=.runtime/mall-src
builddir=$(mktemp -d)
trap 'docker run --rm -v "$builddir:/build" "$image" sh -c "find /build -mindepth 1 -delete"; rmdir "$builddir"' EXIT
image=maven:3.9.9-eclipse-temurin-17@sha256:f58d59b6273e785ac0a4477f6e9b5ba1d7731c75b906c0f7b34076f1851318cc
# Repackaging an open bind-mounted jar under /mnt/d can fail. Compile on the Linux filesystem.
(cd "$src" && tar --exclude=target -cf - pom.xml mall-*) | tar -C "$builddir" -xf -
settings_file="$PWD/integrations/mall/maven.xml"
if [[ -n "${AFTERCARE_MAVEN_MIRROR:-}" ]]; then
  settings_file="$builddir/.aftercare-maven-settings.xml"
  printf '<settings><mirrors><mirror><id>custom-mirror</id><mirrorOf>*</mirrorOf><url>%s</url></mirror></mirrors></settings>\n' "$AFTERCARE_MAVEN_MIRROR" > "$settings_file"
fi
docker run --rm -v "$builddir:/src" -v aftercare_maven:/root/.m2 -v "$settings_file:/build.xml:ro" -w /src "$image" mvn -B -s /build.xml -Ddocker.skip=true -Dmaven.test.skip=true -pl mall-portal,mall-admin -am package
for module in mall-portal mall-admin; do
  name="$module-1.0-SNAPSHOT.jar"
  mkdir -p "$src/$module/target"
  cp "$builddir/$module/target/$name" "$src/$module/target/$name.new"
  mv -f "$src/$module/target/$name.new" "$src/$module/target/$name"
done
# Refresh the WSL bind-mount directory handle after Docker/JAR replacement.
cd "$project_root"
uv run --locked python scripts/check-jar.py
