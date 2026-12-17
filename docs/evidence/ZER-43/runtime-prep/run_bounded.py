"""Bounded ZER-43 acceptance driver. Explicit --run; no model/healer/shared rollout.

Uses the unchanged production worker, Python command guard/signer and real Kafka.
Owned resources only. Immutable raw receipts; keys stay in ignored scratch.
"""
import argparse
import ctypes
import datetime as dt
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[4]
SCRATCH = ROOT / 'scratch/zer43/runtime-next'
OUT = ROOT / 'docs/evidence/ZER-43/runtime-next'
CTX = 'k3d-zero-door'
BACKEND = 'target-app-frontend-80@kubernetes'
ROUTE = 'http://traefik.kube-system.svc.cluster.local/'
IMAGE = 'zero-door/hephaestus:baseline-7db9d9f9bc26-2205e294287d'
sys.path.insert(0, str(ROOT / 'agent-orchestrator'))
from measurement.flows import Flow, Memory, boutique_spec  # noqa: E402
from nemesis.command_guard import CommandGuard, sign  # noqa: E402


def write(name, value):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding='utf-8')


class Lab:
    def __init__(self):
        self.scope = json.loads((SCRATCH / 'scope.json').read_text())
        self.owner = self.scope['ownership']
        self.pod = self.owner
        self.topics = [self.owner + '-commands', self.owner + '-results']
        self.raw_seq = 0
        self.raw_lock = threading.Lock()
        self.deadline = time.monotonic() + self.scope['bounds']['totalSeconds']
        self.stop = threading.Event()
        self.failure = []
        self.pf = None
        self.topics_created = []
        self.pod_uid = None
        self.policy_uid = None
        self.probe_requests = 0
        self.total_attempts = 0
        self.environment = dict(os.environ, MSYS_NO_PATHCONV='1')

    def command(self, args, data=None, timeout=25, ok=True, private=False):
        if time.monotonic() > self.deadline:
            raise RuntimeError('GLOBAL_BUDGET_EXCEEDED')
        result = subprocess.run(args, input=data, capture_output=True, timeout=timeout,
                                env=self.environment, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        with self.raw_lock:
            self.raw_seq += 1
            receipt_number = self.raw_seq
        receipt = {'at': time.time(), 'args': args, 'returncode': result.returncode,
                   'stdout': result.stdout.decode(errors='replace'), 'stderr': result.stderr.decode(errors='replace')}
        # Secret installation has no echoed stdin; no receipt ever includes input bytes.
        if not private:
            write('raw/%03d-command.json' % receipt_number, receipt)
        if ok and result.returncode:
            raise RuntimeError('COMMAND_FAILED:' + str(args[:7]) + ':' + receipt['stderr'][:250])
        return result

    def kube(self, *args, **kwargs):
        return self.command(['kubectl', '--context', CTX, '--request-timeout=20s', *args], **kwargs)

    def kafka(self, tool, *args, **kwargs):
        return self.kube('-n', 'zero-door', 'exec', '-i', 'kafka-controller-0', '--',
                         'env', '-u', 'JMX_PORT', '-u', 'KAFKA_JMX_OPTS',
                         '/opt/bitnami/kafka/bin/' + tool + '.sh',
                         '--bootstrap-server', 'localhost:9092', *args, **kwargs)

    def remote(self, code, data=None, **kwargs):
        return self.kube('-n', 'zero-door', 'exec', '-i', self.pod, '--',
                         'python', '-c', code, data=data, **kwargs)

    def put(self, name, data, executable=False):
        assert re.fullmatch(r'[a-zA-Z0-9_.-]+', name)
        code = "import sys,pathlib,os;p=pathlib.Path('/tmp/%s');p.write_bytes(sys.stdin.buffer.read());os.chmod(p,%d)" % (name, 0o700 if executable else 0o600)
        self.remote(code, data=data, private=True, timeout=60)

    def snapshot(self, label):
        raw = self.kube('get', 'deploy,pod,pvc', '-A', '-o', 'json')
        doc = json.loads(raw.stdout)
        write(label + '.json', doc)
        return doc

    @staticmethod
    def stable(doc):
        result = {}
        for item in doc['items']:
            if item['kind'] not in ('Deployment', 'PersistentVolumeClaim'):
                continue
            key = item['kind'] + '/' + item['metadata']['namespace'] + '/' + item['metadata']['name']
            spec = item['spec']
            result[key] = {'uid': item['metadata']['uid'], 'generation': item['metadata'].get('generation'),
                           'replicas': spec.get('replicas'), 'volume': spec.get('volumeName'),
                           'containers': spec.get('template', {}).get('spec', {}).get('containers')}
        return result

    @staticmethod
    def restarts(doc):
        return {x['metadata']['uid'] + '/' + c['name']: c.get('restartCount', 0)
                for x in doc['items'] if x['kind'] == 'Pod'
                for c in x.get('status', {}).get('containerStatuses', [])}

    def resources(self):
        class MemoryStatus(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
                (x, ctypes.c_ulonglong) for x in ('totalPhys', 'availPhys', 'totalPage', 'availPage',
                                                'totalVirtual', 'availVirtual', 'availExtended')]
        mem = MemoryStatus()
        mem.length = ctypes.sizeof(mem)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            raise RuntimeError('HOST_MEMORY_UNAVAILABLE')
        raw = self.command(['docker', 'exec', 'k3d-zero-door-server-0', 'cat', '/proc/meminfo', '/proc/pressure/memory'])
        text = raw.stdout.decode()
        avail = int(re.search(r'MemAvailable:\s+(\d+)', text)[1])
        psi = float(re.search(r'some avg10=([0-9.]+)', text)[1])
        value = {'at': time.time(), 'hostAvailable': mem.availPhys, 'wslAvailableKiB': avail, 'memoryPsiAvg10': psi}
        self.resource_samples.append(value)
        if mem.availPhys < 1073741824 or avail < 1048576 or psi > 5:
            raise RuntimeError('MEMORY_STOP:' + json.dumps(value))

    def watcher(self):
        while not self.stop.wait(10):
            try:
                self.resources()
                doc = json.loads(self.kube('get', 'pod', '-A', '-o', 'json').stdout)
                current = self.restarts(doc)
                if any(current.get(k) != v for k, v in self.initial_restarts.items()):
                    raise RuntimeError('BASELINE_POD_RESTART_OR_REPLACEMENT')
                actor = next(x for x in doc['items'] if x['metadata']['name'] == self.pod)
                if any(c.get('restartCount', 0) for c in actor.get('status', {}).get('containerStatuses', [])):
                    raise RuntimeError('ACTOR_RESTART')
                # A worker exit after launch is never silently replaced/retried.
                state = json.loads(self.remote("import pathlib,json;print(pathlib.Path('/tmp/state.json').read_text() if pathlib.Path('/tmp/state.json').exists() else '{}')").stdout)
                if state.get('exit') is not None:
                    raise RuntimeError('WORKER_EXIT:' + str(state))
            except Exception as error:
                self.failure.append(str(error))
                self.stop.set()
                try:
                    self.remote("import os,signal,pathlib;p=pathlib.Path('/tmp/worker.pid');os.kill(int(p.read_text()),signal.SIGTERM) if p.exists() else None", ok=False)
                except Exception:
                    pass
                return

    def wait_until(self, target):
        while time.time() < target:
            if self.stop.wait(min(0.2, max(0, target - time.time()))):
                raise RuntimeError('STOP:' + str(self.failure))

    def query(self, query, start, end):
        params = urllib.parse.urlencode({'query': query, 'start': start, 'end': end, 'step': 5})
        with urllib.request.urlopen('http://127.0.0.1:19090/api/v1/query_range?' + params, timeout=10) as response:
            raw = json.loads(response.read(4 * 1024 * 1024))
        if raw.get('status') != 'success' or raw.get('data', {}).get('resultType') != 'matrix':
            raise RuntimeError('METRIC_QUERY_FAILED')
        return {'query': query, 'start': start, 'end': end, 'step': 5, 'response': raw}

    @staticmethod
    def normalize_counter(raw):
        series = raw['response']['data']['result']
        if not series or any(s['metric'].get('service') != BACKEND or
                             s['metric'].get('__name__') != 'traefik_service_requests_total' for s in series):
            raise RuntimeError('BACKEND_COUNTER_IDENTITY_MISSING')
        values = {}
        keys = set()
        for s in series:
            previous = None
            own = set()
            for ts, value in s['values']:
                value = float(value)
                if not math.isfinite(value) or value < 0 or (previous is not None and value < previous):
                    raise RuntimeError('COUNTER_RESET_OR_INVALID')
                previous = value
                values[ts] = values.get(ts, 0) + value
                own.add(ts)
            if keys and keys != own:
                raise RuntimeError('COUNTER_SERIES_COVERAGE_MISMATCH')
            keys = own
        return {'service': BACKEND, 'metric': 'traefik_service_requests_total',
                'samples': sorted([ts, value] for ts, value in values.items())}

    def probe_once(self):
        ts = time.time()
        if self.probe_requests + self.flow.per_sample_requests > self.scope['bounds']['probeControlAttempts']:
            raise RuntimeError('PROBE_REQUEST_BUDGET')
        result = self.flow.run(time.perf_counter_ns() + 8_000_000_000, self.stop, self.memory,
                               step_s=3, cleanup_ns=time.perf_counter_ns() + 10_000_000_000)
        self.probe_requests += result['requests']
        if any(v != 'DONE' for v in result['cleanup'].values()):
            raise RuntimeError('BUSINESS_CLEANUP_UNRESOLVED:' + str(result['cleanup']))
        sample = {'ts': ts, 'error': not result['ok'] or result['elapsed_ms'] > 2000,
                  'latency_ms': result['elapsed_ms'], 'result': result}
        return sample

    def trial(self, number):
        folder = 'trial-%02d/' % number
        start = math.ceil(time.time()) + 5
        windows = {'baseline': {'start': start, 'end': start + 60},
                   'load': {'start': start + 60, 'end': start + 95},
                   'recovery': {'start': start + 95, 'end': start + 215}}
        write(folder + 'preregistered.json', {'windows': windows, 'scope': self.scope,
                                            'probe': self.flow.spec, 'frozen_before': time.time()})
        from window_plan import RULE, resolve
        anchor_plan = {'rule': RULE, 'baseline_start': start}
        write(folder + 'anchor-plan.json', dict(anchor_plan, frozen_before=time.time()))
        probe_end = [start + 275]
        probes = []
        problems = []

        def probing():
            try:
                for slot in range(28):
                    when = start + slot * 10
                    if when >= probe_end[0]:
                        break
                    self.wait_until(when)
                    probes.append(self.probe_once())
                    write(folder + 'probe.json', probes)
            except Exception as error:
                problems.append(str(error))
                self.failure.append(str(error))
                self.stop.set()

        thread = threading.Thread(target=probing)
        thread.start()
        try:
            self.wait_until(start + 59)
            if len(probes) < 5 or any(s['error'] for s in probes):
                raise RuntimeError('BUSINESS_BASELINE_NOT_HEALTHY')
            # Confirm telemetry before creating any load; absence stops without sending.
            pre = self.query('traefik_service_requests_total{service="' + BACKEND + '"}', start, start + 55)
            write(folder + 'metric-preflight.json', pre)
            self.normalize_counter(pre)
            self.wait_until(start + 66)
            body = {'attackType': 'HTTP_FLOOD', 'targetURL': ROUTE, 'durationSec': 30, 'concurrency': 2}
            command = self.guard.command(body, str(uuid.uuid4()))
            envelope = sign(command, self.key)
            write(folder + 'command.json', command)
            write(folder + 'envelope.json', envelope)
            self.kafka('kafka-console-producer', '--topic', self.topics[0], data=(json.dumps(envelope) + '\n').encode())
            # Exactly one publish per trial; a timeout is reconciled, never republished.
            result_raw = self.kafka('kafka-console-consumer', '--topic', self.topics[1], '--from-beginning',
                                    '--max-messages', str(number), '--timeout-ms', '55000', timeout=65)
            results = [json.loads(x) for x in result_raw.stdout.decode().splitlines() if x.startswith('{')]
            own = [x for x in results if x.get('commandId') == command['commandId']]
            if len(own) != 1 or not own[0].get('details', {}).get('httpLoad'):
                raise RuntimeError('FINAL_EXECUTOR_RESULT_MISSING_OR_AMBIGUOUS')
            result = own[0]
            windows = resolve(anchor_plan, result['details']['httpLoad'])
            probe_end[0] = windows['recovery']['end']
            write(folder + 'resolved-windows.json', windows)
            write(folder + 'result.json', result)
            attempts = result['details']['httpLoad']['attempts']
            self.total_attempts += attempts
            if not 0 < attempts <= 600 or self.total_attempts > 1200:
                raise RuntimeError('EXECUTOR_REQUEST_BUDGET')
            self.wait_until(windows['recovery']['end'])
        finally:
            if self.failure:
                self.stop.set()
            thread.join(timeout=12)
            if thread.is_alive():
                self.stop.set()
                thread.join(timeout=12)
                raise RuntimeError('PROBE_DID_NOT_STOP')
        if problems:
            raise RuntimeError(str(problems))
        # Leave 20 seconds for the last scrape, without additional probe/actor requests.
        self.wait_until(windows['recovery']['end'] + 20)
        log = self.kube('-n', 'kube-system', 'logs', 'deployment/traefik', '--since-time',
                        dt.datetime.fromtimestamp(start - 2, dt.timezone.utc).isoformat().replace('+00:00', 'Z'))
        access = []
        for line in log.stdout.decode().splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if 'StartUTC' in row:
                row['ts'] = dt.datetime.fromisoformat(row['StartUTC'].replace('Z', '+00:00')).timestamp()
                access.append(row)
        write(folder + 'access-normalized.json', access)
        metrics = {}
        for name, window in windows.items():
            raw = self.query('traefik_service_requests_total{service="' + BACKEND + '"}', window['start'], window['end'])
            write(folder + name + '-counter-raw.json', raw)
            metrics[name] = self.normalize_counter(raw)
            for metric in ('traefik_service_request_duration_seconds_bucket', 'traefik_service_request_duration_seconds_count'):
                write(folder + name + '-' + metric + '-raw.json', self.query(metric + '{service="' + BACKEND + '"}', window['start'], window['end']))
        inputs = {'executor': result['details']['httpLoad'], 'windows': windows,
                  'thresholds': self.scope['thresholds'], 'expected_backend': BACKEND,
                  'access_log': access, 'probe': probes, 'metrics': metrics, 'probe_cadence_s': 10}
        # cadence is a separate reconciler parameter; retain all frozen thresholds in preregistration.
        inputs['thresholds'] = {k: inputs['thresholds'][k] for k in ('latency_ms', 'error_rate', 'min_coverage')}
        spec = importlib.util.spec_from_file_location('reconcile43', OUT.parent / 'runtime-prep/http_route_reconciler.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        verdict = module.reconcile(**inputs)
        write(folder + 'reconcile-input.json', inputs)
        write(folder + 'reconciliation.json', verdict)
        print('TRIAL', number, json.dumps(verdict), flush=True)
        return verdict

    def execute(self):
        if (OUT / 'started.json').exists():
            raise RuntimeError('RUN_ALREADY_STARTED: inspect existing receipts; do not replay')
        write('scope.json', self.scope)
        write('started.json', {'at': time.time(), 'owner': self.owner})
        self.resource_samples = []
        self.baseline = self.snapshot('before')
        self.initial_restarts = self.restarts(self.baseline)
        self.resources()
        deployments = [x for x in self.baseline['items'] if x['kind'] == 'Deployment']
        if any(x['spec']['replicas'] != 0 for x in deployments if x['metadata']['namespace'] == 'zero-door'):
            raise RuntimeError('SHARED_AGENT_ACTIVE')
        if any(x.get('status', {}).get('availableReplicas', 0) != 1 for x in deployments if x['metadata']['namespace'] == 'target-app'):
            raise RuntimeError('TARGET_BASELINE_NOT_READY')
        listed = self.kafka('kafka-topics', '--list').stdout.decode().splitlines()
        write('topics-before.json', listed)
        if any(t in listed for t in self.topics):
            raise RuntimeError('OWNED_TOPIC_ALREADY_EXISTS')
        for topic in self.topics:
            self.topics_created.append(topic)  # Creation may succeed even if its receipt is lost.
            self.kafka('kafka-topics', '--create', '--topic', topic, '--partitions', '1', '--replication-factor', '1',
                       '--config', 'retention.ms=3600000', '--config', 'max.message.bytes=65536')
        self.key = {'id': self.owner, 'purpose': 'fault', 'secret': secrets.token_hex(32)}
        context = {'run_id': 'run_' + uuid.uuid4().hex, 'trial_id': 'trl_' + uuid.uuid4().hex, 'group': 'B0'}
        policy = {'version': 'zd-guard/1', 'enabled': True, 'context': context,
                  'targets': [{'namespace': 'target-app', 'service': 'frontend', 'url': 'http://frontend.target-app.svc.cluster.local/'}],
                  'maxDurationSec': 30, 'maxConcurrency': 2, 'rps': 20,
                  'httpRoute': {'enabled': True, 'endpoint': ROUTE}}
        self.guard = CommandGuard(policy)
        self.guard.enabled()
        write('policy.json', policy)
        env = {'ZD_COMMAND_POLICY_FILE': '/tmp/policy.json', 'ZD_COMMAND_SIGNER_FILE': '/tmp/key.json',
               'ZD_COMMAND_LEDGER_DIR': '/tmp/ledger', 'KAFKA_BOOTSTRAP_SERVERS': 'kafka.zero-door.svc.cluster.local:9092',
               'KAFKA_COMMANDS_TOPIC': self.topics[0], 'KAFKA_RESULTS_TOPIC': self.topics[1],
               'KAFKA_GROUP_ID': self.owner, 'MAX_ATTACK_DURATION_SEC': '30', 'DEFAULT_RPS': '20', 'DEFAULT_CONCURRENCY': '2'}
        supervisor = """import subprocess,time,pathlib,signal,os,json
p=None
def stop(*_):
 if p is not None and p.poll() is None:
  p.terminate()
  try:p.wait(timeout=15)
  except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)
 raise SystemExit(0)
signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
while not pathlib.Path('/tmp/ready').exists():time.sleep(.2)
with open('/tmp/worker.log','wb') as log:
 p=subprocess.Popen(['/tmp/worker'],stdout=log,stderr=subprocess.STDOUT)
 pathlib.Path('/tmp/worker.pid').write_text(str(p.pid))
 rc=p.wait()
pathlib.Path('/tmp/state.json').write_text(json.dumps({'exit':rc}))
while True:time.sleep(1)
"""
        pod = {'apiVersion': 'v1', 'kind': 'Pod', 'metadata': {'name': self.pod, 'namespace': 'zero-door', 'labels': {'zer43-owner': self.owner}},
               'spec': {'restartPolicy': 'Never', 'activeDeadlineSeconds': 900, 'terminationGracePeriodSeconds': 25,
                        'containers': [{'name': 'worker', 'image': IMAGE, 'imagePullPolicy': 'Never',
                                        'command': ['python', '-c', supervisor], 'env': [{'name': k, 'value': v} for k, v in env.items()],
                                        'resources': {'requests': {'cpu': '50m', 'memory': '64Mi'}, 'limits': {'cpu': '200m', 'memory': '128Mi'}}}]}}
        network = {'apiVersion': 'networking.k8s.io/v1', 'kind': 'NetworkPolicy',
                   'metadata': {'name': self.owner, 'namespace': 'zero-door', 'labels': {'zer43-owner': self.owner}},
                   'spec': {'podSelector': {'matchLabels': {'zer43-owner': self.owner}}, 'policyTypes': ['Ingress', 'Egress'], 'ingress': [],
                            'egress': [{'to': [{'namespaceSelector': {'matchLabels': {'kubernetes.io/metadata.name': 'kube-system'}}, 'podSelector': {'matchLabels': {'k8s-app': 'kube-dns'}}}], 'ports': [{'port': 53, 'protocol': 'UDP'}, {'port': 53, 'protocol': 'TCP'}]},
                                       {'to': [{'namespaceSelector': {'matchLabels': {'kubernetes.io/metadata.name': 'kube-system'}}, 'podSelector': {'matchLabels': {'app.kubernetes.io/name': 'traefik'}}}], 'ports': [{'port': 80, 'protocol': 'TCP'}, {'port': 8000, 'protocol': 'TCP'}]},
                                       {'to': [{'podSelector': {'matchLabels': {'app.kubernetes.io/name': 'kafka'}}}], 'ports': [{'port': 9092, 'protocol': 'TCP'}]}]}}
        # Policy is created first, so the actor never starts with unrestricted egress.
        self.policy_uid = json.loads(self.kube('create', '-f', '-', '-o', 'json', data=json.dumps(network).encode()).stdout)['metadata']['uid']
        self.pod_uid = json.loads(self.kube('create', '-f', '-', '-o', 'json', data=json.dumps(pod).encode()).stdout)['metadata']['uid']
        self.kube('-n', 'zero-door', 'wait', '--for=condition=Ready', 'pod/' + self.pod, '--timeout=75s', timeout=85)
        observed = json.loads(self.kube('-n', 'zero-door', 'get', 'pod', self.pod, '-o', 'json').stdout)
        write('actor-observed.json', observed)
        before = time.time()
        remote_time = float(self.remote('import time;print(time.time())').stdout)
        after = time.time()
        clock = {'host_before': before, 'pod_time': remote_time, 'host_after': after,
                 'max_offset_bound_s': max(abs(remote_time - before), abs(after - remote_time))}
        write('clock-bracket.json', clock)
        if clock['max_offset_bound_s'] > 1:
            raise RuntimeError('CLOCK_UNCERTAINTY_EXCEEDS_1S')
        self.put('worker', (SCRATCH / 'worker').read_bytes(), executable=True)
        expected = hashlib.sha256((SCRATCH / 'worker').read_bytes()).hexdigest()
        actual = self.remote("import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('/tmp/worker').read_bytes()).hexdigest())").stdout.decode().strip()
        if actual != expected:
            raise RuntimeError('OBSERVED_BINARY_HASH_MISMATCH')
        write('binary-parity.json', {'built_sha256': expected, 'observed_sha256': actual, 'equal': True})
        self.put('policy.json', json.dumps(policy).encode())
        self.put('key.json', json.dumps(self.key).encode())
        self.put('ready', b'1')
        self.wait_until(time.time() + 10)
        log = self.remote("import pathlib;print(pathlib.Path('/tmp/worker.log').read_text())").stdout.decode()
        if 'Chaos Worker is ready' not in log:
            raise RuntimeError('WORKER_NOT_READY:' + log)
        # Own loopback port only; never kill another application's listener.
        with socket.socket() as check:
            check.bind(('127.0.0.1', 19090))
        pf_log = (OUT / 'port-forward.log').open('wb')
        self.pf = subprocess.Popen(['kubectl', '--context', CTX, '-n', 'monitoring', 'port-forward',
                                    '--address', '127.0.0.1', 'svc/prometheus-operated', '19090:9090'],
                                   stdout=pf_log, stderr=subprocess.STDOUT, env=self.environment,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        self.wait_until(time.time() + 3)
        args = json.loads((ROOT / 'tests/fixtures/zer10/plan-synthetic-boutique.json').read_text())['flow_spec']['args']
        args['product_marker'] = 'Sunglasses'
        self.flow = Flow(boutique_spec(**args), 'http://127.0.0.1:8080', ['http://127.0.0.1:8080'])
        self.memory = Memory()
        warm = self.probe_once()
        write('business-warmup.json', warm)
        if warm['error']:
            raise RuntimeError('BUSINESS_WARMUP_FAILED')
        self.watch = threading.Thread(target=self.watcher)
        self.watch.start()
        for number in (1, 2):
            verdict = self.trial(number)
            if verdict['effect'] != 'CONFIRMED':
                break

    def cleanup(self):
        self.stop.set()
        if hasattr(self, 'watch'):
            self.watch.join(timeout=30)
        report = {'errors': [], 'at': time.time()}
        # Resolve ambiguous create receipts by the unique owner label before deleting anything.
        for kind, field in (('pod', 'pod_uid'), ('networkpolicy', 'policy_uid')):
            if getattr(self, field) is None:
                try:
                    raw = self.kube('-n', 'zero-door', 'get', kind, self.owner, '--ignore-not-found', '-o', 'json').stdout
                    if raw.strip():
                        found = json.loads(raw)
                        if found['metadata'].get('labels', {}).get('zer43-owner') != self.owner:
                            raise RuntimeError('OWNERSHIP_MISMATCH:' + kind)
                        setattr(self, field, found['metadata']['uid'])
                except Exception as error:
                    report['errors'].append(str(error))
        try:
            if self.pod_uid:
                current = json.loads(self.kube('-n', 'zero-door', 'get', 'pod', self.pod, '-o', 'json').stdout)
                if current['metadata']['uid'] != self.pod_uid:
                    raise RuntimeError('ACTOR_UID_CHANGED')
                self.remote("import os,signal,pathlib;p=pathlib.Path('/tmp/worker.pid');os.kill(int(p.read_text()),signal.SIGTERM) if p.exists() else None", ok=False)
                time.sleep(3)
                self.remote("import pathlib;print(pathlib.Path('/tmp/worker.log').read_text())", ok=False)
                self.remote("import pathlib;print(pathlib.Path('/tmp/ledger/claims.jsonl').read_text())", ok=False)
                self.kube('-n', 'zero-door', 'delete', 'pod', self.pod, '--wait=true', '--timeout=60s', timeout=70)
                absent = json.loads(self.kube('-n', 'zero-door', 'get', 'pod', self.pod, '--ignore-not-found', '-o', 'json').stdout or b'{}')
                if absent:
                    raise RuntimeError('ACTOR_STILL_PRESENT')
                report['actor_absent'] = True
        except Exception as error:
            report['errors'].append(str(error))
        # Actor is stopped before topic deletion. If that cannot be proven, preserve topics for reconciliation.
        if not self.pod_uid or report.get('actor_absent'):
            for topic in self.topics_created:
                try:
                    self.kafka('kafka-topics', '--delete', '--topic', topic)
                    for _ in range(15):
                        listed = self.kafka('kafka-topics', '--list').stdout.decode().splitlines()
                        if topic not in listed:
                            break
                        time.sleep(1)
                    else:
                        raise RuntimeError('TOPIC_STILL_PRESENT:' + topic)
                except Exception as error:
                    report['errors'].append(str(error))
            report['topics_absent'] = all(t not in self.kafka('kafka-topics', '--list').stdout.decode().splitlines() for t in self.topics_created)
        if self.policy_uid:
            try:
                current = json.loads(self.kube('-n', 'zero-door', 'get', 'networkpolicy', self.owner, '-o', 'json').stdout)
                if current['metadata']['uid'] != self.policy_uid:
                    raise RuntimeError('POLICY_UID_CHANGED')
                self.kube('-n', 'zero-door', 'delete', 'networkpolicy', self.owner, '--wait=true')
                report['owned_policy_absent'] = not self.kube('-n', 'zero-door', 'get', 'networkpolicy', self.owner, '--ignore-not-found', '-o', 'json').stdout.strip()
            except Exception as error:
                report['errors'].append(str(error))
        if self.pf:
            self.pf.terminate()
            try:
                self.pf.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.pf.kill()
                self.pf.wait(timeout=5)
            report['owned_tunnel_stopped'] = self.pf.poll() is not None
        try:
            after = self.snapshot('after')
            report['deployment_pvc_baseline_equal'] = self.stable(after) == self.stable(self.baseline)
            report['baseline_pod_restarts_equal'] = all(self.restarts(after).get(k) == v for k, v in self.initial_restarts.items())
            if hasattr(self, 'flow'):
                self.stop.clear()
                post = [self.probe_once() for _ in range(3)]
                write('business-after-cleanup.json', post)
                report['business_3_of_3'] = all(not s['error'] for s in post)
                self.stop.set()
        except Exception as error:
            report['errors'].append(str(error))
        report['probe_control_requests'] = self.probe_requests
        report['executor_attempts'] = self.total_attempts
        report['verdict'] = 'CLEAN' if not report['errors'] and all(report.get(k) for k in (
            'actor_absent', 'topics_absent', 'owned_policy_absent', 'deployment_pvc_baseline_equal',
            'baseline_pod_restarts_equal', 'business_3_of_3')) else 'INCOMPLETE'
        write('resource-samples.json', getattr(self, 'resource_samples', []))
        write('cleanup.json', report)
        print('CLEANUP', json.dumps(report), flush=True)
        return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if not args.run:
        parser.error('Explicit --run required; review scope.json and driver first')
    lab = Lab()
    if (OUT / 'started.json').exists():
        raise SystemExit('RUN_ALREADY_STARTED: existing evidence must be reconciled, never replayed')
    try:
        lab.execute()
    except Exception as error:
        write('failure.json', {'at': time.time(), 'error': str(error), 'stop': lab.failure})
        print('STOP', str(error), flush=True)
        return 1
    finally:
        cleanup_report = lab.cleanup()
        if cleanup_report['verdict'] != 'CLEAN':
            return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
