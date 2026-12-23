// Package work is shared by both Go programs, so it loads as one module in two containers.
package work

import (
	"os"
	"strconv"
	"time"

	"github.com/antithesishq/antithesis-sdk-go/assert"
)

// Run takes one branch per step, in turn, every 50 ms. It runs forever, or for
// $ITERATIONS steps when that's set.
func Run() {
	n, _ := strconv.Atoi(os.Getenv("ITERATIONS"))
	for i := 0; n == 0 || i < n; i++ {
		step(i)
		time.Sleep(50 * time.Millisecond)
	}
}

func step(i int) {
	switch i % 3 {
	case 0:
		assert.Reachable("work branch 0", nil)
	case 1:
		assert.Reachable("work branch 1", nil)
	default:
		assert.Reachable("work branch 2", nil)
	}
}
