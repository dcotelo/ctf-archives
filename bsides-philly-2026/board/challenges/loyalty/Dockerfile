# Builder for the inert "Pretzel Points" loyalty APK. Tools only: gen.py pipes a
# tar of app/ (sources plus build.sh) in on stdin and reads a tar or the signed
# APK back on stdout, with --network none. No Gradle: aapt2, javac, d8,
# zipalign and apksigner from the SDK, NDK clang/lld for libloyalty.so.
# Pinned: the base by its linux/amd64 manifest digest, each SDK zip by SHA-256
# (the SHA-1 Google publishes in repository2-3.xml matched on download).
FROM --platform=linux/amd64 eclipse-temurin:17.0.13_11-jdk-jammy@sha256:6c011f64bdf9ba7db68cdddc193d3c0aa1b6a847bd855708c765c07e6241dd50
ENV SOURCE_DATE_EPOCH=1796964000 LC_ALL=C TZ=UTC
RUN apt-get update && apt-get install -y --no-install-recommends curl unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt
RUN set -eu; \
    dl() { curl -sSfL -o "$1" "https://dl.google.com/android/repository/$1"; \
           echo "$2  $1" | sha256sum -c -; }; \
    dl build-tools_r34-linux.zip e858c4b60069d0431051b225d384413b1643e1289b00a4825aed347f25bd510f; \
    dl platform-34-ext7_r03.zip 16fdb74c55e59ae3ef52def135aec713508467bd56d7dabcd8c9be31fa8b20f3; \
    dl android-ndk-r27c-linux.zip 59c2f6dc96743b5daf5d1626684640b20a6bd2b1d85b13156b90333741bad5cc; \
    unzip -q build-tools_r34-linux.zip && mv android-14 build-tools; \
    mkdir platform && unzip -q -j platform-34-ext7_r03.zip android-34/android.jar -d platform; \
    unzip -q android-ndk-r27c-linux.zip 'android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/*'; \
    mv android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64 llvm; \
    rm -rf android-ndk-r27c llvm/python3 llvm/musl llvm/share *.zip
ENV PATH=/opt/build-tools:/opt/llvm/bin:$PATH
WORKDIR /w
CMD ["sh", "-c", "tar -x && sh build.sh build"]
