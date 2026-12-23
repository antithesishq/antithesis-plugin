// The driver reports setup complete and holds the test template; it has no workload.
package main

import (
	"shop/internal/work"

	"github.com/antithesishq/antithesis-sdk-go/assert"
	"github.com/antithesishq/antithesis-sdk-go/lifecycle"
)

func main() {
	lifecycle.SetupComplete(map[string]any{"component": "driver"})
	assert.Reachable("driver started", nil)
	work.Run()
}
