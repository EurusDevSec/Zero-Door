package guard

import (
	"strings"
	"testing"

	"github.com/eurusdevsec/zero-door/chaos-worker/internal/attack"
	"github.com/eurusdevsec/zero-door/chaos-worker/internal/validation"
)

func httpRouteContext() attack.RunContext {
	return attack.RunContext{RunID: "run_" + strings.Repeat("0", 32), TrialID: "trl_" + strings.Repeat("0", 32), Group: "B0"}
}

func httpRoutePolicy() Policy {
	return Policy{
		Version:        "zd-guard/1",
		Enabled:        true,
		Context:        httpRouteContext(),
		Targets:        []validation.Target{{Namespace: "target-app", Service: "frontend", URL: "http://frontend.target-app.svc.cluster.local/"}},
		MaxDurationSec: 60,
		MaxConcurrency: 2,
		RPS:            5,
		HTTPRoute:      &HTTPRouteCapability{Enabled: true, Endpoint: "http://traefik.kube-system.svc.cluster.local/"},
	}
}

func httpRouteCommand() attack.AttackCommand {
	return attack.AttackCommand{
		Context:      httpRouteContext(),
		CommandID:    "11111111-1111-4111-8111-111111111111",
		Timestamp:    "2026-10-27T00:00:00Z",
		Source:       "nemesis",
		AttackType:   "HTTP_FLOOD",
		Target:       attack.AttackTarget{Namespace: "target-app", Service: "frontend", URL: "http://traefik.kube-system.svc.cluster.local/"},
		Parameters:   attack.AttackParameters{DurationSec: 30, Intensity: "LOW", Concurrency: 2},
		SafetyLimits: attack.SafetyLimits{MaxDurationSec: 60, AllowedNamespaces: []string{"target-app"}},
	}
}

func TestAdmitHTTPRoutePinsMonitoredIngressAndClamps(t *testing.T) {
	p := httpRoutePolicy()
	out, err := p.Admit(httpRouteCommand())
	if err != nil {
		t.Fatal(err)
	}
	if out.Target.URL != "http://traefik.kube-system.svc.cluster.local/" || out.Target.Namespace != "target-app" || out.Target.Service != "frontend" {
		t.Fatal("route or logical target changed", out.Target)
	}
	if out.Parameters.DurationSec != 30 || out.Parameters.Concurrency != 2 {
		t.Fatal("unexpected envelope", out.Parameters)
	}
	// Operator over-asks are clamped to the shared policy caps, never raised.
	c := httpRouteCommand()
	c.Parameters.Concurrency = 50
	c.Parameters.DurationSec = 600
	out, err = p.Admit(c)
	if err != nil || out.Parameters.Concurrency != 2 || out.Parameters.DurationSec != 60 {
		t.Fatal("cap bypass", out.Parameters, err)
	}
}

func TestAdmitHTTPRouteRefusals(t *testing.T) {
	// Capability absent or disabled: the ingress-routed command is refused outright, never silently downgraded
	// to the legacy direct-frontend route.
	for _, mutate := range []func(*Policy){
		func(p *Policy) { p.HTTPRoute = nil },
		func(p *Policy) { p.HTTPRoute.Enabled = false },
	} {
		p := httpRoutePolicy()
		mutate(&p)
		if _, err := p.Admit(httpRouteCommand()); err == nil {
			t.Fatal("ingress command admitted without the opt-in capability")
		}
	}
	p := httpRoutePolicy()
	for _, change := range []func(*attack.AttackCommand){
		func(c *attack.AttackCommand) { c.Target.Service = "cartservice" },
		func(c *attack.AttackCommand) { c.Target.Namespace = "kube-system" },
		func(c *attack.AttackCommand) { c.Parameters.Intensity = "EXTREME" },
		func(c *attack.AttackCommand) { c.Parameters.Concurrency = 0 },
		func(c *attack.AttackCommand) { c.Parameters.CustomParams = map[string]any{"header": "x"} },
		func(c *attack.AttackCommand) {
			c.SafetyLimits.AllowedNamespaces = []string{"target-app", "kube-system"}
		},
		func(c *attack.AttackCommand) { c.SafetyLimits.AllowedNamespaces = []string{"kube-system"} },
	} {
		c := httpRouteCommand()
		change(&c)
		if _, err := p.Admit(c); err == nil {
			t.Fatal("bad ingress command admitted", c.Target, c.Parameters)
		}
	}
}

// A near-miss ingress URL (wrong port) is not the monitored route, so it is never admitted as one; it falls to
// the legacy resolver, which refuses it because the direct-frontend parser does not recognise that authority.
// This proves widening the ingress parser cannot be used to reach the frontend Service on an arbitrary port.
func TestAdmitHTTPRouteNearMissNotBypassedToLegacy(t *testing.T) {
	p := httpRoutePolicy()
	c := httpRouteCommand()
	c.Target.URL = "http://traefik.kube-system.svc.cluster.local:8080/"
	if _, err := p.Admit(c); err == nil {
		t.Fatal("near-miss ingress port admitted")
	}
}

// The legacy direct-frontend HTTP_FLOOD still works with the capability enabled (regression compatibility).
func TestAdmitLegacyDirectRouteStillWorksWithCapability(t *testing.T) {
	p := httpRoutePolicy()
	c := httpRouteCommand()
	c.Target.URL = "http://frontend.target-app.svc.cluster.local/"
	out, err := p.Admit(c)
	if err != nil || out.Target.URL != "http://frontend.target-app.svc.cluster.local/" {
		t.Fatal("legacy direct route regressed", out.Target, err)
	}
}
