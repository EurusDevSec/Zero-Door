package attack

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
)

const monitoredRoute = "http://traefik.kube-system.svc.cluster.local/"

func httpRouteCmd() AttackCommand {
	c := httpCommand()
	c.Target.URL = monitoredRoute
	return c
}

// recordingTransport captures the per-request User-Agent and the request host so the correlation and the
// redirect/host pin can be asserted without any network access.
type recordingTransport struct {
	mu    sync.Mutex
	uas   []string
	hosts map[string]bool
	fn    func(*http.Request) (*http.Response, error)
}

func (r *recordingTransport) RoundTrip(req *http.Request) (*http.Response, error) {
	r.mu.Lock()
	r.uas = append(r.uas, req.Header.Get("User-Agent"))
	if r.hosts == nil {
		r.hosts = map[string]bool{}
	}
	r.hosts[req.URL.Host] = true
	r.mu.Unlock()
	return r.fn(req)
}

func okResponse(req *http.Request) (*http.Response, error) {
	return &http.Response{StatusCode: 200, Header: http.Header{}, Body: io.NopCloser(strings.NewReader("ok")), Request: req}, nil
}

func TestHTTPRouteCorrelationAndRawSummary(t *testing.T) {
	rec := &recordingTransport{fn: okResponse}
	ex := HTTPFloodExecutor{MaxConcurrency: 2, GlobalMaxSec: 1, MaxRPS: 5, MaxRequests: 2, ApprovedRoute: monitoredRoute, Transport: rec}
	result := ex.Execute(context.Background(), httpRouteCmd())
	if result.Status != "SUCCESS" || result.Details.RequestsSent != 2 {
		t.Fatal("unexpected result", result.Status, result.Details.RequestsSent)
	}
	obs := result.Details.HTTPLoad
	if obs == nil {
		t.Fatal("missing raw HTTP-load summary")
	}
	if obs.Route != monitoredRoute || obs.Attempts != 2 || obs.Failures != 0 {
		t.Fatal("summary mismatch", obs)
	}
	if !regexp.MustCompile(`^[0-9a-f]{12}$`).MatchString(obs.CorrelationPrefix) {
		t.Fatal("correlation prefix not neutral hex", obs.CorrelationPrefix)
	}
	if obs.StartedAt == "" || obs.FinishedAt == "" {
		t.Fatal("missing window bounds", obs)
	}
	// Each attempt carries the shared prefix and its own sequence; the log can map every line to one attempt.
	seqs := map[string]bool{}
	for _, ua := range rec.uas {
		if !strings.HasPrefix(ua, "zd-l7/"+obs.CorrelationPrefix+"-") {
			t.Fatal("neutral correlation UA missing", ua)
		}
		seqs[ua] = true
	}
	if len(seqs) != 2 {
		t.Fatal("sequence not unique per attempt", rec.uas)
	}
	if rec.hosts[monitoredRoute] {
		t.Fatal("host should be bare authority, not a URL")
	}
	if !rec.hosts["traefik.kube-system.svc.cluster.local"] {
		t.Fatal("request did not go to the monitored authority", rec.hosts)
	}
}

func TestHTTPRouteRejectedWhenNotPolicyPinned(t *testing.T) {
	var calls int32
	fn := func(req *http.Request) (*http.Response, error) {
		atomic.AddInt32(&calls, 1)
		return okResponse(req)
	}
	// Capability disabled: ApprovedRoute is empty, so the executor refuses the ingress command before any send.
	ex := HTTPFloodExecutor{MaxConcurrency: 2, GlobalMaxSec: 1, MaxRPS: 5, MaxRequests: 2, ApprovedRoute: "", Transport: &recordingTransport{fn: fn}}
	if r := ex.Execute(context.Background(), httpRouteCmd()); r.Status != "REJECTED" || r.Details.HTTPLoad != nil {
		t.Fatal("unpinned ingress route executed", r.Status)
	}
	if calls != 0 {
		t.Fatal("side effect on unpinned route", calls)
	}
}

func TestHTTPRouteRedirectDeniedAndLegacyUnchanged(t *testing.T) {
	// Redirect on the monitored route is never followed; the attempt counts as a failure, host stays pinned.
	rec := &recordingTransport{fn: func(req *http.Request) (*http.Response, error) {
		h := http.Header{}
		h.Set("Location", "http://outside.invalid/")
		return &http.Response{StatusCode: 302, Header: h, Body: io.NopCloser(strings.NewReader("x")), Request: req}, nil
	}}
	ex := HTTPFloodExecutor{MaxConcurrency: 1, GlobalMaxSec: 1, MaxRPS: 5, MaxRequests: 1, ApprovedRoute: monitoredRoute, Transport: rec}
	r := ex.Execute(context.Background(), httpRouteCmd())
	if r.Status != "FAILED" || r.Details.HTTPLoad == nil || r.Details.HTTPLoad.Failures != 1 {
		t.Fatal("redirect not denied", r.Status, r.Details.HTTPLoad)
	}
	for host := range rec.hosts {
		if host != "traefik.kube-system.svc.cluster.local" {
			t.Fatal("redirect escaped monitored route", host)
		}
	}
	// A legacy direct-frontend command on the same executor keeps byte-identical behaviour: no UA, no summary.
	legacy := &recordingTransport{fn: okResponse}
	exLegacy := HTTPFloodExecutor{MaxConcurrency: 2, GlobalMaxSec: 1, MaxRPS: 5, MaxRequests: 2, ApprovedRoute: monitoredRoute, Transport: legacy}
	lr := exLegacy.Execute(context.Background(), httpCommand())
	if lr.Status != "SUCCESS" || lr.Details.HTTPLoad != nil {
		t.Fatal("legacy route gained a summary", lr.Status, lr.Details.HTTPLoad)
	}
	for _, ua := range legacy.uas {
		if ua != "" {
			t.Fatal("legacy route gained a correlation UA", ua)
		}
	}
	if !legacy.hosts["frontend.target-app.svc.cluster.local"] {
		t.Fatal("legacy route host changed", legacy.hosts)
	}
}

func TestHTTPRouteCancelledNoSend(t *testing.T) {
	var calls int32
	ex := HTTPFloodExecutor{MaxConcurrency: 2, GlobalMaxSec: 1, MaxRPS: 5, MaxRequests: 2, ApprovedRoute: monitoredRoute,
		Transport: &recordingTransport{fn: func(req *http.Request) (*http.Response, error) {
			atomic.AddInt32(&calls, 1)
			return nil, errors.New("should not be called")
		}}}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	ex.Execute(ctx, httpRouteCmd())
	if calls != 0 {
		t.Fatal("cancelled context still sent", calls)
	}
	// A non-cancelled error path still consumes the shared budget and reports finite failures.
	errRec := &recordingTransport{fn: func(req *http.Request) (*http.Response, error) { return nil, fmt.Errorf("offline") }}
	exErr := HTTPFloodExecutor{MaxConcurrency: 2, GlobalMaxSec: 1, MaxRPS: 5, MaxRequests: 2, ApprovedRoute: monitoredRoute, Transport: errRec}
	r := exErr.Execute(context.Background(), httpRouteCmd())
	if r.Status != "FAILED" || r.Details.HTTPLoad == nil || r.Details.HTTPLoad.Attempts != 2 || r.Details.HTTPLoad.Failures != 2 {
		t.Fatal("error budget accounting", r.Status, r.Details.HTTPLoad)
	}
}
