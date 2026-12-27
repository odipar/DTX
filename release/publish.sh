#!/bin/sh
# The standalone DTX executables: one set per platform, each containing the
# ninety-one 68000 images, so a machine with neither this repository nor a
# toolchain can write a table and package it for a 68000. The images go
# beside them in one zip, for a caller who needs an image and no tool.
#
#   release/publish.sh [version]      # the six platforms below
#   TARGETS="linux-x64" release/publish.sh
#   OUT=dir RMAC=path release/publish.sh
#
# They are built from go/, so there are six of them: go build
# cross-compiles to any target from any host with nothing installed for it.
#
# NO JAVA RUNS HERE. The images come from the Go dtx-blobs, which assembles
# 68k/ with rmac, so the only tool this needs beside Go is that assembler.
# The Java and C# trees write the same bytes, and ParityTest checks the three
# against one another; a release is built from one tree.
#
# The executables do not need a wrapper. Go builds a real executable, so
# nothing has to find a runtime or a classpath before one runs.
set -e
cd "$(dirname "$0")/.."
REPO=$(pwd)
OUT=${OUT:-dist}
# A relative OUT counts from the repository, and every use below is the
# resolved one: a build runs from go/, where a relative path counts from
# somewhere else.
case $OUT in /*) ;; *) OUT=$REPO/$OUT ;; esac
RMAC=${RMAC:-rmac}
TARGETS=${TARGETS:-"win-x64 win-arm64 osx-x64 osx-arm64 linux-x64 linux-arm64"}
TOOLS="dtx-write dtx-package dtx-blobs"

# The version names the images and the zips. The pom is where it is written
# down, and this reads the text rather than running anything.
VERSION=${1:-$(sed -n 's/.*<version>\(.*\)<\/version>.*/\1/p' pom.xml | head -1)}
if [ -z "$VERSION" ]; then
    echo "publish: pom.xml does not name a version" >&2
    exit 1
fi

# What go:embed reads: only this release's images, so an executable cannot
# contain an older release's image by accident.
IMAGES=go/image/data
rm -f "$IMAGES"/*.bin
rm -rf "$OUT/release"
mkdir -p "$OUT/release"

# dtx-blobs first, and from a tree with no image: it builds them, so it
# is the one tool that does not need one.
(cd go && go build -o "$OUT/dtx-blobs" ./cmd/dtx-blobs)
"$OUT/dtx-blobs" "$IMAGES" "$OUT/release" -a"$RMAC" -t"$REPO/68k"
rm -f "$OUT/dtx-blobs"

count=$(ls "$IMAGES"/*.bin 2>/dev/null | wc -l | tr -d ' ')
if [ "$count" != 91 ]; then
    echo "publish: $count images built, not the 91 there are" >&2
    exit 1
fi

for target in $TARGETS; do
    case "$target" in
        win-*)   os=windows; ext=.exe ;;
        osx-*)   os=darwin;  ext= ;;
        linux-*) os=linux;   ext= ;;
        *) echo "publish: $target is not a platform this builds" >&2; exit 1 ;;
    esac
    case "$target" in
        *-x64)   arch=amd64 ;;
        *-arm64) arch=arm64 ;;
        *) echo "publish: $target does not name an architecture" >&2; exit 1 ;;
    esac

    # The directory is where a built tool gets tried out, so the build
    # starts from an empty one.
    rm -rf "$OUT/$target"
    mkdir -p "$OUT/$target"
    # the notices of the packers and of the Go runtime, which are in the tools
    cp LICENSE "$OUT/$target/LICENSE.txt"
    for tool in $TOOLS; do
        # CGO off makes the binary static and the cross-build runs; -s
        # -w drop the symbol and debug tables, which nothing here reads.
        # -trimpath leaves out the folders of this computer, so the same
        # sources make the same bytes in another folder.
        (cd go && CGO_ENABLED=0 GOOS=$os GOARCH=$arch \
            go build -trimpath -ldflags="-s -w" -o "$OUT/$target/$tool$ext" \
            ./cmd/"$tool")
    done
    zip="dtx-tools-$target-v$VERSION.zip"
    (cd "$OUT/$target" && zip -q -X "../release/$zip" *)
    echo "$OUT/release/$zip: $(wc -c < "$OUT/release/$zip" | tr -d ' ') bytes"
done

# The images for a caller who packages without a tool, named by release so
# two of them never share one directory unlabelled, and packed in one
# zip so they are one download.
for image in "$OUT"/release/*.bin; do
    mv "$image" "${image%.bin}-v$VERSION.bin"
done
IMAGES_ZIP="dtx-images-v$VERSION.zip"
cp LICENSE "$OUT/release/LICENSE.txt"
(cd "$OUT/release" && zip -q -X "$IMAGES_ZIP" ./*.bin LICENSE.txt \
    && rm -f ./*.bin LICENSE.txt)
echo "$OUT/release/$IMAGES_ZIP: $(wc -c < "$OUT/release/$IMAGES_ZIP" | tr -d ' ') bytes"

# What the release contains, by name, size and hash: release/manifest.sh.
release/manifest.sh "$VERSION" "$OUT/release"

# The host's executables, tried as a user would: from a directory that is
# not this repository, with nothing beside them. They contain only the images
# they embed, so one that does not contain an image fails here rather than in
# a release.
case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) host=osx-arm64 ;;
    Darwin-x86_64) host=osx-x64 ;;
    Linux-x86_64) host=linux-x64 ;;
    Linux-aarch64) host=linux-arm64 ;;
    *) host= ;;
esac
if [ -n "$host" ] && [ -d "$OUT/$host" ]; then
    try=$(mktemp -d)
    printf '1,2,3\n4,5,6\n7,8,9\n8,7,6\n' > "$try/t.csv"
    # One build a width, so each width reads another image out of the
    # executable. The three cover DTX1's three.
    for w in 1 2 4; do
        "$OUT/$host/dtx-write" -v1 -w"$w" < "$try/t.csv" > "$try/t.dtx"
        "$OUT/$host/dtx-package" < "$try/t.dtx" > "$try/t$w.bin"
        echo "tried: width $w, $(wc -c < "$try/t$w.bin" | tr -d ' ') bytes" \
             "of image from $OUT/$host, outside the repository"
    done
    rm -rf "$try"
fi

echo "$OUT/release is this release: the tools, one zip a platform, and the images in one zip."
