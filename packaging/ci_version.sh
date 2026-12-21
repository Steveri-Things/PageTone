#!/bin/sh
# Prints APP_VERSION=... for the GitHub Actions build.
# A tag such as v1.0.1 gives 1.0.1. A run by hand gives version.txt plus the run number, e.g. 1.0.0-build7,
# so test builds never look like a release.
set -e
cd "$(dirname "$0")/.."
if [ "$GITHUB_REF_TYPE" = tag ]; then
    v="${GITHUB_REF_NAME#v}"
else
    v="$(tr -d ' \r\n' < version.txt)-build${GITHUB_RUN_NUMBER:-0}"
fi
echo "APP_VERSION=$v"
