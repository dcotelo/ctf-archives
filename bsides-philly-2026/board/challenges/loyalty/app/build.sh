#!/bin/sh
# Runs inside the loyalty builder image (../Dockerfile) in /w, after gen.py's tar
# of app/ (with jni/loyalty.c rendered) is unpacked there. Logs go to stderr;
# stdout carries only the result.
#   build: libloyalty.so for arm64-v8a and x86_64, classes.dex, and aapt2's
#          manifest + resources.arsc (base.apk), as a tar. gen.py assembles the
#          unsigned APK from these with fixed zip timestamps.
#   sign:  zipalign and an APK Signature Scheme v2 signature (RSA, deterministic)
#          over unsigned.apk with key.pk8/cert.der; the signed APK on stdout.
# Reproducible: pinned tools, no timestamps (tar --mtime, d8 --release), native
# code -nostdlib with --no-undefined (no imports), no build id, stripped.
set -eu
PLATFORM=/opt/platform/android.jar
BT=/opt/build-tools

case "$1" in
build)
    mkdir -p out/lib/arm64-v8a out/lib/x86_64 obj/classes obj/gen
    for pair in arm64-v8a:aarch64 x86_64:x86_64; do
        abi=${pair%%:*}
        arch=${pair#*:}
        clang --target="$arch-linux-android24" --sysroot=/opt/llvm/sysroot \
            -O2 -fPIC -shared -nostdlib -ffreestanding -fno-builtin -fno-stack-protector \
            -fno-asynchronous-unwind-tables -fno-unwind-tables -ffile-prefix-map=/w=. \
            -Wall -Werror -fuse-ld=lld -Wl,--no-undefined -Wl,--build-id=none \
            -Wl,-soname,libloyalty.so -Wl,--hash-style=both -Wl,-z,noexecstack \
            -Wl,-z,max-page-size=16384 -s \
            -o "out/lib/$abi/libloyalty.so" jni/loyalty.c >&2
    done
    aapt2 compile --dir res -o obj/res.zip >&2
    aapt2 link -I "$PLATFORM" --manifest AndroidManifest.xml \
        --min-sdk-version 24 --target-sdk-version 34 \
        --version-code 241 --version-name 2.4.1 \
        --java obj/gen -o out/base.apk obj/res.zip >&2
    # shellcheck disable=SC2046
    javac -source 8 -target 8 -bootclasspath "$PLATFORM" -Xlint:-options -encoding UTF-8 \
        -d obj/classes $(find src obj/gen -name '*.java' | sort) >&2
    # shellcheck disable=SC2046
    java -cp "$BT/lib/d8.jar" com.android.tools.r8.D8 --release --min-api 24 \
        --lib "$PLATFORM" --output out $(find obj/classes -name '*.class' | sort) >&2
    cd out
    tar -c --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -f - .
    ;;
sign)
    zipalign -f 4 unsigned.apk aligned.apk >&2
    java -jar "$BT/lib/apksigner.jar" sign --key key.pk8 --cert cert.der \
        --min-sdk-version 24 --v1-signing-enabled false --v2-signing-enabled true \
        --v3-signing-enabled false --v4-signing-enabled false \
        --out signed.apk aligned.apk >&2
    java -jar "$BT/lib/apksigner.jar" verify --min-sdk-version 24 signed.apk >&2
    cat signed.apk
    ;;
*)
    echo "usage: build.sh build|sign" >&2
    exit 2
    ;;
esac
