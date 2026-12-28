# Loyalty app (200 points)

## Board text

> Thursday night someone granted a brand-new Pretzel Points account 50,000
> points, enough free pretzels for a year. The request hit a staff-only
> route on the loyalty service and carried a valid admin token. Keisha
> Dawson, who runs the loyalty program at Schuylkill Pretzel Works, says
> no one on staff ever typed a token: the store tablets run the same
> Pretzel Points app as customers, and the token is built into it. Here is
> that app. Find the token it sends.
>
> The file is `pretzel-points.apk`, an Android app. You do not need a
> phone. Bring a laptop with a decompiler such as jadx (free) for the
> app's code, and any disassembler (Ghidra, free, or even `objdump`) for
> the part that isn't Java. The app is a defanged copy: it asks for no
> permissions and has no network code. The admin token is the flag. It
> looks like `<prefix>{...}`, for example `bsides{...}`.

File given to players: `pretzel-points.apk` (about 13 KB; `classes.dex`,
`resources.arsc` and `libloyalty.so` for `arm64-v8a` and `x86_64`).

## Hints

1. (cost 30) The customer screen is a dead end. Look at the class that
   talks about admin routes: it hands one route string to a `native`
   method. That method's body is the exported function with the long
   `Java_..._adminToken` name in `lib/x86_64/libloyalty.so` (or the arm64
   copy; same logic).
2. (cost 50) The native function gets the route's characters, passes them
   and one table in `.data` to a helper, and returns what the helper wrote
   as a Java string. The table is `t2[n] | perm[n] | t1[n] | s0 | mul`,
   where `n` is the token length and `perm` is a shuffle of `0..n-1`. Copy
   the helper's loop into Python and feed it the route as bytes.

## Walkthrough

1. Open `pretzel-points.apk` in jadx (`jadx-gui pretzel-points.apk`, or
   `jadx -d out pretzel-points.apk`). Package `example.pretzelworks.loyalty`
   has three classes besides the generated `R`. `MainActivity` draws the points card and nothing else.
   `LoyaltyApi` lists customer routes. `AdminGate` holds the interesting
   part:

   ```java
   static final String ADMIN_PATH = "/api/v2/admin/points/grant";
   static final String TOKEN_HEADER = "X-PW-Admin-Token";
   static final String PREVIEW_TOKEN = "pw_preview_7c1e04b9d2a35f60";
   static native String adminToken(String route);
   static String authHeader() {
       System.loadLibrary("loyalty");
       return "X-PW-Admin-Token: " + adminToken(ADMIN_PATH);
   }
   ```

   `PREVIEW_TOKEN` is a sandbox value, not flag-shaped and not the answer.
   The real token is whatever `adminToken("/api/v2/admin/points/grant")`
   returns, and that is native code in `libloyalty.so`.
2. Unzip the APK (`unzip pretzel-points.apk 'lib/*'`) and load
   `lib/x86_64/libloyalty.so` in Ghidra (defaults, analyze). Its only
   export is `Java_example_pretzelworks_loyalty_AdminGate_adminToken`
   (address `0x42b0`). It takes `(JNIEnv *env, jclass, jstring route)` and
   makes three calls through the `JNIEnv` table: offset `0x548`
   (`GetStringUTFChars`), `0x550` (`ReleaseStringUTFChars`) and `0x538`
   (`NewStringUTF`). Retype the first parameter as `JNIEnv *` (Ghidra ships
   the JNI types in `jni_all.gdt`) and the names appear. Between the first
   two it calls one helper (`0x4330`) with the route characters and a
   stack buffer; the helper reads a table at the start of `.data` (`3n + 2`
   bytes, `n` = token length; `0xc4a8` in the x86_64 library and `0xc4c0`
   in the arm64 one, for the build from `event.env.example`).
