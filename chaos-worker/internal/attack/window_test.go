package attack

import (
	"context"
	"errors"
	"io"
	"net/http"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

func okTransport(req *http.Request) (*http.Response, error) {
	return &http.Response{StatusCode: 200, Header: http.Header{}, Body: io.NopCloser(strings.NewReader("ok")), Request: req}, nil
}

func floodUntilWindowEnds(transport http.RoundTripper) *HTTPFloodExecutor {
	return &HTTPFloodExecutor{MaxConcurrency: 2, GlobalMaxSec: 1, MaxRPS: 20, MaxRequests: 1000, Transport: transport}
}

func quietPods(t *testing.T) kubeStub {
	return kubeStub{core: coreStub{t: t, pods: podStub{
		create: func(_ context.Context, p *corev1.Pod) (*corev1.Pod, error) { return p, nil },
		delete: func(context.Context, string, metav1.DeleteOptions) error { return nil },
	}}}
}

func stressCommand() AttackCommand {
	cmd := httpCommand()
	cmd.AttackType = "CPU_STRESS"
	cmd.Parameters.Intensity = "LOW"
	return cmd
}

// The dispatcher gives the executor a context that expires with the attack window itself. Reaching that
// deadline is the planned end of the run, not a cancellation.
func TestPlannedWindowEndIsNotACancellation(t *testing.T) {
	for name, run := range map[string]func(context.Context) AttackResult{
		"http flood": func(ctx context.Context) AttackResult {
			return floodUntilWindowEnds(transportFunc(okTransport)).Execute(ctx, httpCommand())
		},
		"stress": func(ctx context.Context) AttackResult {
			return (&CPUStressExecutor{KubeClient: quietPods(t), GlobalMaxSec: 1}).Execute(ctx, stressCommand())
		},
	} {
		t.Run(name, func(t *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), time.Second)
			defer cancel()
			if result := run(ctx); result.Status != "SUCCESS" || result.Details.ErrorMessage != "" {
				t.Fatal(result.Status, result.Details.ErrorMessage)
			}
		})
	}
}

func TestInterruptedWindowStaysTimeout(t *testing.T) {
	cmd := httpCommand()
	cmd.Parameters.DurationSec = 5
	stop := map[string]func() (context.Context, context.CancelFunc){
		"cancelled": func() (context.Context, context.CancelFunc) {
			ctx, cancel := context.WithCancel(context.Background())
			time.AfterFunc(300*time.Millisecond, cancel)
			return ctx, cancel
		},
		"earlier parent deadline": func() (context.Context, context.CancelFunc) {
			return context.WithTimeout(context.Background(), 300*time.Millisecond)
		},
	}
	for name, start := range stop {
		t.Run(name, func(t *testing.T) {
			ctx, cancel := start()
			defer cancel()
			ex := floodUntilWindowEnds(transportFunc(okTransport))
			ex.GlobalMaxSec = 5
			if result := ex.Execute(ctx, cmd); result.Status != "TIMEOUT" || result.Details.ErrorMessage != "PARENT_CANCELLED" {
				t.Fatal(result.Status, result.Details.ErrorMessage)
			}
		})
	}
}

// A request still in flight when the window closes is cut by the executor itself.
func TestRequestCutByWindowEndIsNotAFailedFlood(t *testing.T) {
	hang := func(req *http.Request) (*http.Response, error) {
		<-req.Context().Done()
		return nil, req.Context().Err()
	}
	for _, c := range []struct {
		name, status string
		transport    func(n int32) func(*http.Request) (*http.Response, error)
	}{
		{"last requests hang", "SUCCESS", func(n int32) func(*http.Request) (*http.Response, error) {
			if n <= 3 {
				return okTransport
			}
			return hang
		}},
		{"no request ever completes", "FAILED", func(int32) func(*http.Request) (*http.Response, error) { return hang }},
		{"real error before the end", "FAILED", func(n int32) func(*http.Request) (*http.Response, error) {
			if n == 1 {
				return func(*http.Request) (*http.Response, error) { return nil, errors.New("offline") }
			}
			return okTransport
		}},
	} {
		t.Run(c.name, func(t *testing.T) {
			var calls int32
			ex := floodUntilWindowEnds(transportFunc(func(req *http.Request) (*http.Response, error) {
				return c.transport(atomic.AddInt32(&calls, 1))(req)
			}))
			if result := ex.Execute(context.Background(), httpCommand()); result.Status != c.status {
				t.Fatal(result.Status, result.Details.ErrorMessage)
			}
		})
	}
}
