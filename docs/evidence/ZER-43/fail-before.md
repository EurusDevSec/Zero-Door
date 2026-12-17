# ZER-43 fail-before — actual pre-change source

Mục tiêu: chứng minh trên **bản nguồn thật trước sửa** (không mutant) rằng route Traefik ingress được giám sát bị
từ chối và hợp đồng correlation chưa tồn tại; sau sửa, cùng hợp đồng đó đạt.

- Base HEAD: `9567830020954bf3f30fd5a74240747be0c8ec1c`, nhánh `zer-42-bounded-sqli`.
- Bản before lấy bằng `git show HEAD:<path>` vào `scratch/zer43/fail-before/` (scratch đã gitignore; không sửa
  artifact cũ). Grep symbol trên before: `http_route_valid`/`HTTP_ROUTE` = 0, `ValidateHTTPRoute`/`httpRoute` = 0.

## Python (bản `command_guard.py` committed)

```text
PY BEFORE: monitored ingress HTTP_FLOOD REFUSED (reason=TARGET_URL); http_route_valid absent -> fail-before OK
```

Bản before: `url_valid` chỉ nhận frontend Service nên một HTTP_FLOOD nhắm
`http://traefik.kube-system.svc.cluster.local/` bị `Refused("TARGET_URL")`; không có `http_route_valid`, không
có đường route tải qua ingress giám sát ⇒ không có metric/log đúng đường và không có correlation.

## Go (bản `validation/target.go` committed)

Chạy test hợp đồng ZER-43 lên validator trước sửa (standalone module trong scratch):

```text
# zer43failbefore/validation [zer43failbefore/validation.test]
.\before_test.go:8:17: undefined: ValidateHTTPRoute
FAIL	zer43failbefore/validation [build failed]
```

`ValidateHTTPRoute` không tồn tại trước sửa nên test hợp đồng không compile/pass được — actual fail-before.

## After (bản đã sửa)

- Go: `go test ./...` qua `internal/validation` (`TestHTTPRouteCanonicalizationParity`), `internal/guard`
  (`TestAdmitHTTPRoute*`), `internal/attack` (`TestHTTPRoute*`) đều PASS; `go vet`/`gofmt` sạch.
- Python hai pin: `tests/test_http_route.py` 12/12, `tests/test_command_guards.py` 8/8 (gồm
  `test_http_route_opt_in_capability_pins_monitored_ingress`).

## Tái lập

```bash
bash scratch/zer43/fail-before/run.sh   # harness ở scratch (gitignored); log này là bản chụp kết quả
```
