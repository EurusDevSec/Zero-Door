package validation

import (
	"encoding/json"
	"os"
	"testing"
)

// TestHTTPRouteCanonicalizationParity drives ValidateHTTPRoute from the shared fixture that the Python mirror
// (tests/test_http_route.py) asserts against, so a canonicalization drift between the two languages fails here.
func TestHTTPRouteCanonicalizationParity(t *testing.T) {
	raw, err := os.ReadFile("../../../tests/fixtures/zer43/http-route-cases.json")
	if err != nil {
		t.Fatal(err)
	}
	var cases struct {
		Canonical string   `json:"canonical"`
		Accept    []string `json:"accept"`
		Reject    []string `json:"reject"`
	}
	if err = json.Unmarshal(raw, &cases); err != nil {
		t.Fatal(err)
	}
	if cases.Canonical != "http://traefik.kube-system.svc.cluster.local/" || len(cases.Accept) == 0 || len(cases.Reject) == 0 {
		t.Fatal("fixture shape", cases.Canonical)
	}
	for _, in := range cases.Accept {
		got, err := ValidateHTTPRoute(in)
		if err != nil || got != cases.Canonical {
			t.Fatal("route rejected or not canonical", in, got, err)
		}
	}
	for _, in := range cases.Reject {
		if _, err := ValidateHTTPRoute(in); err == nil {
			t.Fatal("route admitted", in)
		}
	}
}

func TestExactTargetAndDerivedURL(t *testing.T) {
	v := New([]string{"target-app", "monitoring"})
	for _, raw := range []string{"", "http://frontend.target-app.svc.cluster.local", "http://frontend.target-app.svc.cluster.local:80/"} {
		got, err := v.Resolve("target-app", "frontend", raw, true)
		if err != nil || got != "http://frontend.target-app.svc.cluster.local/" {
			t.Fatal(got, err)
		}
	}
	for _, raw := range []string{
		"http://outside.invalid/.target-app.svc.cluster.local", "http://frontend.target-app.svc.cluster.local.outside.invalid/",
		"http://frontend.target-app.svc.cluster.local@outside.invalid/", "https://frontend.target-app.svc.cluster.local/",
		"http://frontend.target-app.svc.cluster.local:8080/", "http://frontend.target-app.svc.cluster.local:/",
		"http://frontend.target-app.svc.cluster.local/%2f", "http://frontend.target-app.svc.cluster.local/?next=http://outside.invalid",
		"http://127.0.0.1/", "http://[::1]/", "http://frontend.target-app.svc.cluster.local/admin", "http://frontend.target-app.svc.cluster.local/#x",
		"http://frontend.target-app.svc.cluster.local/?", "http://frontend.target-app.svc.cluster.local\\@outside.invalid/",
	} {
		if _, err := v.Resolve("target-app", "frontend", raw, true); err == nil {
			t.Fatal("URL admitted", raw)
		}
	}
	for _, target := range []Target{{"monitoring", "frontend", ""}, {"target-app", "frontend,other", ""}, {"target-app", "cartservice", ""}} {
		if _, err := v.Resolve(target.Namespace, target.Service, target.URL, true); err == nil {
			t.Fatal(target)
		}
	}
	if _, err := v.Resolve("target-app", "cartservice", "", false); err != nil {
		t.Fatal(err)
	}
}
