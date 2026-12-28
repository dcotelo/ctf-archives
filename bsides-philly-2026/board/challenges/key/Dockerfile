# Builder for the inert PretzelLock prop (chain step 3). gen.py pipes the
# rendered implant.c on stdin and reads the static ELF back on stdout, with
# --network none. No libc: -nostdlib leaves only the code in implant.c, whose
# sole syscalls are write and exit. Reproducible: pinned image digest, fixed
# SOURCE_DATE_EPOCH, -ffile-prefix-map, no build id, stripped at link.
FROM --platform=linux/amd64 gcc:14.2.0@sha256:82549aa8f90ada3236a8be70c74543132a76662ef33f0c3271ed802b81584a82
ENV SOURCE_DATE_EPOCH=1796964000 LC_ALL=C TZ=UTC
WORKDIR /src
CMD ["sh", "-c", "cat > implant.c && gcc -O1 -static -nostdlib -ffreestanding -fno-builtin -fno-pie -no-pie -fno-stack-protector -fcf-protection=none -fno-asynchronous-unwind-tables -fno-tree-loop-distribute-patterns -ffile-prefix-map=/src=. -Wall -Werror -Wl,--build-id=none -Wl,-z,noexecstack -s -o pzlock implant.c >&2 && cat pzlock"]
