// C has no Antithesis SDK, so this writes assertions as JSON lines, as the fallback SDK says.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "antithesis_instrumentation.h"

static const char *const REACHABLES[][2] = {
    {"c started", "main"},
    {"c branch 0", "step"},
    {"c branch 1", "step"},
    {"c branch 2", "step"},
};
enum { COUNT = sizeof REACHABLES / sizeof REACHABLES[0] };
static int hit[COUNT];
static FILE *sdk;

static void emit(int i, int was_hit) {
  fprintf(sdk,
          "{\"antithesis_assert\":{\"hit\":%s,\"must_hit\":true,\"assert_type\":\"reachability\","
          "\"display_type\":\"Reachable\",\"message\":\"%s\",\"condition\":true,\"id\":\"%s\","
          "\"location\":{\"class\":\"\",\"function\":\"%s\",\"file\":\"main.c\"}}}\n",
          was_hit ? "true" : "false", REACHABLES[i][0], REACHABLES[i][0], REACHABLES[i][1]);
  fflush(sdk);
}

// Opens the SDK file, as the SDKs find it, and catalogs every assertion.
static void sdk_init(void) {
  char path[4096];
  const char *dir = getenv("ANTITHESIS_OUTPUT_DIR");
  const char *local = getenv("ANTITHESIS_SDK_LOCAL_OUTPUT");
  if (dir) {
    snprintf(path, sizeof path, "%s/sdk.jsonl", dir);
  } else if (local) {
    snprintf(path, sizeof path, "%s", local);
  } else {
    return;
  }
  sdk = fopen(path, "a");
  for (int i = 0; sdk && i < COUNT; i++) emit(i, 0);
}

// Writes the first hit of a message that REACHABLES lists.
static void reachable(const char *message) {
  for (int i = 0; sdk && i < COUNT; i++) {
    if (strcmp(REACHABLES[i][0], message) == 0 && !hit[i]) {
      hit[i] = 1;
      emit(i, 1);
    }
  }
}

static void step(long i) {
  switch (i % 3) {
    case 0:
      reachable("c branch 0");
      break;
    case 1:
      reachable("c branch 1");
      break;
    default:
      reachable("c branch 2");
  }
}

// Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
int main(void) {
  sdk_init();
  reachable("c started");
  const char *env = getenv("ITERATIONS");
  long n = env ? atol(env) : 0;
  struct timespec pause = {0, 50 * 1000 * 1000};
  for (long i = 0; n == 0 || i < n; i++) {
    step(i);
    nanosleep(&pause, NULL);
  }
  return 0;
}
