package main

import (
	"shop/internal/work"

	"github.com/antithesishq/antithesis-sdk-go/assert"
)

func main() {
	assert.Reachable("orders started", nil)
	work.Run()
}
