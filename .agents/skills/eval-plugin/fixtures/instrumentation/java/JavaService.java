import com.antithesis.sdk.Assert;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;

public class JavaService {
  // The SDK is optional.
  static final boolean SDK = hasSdk();

  static boolean hasSdk() {
    try {
      Class.forName("com.antithesis.sdk.Assert");
      return true;
    } catch (ClassNotFoundException e) {
      return false;
    }
  }

  static void reachable(String message) {
    if (SDK) Assert.reachable(message, JsonNodeFactory.instance.objectNode());
  }

  static void step(long i) {
    switch ((int) (i % 3)) {
      case 0:
        reachable("java branch 0");
        break;
      case 1:
        reachable("java branch 1");
        break;
      default:
        reachable("java branch 2");
    }
  }

  // Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
  public static void main(String[] args) throws Exception {
    reachable("java started");
    String env = System.getenv("ITERATIONS");
    long n = env == null ? 0 : Long.parseLong(env);
    for (long i = 0; n == 0 || i < n; i++) {
      step(i);
      Thread.sleep(50);
    }
  }
}
