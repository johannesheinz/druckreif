#!/bin/sh
# Copies the license texts of everything that is compiled into the program: collect_licenses.sh TARGET
set -eu

copy_licenses() { # NAME FOLDER
    mkdir -p "$target/$1"
    find "$2" -maxdepth 1 -type f ! -name '*.go' \( -iname 'licen[sc]e*' -o -iname 'copying*' -o -iname 'copyright*' -o -iname 'notice*' -o -iname 'patents*' \) \
        -exec cp {} "$target/$1/" \;
    if [ -z "$(ls "$target/$1")" ]; then
        echo "no license text found for $1" >&2
        exit 1
    fi
}

target="$1"
copy_licenses go "$(go env GOROOT)"
go list -deps -f '{{with .Module}}{{if not .Main}}{{.Path}}@{{.Version}} {{.Dir}}{{end}}{{end}}' ./... | sort -u | grep . > /tmp/modules
while read -r name folder; do copy_licenses "$(echo "$name" | tr / _)" "$folder"; done < /tmp/modules