3. The helper, read as `t2[n] | perm[n] | t1[n] | s0 | mul`:

   ```
   s = s0
   for c in route: s = (s * mul + c) & 0xff
   for i in 0..n-1:
       x = t1[perm[i]] ^ t2[i]
       x = ror8(x, (i*5) % 7 + 1)
       x ^= s
       s = (s * mul + route[i % len(route)]) & 0xff
       out[i] = (x + i*0x2d + 0x51) & 0xff
   ```

   (Ghidra shows `% 7` as a multiply-by-magic-constant and shift, and the
   `0x51` start and `+0x2d` step as a register bumped each pass.)
4. Copy the `3n + 2` table bytes out of `.data` (Ghidra's listing, or the
   file: `.data` starts at file offset `0x4a8` in the x86_64 library and
   `0x4c0` in the arm64 one for the `event.env.example` build) and run
   the loop in Python with `route = b"/api/v2/admin/points/grant"`. The
   output is the token, which
   is the flag. With any other route (a customer route, a typo, a trailing
   slash) the loop gives bytes that stay wrong all the way through.

   Another way, with an Android emulator (x86_64 image) and Frida: install
   the APK and call
   `Java.use("example.pretzelworks.loyalty.AdminGate").adminToken("/api/v2/admin/points/grant")`.
   You still need the class, method and route from jadx (`strings` on
   `classes.dex` shows the routes too, but jadx is the easy way to see which
   one goes to the native method).

### Build notes (organizers)

`gen.py` renders `app/jni/loyalty.c.tmpl` with a per-event table (`t1` is
solved so the routine gives the loyalty flag for `ADMIN_PATH`; `t2`, `perm`,
`s0` and `mul` come from the seed) and builds the APK with no Gradle, in the
pinned image from `Dockerfile` (`eclipse-temurin:17.0.13_11-jdk-jammy`,
linux/amd64 manifest digest `sha256:6c011f64…`, plus build-tools 34.0.0,
platform android-34 and NDK r27c, each zip checked by SHA-256). Docker must
be running; the first build downloads about 790 MB of SDK zips into the
image (cached by Dockerfile hash). Two `--network none` runs of
`app/build.sh`:

1. `build`: NDK clang/lld makes `libloyalty.so` for arm64-v8a and x86_64
   (`-nostdlib -ffreestanding --no-undefined`: no imports, no `DT_NEEDED`,
   no system call instruction; its only way out is the `JNIEnv`), aapt2
   compiles and links the manifest and `resources.arsc`, javac and d8
   (`--release --min-api 24`) make `classes.dex`. `gen.py` zips these with
   fixed timestamps and order (`resources.arsc` stored).
2. `sign`: zipalign 4, then apksigner with APK Signature Scheme v2 only
   (minSdk 24, so v1 JAR signing is not needed). The key is a throwaway
   RSA-2048 key derived from the seed in `gen.py` (seeded primes,
   self-signed cert `CN=Pretzel Works Mobile`, fixed dates); RSA PKCS#1 v1.5
   signatures are deterministic, so the APK is byte-identical across builds.
   No keystore is committed.

`tests/test_loyalty.py` checks the APK with `apksigner verify`, `aapt2 dump
badging` (no `uses-permission`) and `zipalign -c`, and loads each ABI's
library in a glibc container of that architecture with a stub `JNIEnv`,
calling the JNI export with the admin route (gives the flag) and a customer
route (does not). Addresses in the walkthrough: the export (`0x42b0`), the
helper (`0x4330` x86_64, `0x433c` arm64) and the JNIEnv offsets were the
same for 13- and 92-character flags; the x86_64 `.data` address moved by 8
bytes with the longer flag, so recheck the `.data` addresses after building
with the event's real flags, and all of them if the template or compiler
flags change. `make addresses` (from `board/`) prints the export, helper and
`.data` addresses and file offsets for both ABIs for the active flags;
update the walkthrough numbers from it.

Rehearsal checks not yet done by hand: the `AdminGate` snippet in step 1 is
written to match the source, not copied from jadx's output, and the claim
that Ghidra's `jni_all.gdt` types the `JNIEnv` table (step 2) has not been
tried on this library. Run both once before the event and correct the text.
