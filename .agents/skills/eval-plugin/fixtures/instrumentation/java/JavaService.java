import com.antithesis.sdk.Assert;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

public class JavaService {
  // The SDK is optional. Each assertion names its message as a literal, so the instrumentor
  // can catalog it.
  static final boolean SDK = hasSdk();

  static boolean hasSdk() {
    try {
      Class.forName("com.antithesis.sdk.Assert");
      return true;
    } catch (ClassNotFoundException e) {
      return false;
    }
  }

  static ObjectNode none() {
    return JsonNodeFactory.instance.objectNode();
  }

  static void step(long i) {
    switch ((int) (i % 3)) {
      case 0:
        if (SDK) Assert.reachable("java branch 0", none());
        break;
      case 1:
        if (SDK) Assert.reachable("java branch 1", none());
        break;
      default:
        if (SDK) Assert.reachable("java branch 2", none());
    }
  }

  // Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
  public static void main(String[] args) throws Exception {
    if (SDK) Assert.reachable("java started", none());
    String env = System.getenv("ITERATIONS");
    long n = env == null ? 0 : Long.parseLong(env);
    for (long i = 0; n == 0 || i < n; i++) {
      step(i);
      Thread.sleep(50);
    }
  }
}
