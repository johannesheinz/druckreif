#!/bin/sh
# Copies the license texts of everything that is compiled into the program: collect_licenses.sh go|rust TARGET
set -eu

copy_licenses() { # NAME FOLDER
    mkdir -p "$target/$1"
    find "$2" -maxdepth 1 -type f \( -iname 'licen[sc]e*' -o -iname 'copying*' -o -iname 'copyright*' -o -iname 'notice*' -o -iname 'unlicense*' -o -iname 'patents*' \) \
        -exec cp {} "$target/$1/" \;
    if [ -z "$(ls "$target/$1")" ]; then
        # Cargo.toml still names the authors and the license.
        cp "$2/Cargo.toml" "$target/$1/"
        echo "$1" >> "$target/WITHOUT-LICENSE-FILE.txt"
    fi
}

target="$2/$1-packages"
mkdir -p "$target"
case "$1" in
go)
    copy_licenses go "$(go env GOROOT)"
    go list -deps -f '{{with .Module}}{{if not .Main}}{{.Path}}@{{.Version}} {{.Dir}}{{end}}{{end}}' . | sort -u | grep . |
        while read -r name folder; do copy_licenses "$(echo "$name" | tr / _)" "$folder"; done
    ;;
rust)
    copy_licenses rust "$(rustc --print sysroot)/share/doc/rust"
    # 15 MB about the compiler itself. COPYRIGHT-library.html covers what ends up in the program.
    rm "$target/rust/COPYRIGHT.html"
    cargo tree --locked --edges normal --prefix none --format '{p} {l}' | grep -v '^druckreif ' | sed 's/ (\*)$//; s/ (proc-macro)//' | sort -u > "$target/PACKAGES.txt"
    while read -r name version _; do
        copy_licenses "$name-${version#v}" "$(ls -d "$CARGO_HOME"/registry/src/*/"$name-${version#v}")"
    done < "$target/PACKAGES.txt"
    ;;
esac
if [ -e "$target/WITHOUT-LICENSE-FILE.txt" ]; then
    echo "without a license file:" && cat "$target/WITHOUT-LICENSE-FILE.txt"
fi
