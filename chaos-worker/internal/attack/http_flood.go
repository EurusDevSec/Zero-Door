package attack

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"io"
	"net/http"
	"sync"
	"sync/atomic"
	"time"

	"github.com/eurusdevsec/zero-door/chaos-worker/internal/validation"
	"github.com/google/uuid"
)

// HTTPFloodExecutor keeps one shared ticker and total-attempt cap across its workers.
// Dispatcher allows only one active command. Error attempts consume the same budget.
type HTTPFloodExecutor struct {
	MaxConcurrency int
	GlobalMaxSec   int
	MaxRPS         int
	MaxRequests    int
	// ApprovedRoute is the canonical monitored ingress route pinned by the opt-in httpRoute policy capability
	// (ZER-43), or "" when the capability is absent/disabled. A command routed to the ingress is rejected unless
	// its target URL canonicalizes to exactly this value; the legacy direct-frontend route never consults it.
	ApprovedRoute string
	Transport     http.RoundTripper // nil in production; fake transport in offline tests
}

// resolve picks the request URL. An ingress-routed command (its target URL canonicalizes through
// validation.ValidateHTTPRoute) must re-match the policy-pinned ApprovedRoute here, before any request is built,
// so widening admission alone can never point a load anywhere but the one monitored route; it also returns a fresh
// neutral correlation prefix. Every other command keeps the legacy direct-frontend resolution path unchanged.
func (e *HTTPFloodExecutor) resolve(cmd AttackCommand) (reqURL, prefix string, ingress bool, err error) {
	if canon, verr := validation.ValidateHTTPRoute(cmd.Target.URL); verr == nil {
		approved, aerr := validation.ValidateHTTPRoute(e.ApprovedRoute)
		if aerr != nil || e.ApprovedRoute == "" || canon != approved {
			return "", "", true, fmt.Errorf("HTTP_ROUTE")
		}
		p, perr := correlationPrefix()
		if perr != nil {
			return "", "", true, perr
		}
		return canon, p, true, nil
	}
	canon, rerr := validation.New([]string{"target-app"}).Resolve(cmd.Target.Namespace, cmd.Target.Service, cmd.Target.URL, true)
	return canon, "", false, rerr
}

// correlationPrefix returns a fresh neutral per-command correlation prefix: 12 lowercase hex characters from a
// cryptographic source. Combined with the attempt sequence it forms the neutral User-Agent zd-l7/<prefix>-<seq>
// that the Traefik access log keeps, letting an independent reconciler match log lines to this command. The
// restricted hex alphabet cannot inject into a log field, and it carries no run/trial/variant identity.
func correlationPrefix() (string, error) {
	var b [6]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", fmt.Errorf("HTTP_CORRELATION")
	}
	return hex.EncodeToString(b[:]), nil
}

func (e *HTTPFloodExecutor) Execute(ctx context.Context, cmd AttackCommand) AttackResult {
	result := AttackResult{ResultID: uuid.NewString(), CommandID: cmd.CommandID, Timestamp: NowISO(), Source: "chaos-worker", AttackType: cmd.AttackType, Status: "REJECTED"}
	reqURL, prefix, ingress, err := e.resolve(cmd)
	duration := EffectiveDuration(cmd, e.GlobalMaxSec)
	if err != nil || duration <= 0 || e.MaxConcurrency < 1 || e.MaxConcurrency > 50 || e.MaxRPS < 1 || e.MaxRPS > 100 || e.MaxRequests < 1 || e.MaxRequests > 60000 || cmd.Parameters.Concurrency < 1 {
		result.Details.ErrorMessage = "HTTP_GUARD"
		return result
	}
	concurrency := cmd.Parameters.Concurrency
	if concurrency > e.MaxConcurrency {
		concurrency = e.MaxConcurrency
	}
	bounded, cancel := context.WithTimeout(ctx, duration)
	defer cancel()
	transport := e.Transport
	if transport == nil {
		transport = &http.Transport{DisableKeepAlives: true, MaxConnsPerHost: concurrency}
	}
	if closer, ok := transport.(interface{ CloseIdleConnections() }); ok {
		defer closer.CloseIdleConnections()
	}
	client := &http.Client{Timeout: 5 * time.Second, Transport: transport, CheckRedirect: func(_ *http.Request, _ []*http.Request) error { return http.ErrUseLastResponse }}
	ticker := time.NewTicker(time.Second / time.Duration(e.MaxRPS))
	defer ticker.Stop()
	start := time.Now()
	startedAt := NowISO()
	var attempts, failures, cut int64
	var wg sync.WaitGroup
	for i := 0; i < concurrency; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for {
				select {
				case <-bounded.Done():
					return
				case <-ticker.C:
				}
				if bounded.Err() != nil {
					return
				}
				n := atomic.AddInt64(&attempts, 1)
				if n > int64(e.MaxRequests) {
					atomic.AddInt64(&attempts, -1)
					return
				}
				req, err := http.NewRequestWithContext(bounded, http.MethodGet, reqURL, nil)
				if err != nil {
					atomic.AddInt64(&failures, 1)
					continue
				}
				// Neutral per-request correlation on the monitored route only; the access log keeps User-Agent.
				// The sequence is this attempt's own number, so each line maps to exactly one attempt.
				if ingress {
					req.Header.Set("User-Agent", fmt.Sprintf("zd-l7/%s-%d", prefix, n))
				}
				response, err := client.Do(req)
				if err != nil {
					atomic.AddInt64(&failures, 1)
					if bounded.Err() != nil {
						atomic.AddInt64(&cut, 1)
					}
					continue
				}
				// Bound response work as well as request count. Redirects are never followed.
				_, readErr := io.Copy(io.Discard, io.LimitReader(response.Body, 65536))
				closeErr := response.Body.Close()
				statusOK := response.StatusCode >= 200 && response.StatusCode < 300
				if !statusOK || readErr != nil || closeErr != nil {
					atomic.AddInt64(&failures, 1)
					if statusOK && bounded.Err() != nil {
						atomic.AddInt64(&cut, 1)
					}
				}
			}
		}()
	}
	wg.Wait()
	result.DurationMs = time.Since(start).Milliseconds()
	result.Details.RequestsSent = int(attempts)
	// Additive raw F summary for the monitored route; it carries only the correlation prefix, finite
	// attempt/failure counts and the load-window bounds, never an effect verdict. Legacy results stay unchanged.
	// Failures keeps every attempt without a good response, including those cut when the window closed.
	if ingress {
		result.Details.HTTPLoad = &HTTPLoadObservation{Route: reqURL, CorrelationPrefix: prefix,
			Attempts: int(attempts), Failures: int(failures), StartedAt: startedAt, FinishedAt: NowISO()}
	}
	result.Status = "SUCCESS"
	if interrupted(ctx, start, duration) {
		result.Status = "TIMEOUT"
		result.Details.ErrorMessage = "PARENT_CANCELLED"
	} else if attempts == cut || failures > cut {
		// Requests cut by the end of the window do not fail the run, unless nothing completed at all.
		result.Status = "FAILED"
		result.Details.ErrorMessage = fmt.Sprintf("HTTP_ATTEMPTS_FAILED:%d", failures)
	}
	// SUCCESS describes request execution only. It is never fault-effect or recovery evidence.
	return result
}
