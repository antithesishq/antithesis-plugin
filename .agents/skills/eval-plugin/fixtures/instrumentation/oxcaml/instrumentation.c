// The coverage callbacks of -gated-trace-pc-guard, from the C++ SDK's instrumentation header, and
// the gate, opened, since nothing else defines it. The local coverage build takes the callbacks
// from compiler-rt instead.
#include <stdint.h>
#include <dlfcn.h>
#include <caml/mlvalues.h>
#ifndef SANCOV_RUNTIME
#include "antithesis_instrumentation.h"
#endif

int64_t __sancov_should_track = 1;

// libvoidstar sends buffered coverage only on a flush, which the OCaml SDK doesn't call, and a
// program this small never fills the buffer.
value fixture_flush_coverage(value unit) {
  static void (*flush)(void);
  static int looked;
  if (!looked) {
    looked = 1;
    void *lib = dlopen("/usr/lib/libvoidstar.so", RTLD_NOW);
    if (lib) flush = (void (*)(void))dlsym(lib, "fuzz_flush");
  }
  if (flush) flush();
  return Val_unit;
}
