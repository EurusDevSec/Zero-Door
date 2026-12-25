package main

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/eurusdevsec/zero-door/chaos-worker/internal/attack"
	"github.com/eurusdevsec/zero-door/chaos-worker/internal/guard"
)

type okRoundTripper struct{}

func (okRoundTripper) RoundTrip(req *http.Request) (*http.Response, error) {
	return &http.Response{StatusCode: 200, Header: http.Header{}, Body: io.NopCloser(strings.NewReader("ok")), Request: req}, nil
}

// The real dispatcher and the real executor share one time window; a full-length run must be recorded as SUCCESS.
func TestDispatchedFullWindowFloodIsRecordedAsSuccess(t *testing.T) {
	raw, err := os.ReadFile("../../tests/fixtures/zer12/command-guards.json")
	if err != nil {
		t.Fatal(err)
	}
	var fixture struct {
		Policy   guard.Policy
		Key      guard.Key
		Envelope guard.Envelope
	}
	if err = json.Unmarshal(raw, &fixture); err != nil {
		t.Fatal(err)
	}
	envelope, err := json.Marshal(fixture.Envelope)
	if err != nil {
		t.Fatal(err)
	}
	ledger, err := guard.OpenLedger(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	defer ledger.Close()
	flood := &attack.HTTPFloodExecutor{MaxConcurrency: 2, GlobalMaxSec: fixture.Policy.MaxDurationSec,
		MaxRPS: fixture.Policy.RPS, MaxRequests: 1000, Transport: okRoundTripper{}}
	dispatcher := guard.Dispatcher{Policy: fixture.Policy, Key: fixture.Key, Ledger: ledger,
		Now:       func() time.Time { return time.Unix(fixture.Envelope.IssuedAt+1, 0) },
		Executors: map[string]attack.Executor{"HTTP_FLOOD": flood}}
	result, err := dispatcher.Handle(context.Background(), envelope)
	if err != nil {
		t.Fatal(err)
	}
	if result.Status != "SUCCESS" || result.Details.RequestsSent == 0 {
		t.Fatal(result.Status, result.Details.ErrorMessage, result.Details.RequestsSent)
	}
}
