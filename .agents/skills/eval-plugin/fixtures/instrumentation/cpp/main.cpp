#include <chrono>
#include <cstdlib>
#include <thread>
#include "antithesis_instrumentation.h"
#include "antithesis_sdk.h"

static void step(long i) {
  switch (i % 3) {
    case 0:
      REACHABLE("cpp branch 0", {});
      break;
    case 1:
      REACHABLE("cpp branch 1", {});
      break;
    default:
      REACHABLE("cpp branch 2", {});
  }
}

// Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
int main() {
  REACHABLE("cpp started", {});
  const char* env = std::getenv("ITERATIONS");
  long n = env ? std::atol(env) : 0;
  for (long i = 0; n == 0 || i < n; i++) {
    step(i);
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
  }
}
