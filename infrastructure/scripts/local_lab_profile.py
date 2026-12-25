"""Explicit local development profiles; never creates/deletes a cluster or runs a scenario."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / 'scratch' / 'local-lab-profile'
NODES = ('k3d-zero-door-server-0', 'k3d-zero-door-agent-0', 'k3d-zero-door-serverlb')
APPS = ('redis-cart', 'productcatalogservice', 'currencyservice', 'emailservice',
        'paymentservice', 'shippingservice', 'cartservice', 'checkoutservice', 'frontend')
ACTORS = ('hephaestus', 'gaia', 'nemesis', 'chaos-worker')
KUBE = ['docker', 'exec', NODES[0], 'kubectl', '--request-timeout=15s']


def cli(args, timeout=60):
    r = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=timeout, check=False)
    if r.returncode:
        raise RuntimeError(' '.join(args[:10]) + ': ' + r.stderr.strip()[:600])
    return r.stdout


def kube(*args, timeout=60):
    return cli(KUBE + list(args), timeout)


def objects(kind):
    return json.loads(kube('get', kind, '-A', '-o', 'json'))['items']


def wait_cluster():
    deadline = time.monotonic() + 180
    while True:
        try:
            kube('get', 'nodes', '-o', 'name', timeout=20)
        except (RuntimeError, subprocess.TimeoutExpired) as error:
            transient = isinstance(error, subprocess.TimeoutExpired) or any(
                text in str(error).lower() for text in
                ('connection refused', 'was refused', 'deadline exceeded', 'i/o timeout',
                 'unexpected eof', '(serviceunavailable):',
                 'the server is currently unable to handle the request'))
            if not transient or time.monotonic() >= deadline:
                raise
        else:
            # Ready can survive a stopped k3d node. Wait for the new kubelet's
            # cgroup before trusting it, within the existing startup deadline.
            try:
                check_parent_limits()
                break
            except RuntimeError as error:
                if (not str(error).endswith('cat: /sys/fs/cgroup/kubepods/memory.max: No such file or directory')
                        or time.monotonic() >= deadline):
                    raise
                print('Waiting for kubelet to create kubepods/memory.max', flush=True)
        time.sleep(3)
    kube('wait', '--for=condition=Ready', 'nodes', '--all', '--timeout=150s', timeout=170)


def inspect_nodes():
    if os.environ.get('DOCKER_HOST'):
        raise RuntimeError('Unset DOCKER_HOST; only the explicit desktop-linux context is allowed.')
    if cli(['docker', 'context', 'show']).strip() != 'desktop-linux':
        raise RuntimeError('Expected Docker context desktop-linux.')
    result = json.loads(cli(['docker', 'inspect', *NODES]))
    for x in result:
        if x['Config']['Labels'].get('k3d.cluster') != 'zero-door':
            raise RuntimeError('Unexpected container identity: ' + x['Name'])
    return result


def pvc_identity():
    return sorted((x['metadata']['namespace'], x['metadata']['name'],
                   x['metadata']['uid'], x['spec'].get('volumeName')) for x in objects('pvc'))


def assert_idle():
    if objects('hpa'):
        raise RuntimeError('HPA exists: finish/clean the active experiment before changing profiles.')
    namespaces = json.loads(kube('get', 'namespace', '-o', 'json'))['items']
    foreign = [x['metadata']['name'] for x in namespaces if x['metadata']['name'] not in
               {'default', 'kube-system', 'kube-public', 'kube-node-lease', 'monitoring',
                'target-app', 'zero-door'}]
    if foreign:
        raise RuntimeError('Unrecognized namespaces; check active work first: ' + ', '.join(foreign))


def scale(ns, name, replicas):
    x = json.loads(kube('get', 'deployment', name, '-n', ns, '-o', 'json'))
    if x['spec'].get('replicas', 1) == replicas:
        return
    # Protect against concurrent changes; no reset/apply of the rest of the deployment.
    patch = [{'op': 'test', 'path': '/metadata/resourceVersion', 'value': x['metadata']['resourceVersion']},
             {'op': 'replace', 'path': '/spec/replicas', 'value': replicas}]
    kube('patch', 'deployment', name, '-n', ns, '--type=json', '-p', json.dumps(patch))
    print(ns + '/' + name + ' replicas=' + str(replicas), flush=True)


def snapshot():
    return {'time': dt.datetime.now(dt.timezone.utc).isoformat(), 'pvc': pvc_identity(),
            'deployments': [{'ns': x['metadata']['namespace'], 'name': x['metadata']['name'],
                             'replicas': x['spec'].get('replicas', 1), 'uid': x['metadata']['uid'],
                             'images': [c['image'] for c in x['spec']['template']['spec']['containers']]}
                            for x in objects('deployments')],
            'nodes': [{'name': x['metadata']['name'], 'allocatable': x['status']['allocatable']}
                      for x in objects('nodes')]}


def check_budget(state):
    # k3d nodes share one VM; do not sum their advertised physical capacities.
    def cpu(v):
        return float(v[:-1]) / 1000 if v.endswith('m') else float(v)
    def memory(v):
        for suffix, factor in [('Ki', 1/1024), ('Mi', 1), ('Gi', 1024)]:
            if v.endswith(suffix):
                return float(v[:-len(suffix)]) * factor
        return float(v) / 1048576
    total_cpu = sum(cpu(n['allocatable']['cpu']) for n in state['nodes'])
    total_mem = sum(memory(n['allocatable']['memory']) for n in state['nodes'])
    if len(state['nodes']) != 2 or total_cpu > 3.5 or total_mem > 4800:
        raise RuntimeError('Shared-VM allocatable budget is not installed; see local-resources.md.')


def check_parent_limits():
    capacity = int(cli(['docker', 'info', '--format', '{{.MemTotal}}']).strip())
    for node in NODES[:2]:
        limit = cli(['docker', 'exec', node, 'cat', '/sys/fs/cgroup/kubepods/memory.max']).strip()
        if limit != 'max' and int(limit) < capacity:
            raise RuntimeError('Parent pod memory cap still enforced on ' + node +
                               '; scheduler-only reservation is required (local-resources.md).')


def transition(profile):
    nodes = inspect_nodes()
    if profile == 'status':
        print(cli(['docker', 'stats', '--no-stream', '--format', '{{.Name}} CPU={{.CPUPerc}} RAM={{.MemUsage}}', *NODES]))
        if all(x['State']['Running'] for x in nodes):
            print(json.dumps(snapshot(), indent=2))
        return
    STATE.mkdir(parents=True, exist_ok=True)
    # An exclusive file prevents two profile writers; after a crash inspect before removing it.
    lock = STATE / 'transition.lock'
    with lock.open('x', encoding='utf-8') as f:
        f.write(str(os.getpid()))
    receipt = {'profile': profile, 'started': dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        if profile != 'offline':
            # Start only the three verified existing containers; never create/recreate.
            for name in (NODES[0], NODES[2], NODES[1]):
                cli(['docker', 'start', name], timeout=120)
            wait_cluster()
        elif not any(x['State']['Running'] for x in nodes):
            cli(['docker', 'update', '--restart=no', *NODES])
            receipt['result'] = 'ALREADY_OFFLINE'
            return
        elif not all(x['State']['Running'] for x in nodes):
            raise RuntimeError('Partly running cluster: inspect status before changing profiles.')
        assert_idle()
        before = snapshot()
        receipt['before'] = before
        for name in ACTORS:
            scale('zero-door', name, 0)
        # Do not silently auto-start a whole Kubernetes stack whenever Docker Desktop starts.
        cli(['docker', 'update', '--restart=no', *NODES])
        if profile == 'offline':
            # Pause actors before stopping, so a later startup cannot revive the old loop.
            cli(['k3d', 'cluster', 'stop', 'zero-door'], timeout=240)
            stopped = inspect_nodes()
            if any(x['State']['Running'] for x in stopped):
                raise RuntimeError('A ZERO DOOR container remains running.')
            receipt['result'] = 'OFFLINE'
            return
        check_budget(before)
        for name in APPS:
            scale('target-app', name, 1)
        scale('monitoring', 'prometheus-grafana', int(profile == 'measurement'))
        for name in APPS:
            kube('rollout', 'status', 'deployment/' + name, '-n', 'target-app', '--timeout=120s', timeout=140)
        for ns, resource in [('monitoring', 'deployment/elasticsearch'),
                             ('monitoring', 'statefulset/prometheus-prometheus-kube-prometheus-prometheus'),
                             ('zero-door', 'statefulset/kafka-controller')]:
            kube('rollout', 'status', resource, '-n', ns, '--timeout=120s', timeout=140)
        if profile == 'measurement':
            kube('rollout', 'status', 'deployment/prometheus-grafana', '-n', 'monitoring', '--timeout=120s', timeout=140)
        after = snapshot()
        receipt['after'] = after
        if before['pvc'] != after['pvc']:
            raise RuntimeError('PVC identity changed during transition; inspect immediately.')
        receipt['result'] = 'READY'
        print(profile.upper() + ' READY: target=9x1; shared actors=0; PVC identity unchanged.')
    except BaseException as error:
        receipt['result'] = 'FAILED'
        receipt['error'] = str(error)
        raise
    finally:
        receipt['finished'] = dt.datetime.now(dt.timezone.utc).isoformat()
        dest = STATE / (time.strftime('%Y%m%dT%H%M%S') + '-' + str(os.getpid()) + '.json')
        dest.write_text(json.dumps(receipt, indent=2), encoding='utf-8')
        lock.unlink()
        print('Receipt: ' + str(dest), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=['status', 'lab', 'measurement', 'offline'])
    args = parser.parse_args()
    try:
        transition(args.profile)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        print('ERROR: ' + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
