package attack

import (
	"context"
	"errors"
	"time"
)

// windowSlack covers the time between the dispatcher starting its deadline and the executor starting its window.
const windowSlack = 500 * time.Millisecond

// interrupted reports whether ctx ended the run before its planned window [start, start+duration] was over.
// The dispatcher's deadline expires together with that window, so reaching it is the planned end of the run.
func interrupted(ctx context.Context, start time.Time, duration time.Duration) bool {
	if ctx.Err() == nil {
		return false
	}
	if !errors.Is(ctx.Err(), context.DeadlineExceeded) {
		return true
	}
	deadline, ok := ctx.Deadline()
	return !ok || deadline.Before(start.Add(duration-windowSlack))
}
