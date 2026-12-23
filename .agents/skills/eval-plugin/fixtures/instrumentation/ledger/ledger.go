package main

import (
	"os"
	"strconv"
	"time"

	"github.com/antithesishq/antithesis-sdk-go/assert"
)

func main() {
	assert.Reachable("ledger started", nil)
	n, _ := strconv.Atoi(os.Getenv("ITERATIONS"))
	for i := 0; n == 0 || i < n; i++ {
		switch i % 3 {
		case 0:
			assert.Reachable("ledger branch 0", nil)
		case 1:
			assert.Reachable("ledger branch 1", nil)
		default:
			assert.Reachable("ledger branch 2", nil)
		}
		time.Sleep(50 * time.Millisecond)
	}
}
