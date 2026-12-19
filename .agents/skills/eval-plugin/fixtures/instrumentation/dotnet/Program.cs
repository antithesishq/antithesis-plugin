using System;
using System.Threading;
using Antithesis.SDK;

static void Step(long i)
{
    switch (i % 3)
    {
        case 0:
            Assert.Reachable("dotnet branch 0");
            break;
        case 1:
            Assert.Reachable("dotnet branch 1");
            break;
        default:
            Assert.Reachable("dotnet branch 2");
            break;
    }
}

// Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
Assert.Reachable("dotnet started");
long n = long.TryParse(Environment.GetEnvironmentVariable("ITERATIONS"), out var v) ? v : 0;
for (long i = 0; n == 0 || i < n; i++)
{
    Step(i);
    Thread.Sleep(50);
}
